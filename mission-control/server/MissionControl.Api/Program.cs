using System.Security.Cryptography;
using System.Text;
using Microsoft.EntityFrameworkCore;
using MissionControl.Api;

var builder = WebApplication.CreateBuilder(args);
var connection = builder.Configuration.GetConnectionString("Default")
    ?? throw new InvalidOperationException("ConnectionStrings__Default is required");
var operatorKey = builder.Configuration["Mission:OperatorKey"]
    ?? throw new InvalidOperationException("Mission__OperatorKey is required");
var gatewayKey = builder.Configuration["Mission:GatewayKey"]
    ?? throw new InvalidOperationException("Mission__GatewayKey is required");
if (operatorKey.Length < 24 || gatewayKey.Length < 24 || operatorKey == gatewayKey)
    throw new InvalidOperationException("Distinct operator/gateway keys of at least 24 chars are required");
if (builder.Configuration["Mission:Backend"] is not ("gazebo" or "isaac" or "gazebo-v2" or "gazebo-v3" or "isaac-v3"))
    throw new InvalidOperationException("Mission__Backend must be a supported simulation profile; STM32 dispatch is disabled");

builder.Services.AddDbContextFactory<MissionDb>(o => o.UseNpgsql(connection));
builder.Services.AddSignalR();
builder.Services.AddSingleton<MapCache>();
builder.Services.AddSingleton<MissionCoordinator>();
builder.Services.AddHostedService<HeartbeatWatchdog>();
builder.Services.AddCors(o => o.AddDefaultPolicy(p => p
    .WithOrigins("http://localhost:5173", "http://127.0.0.1:5173")
    .WithMethods("GET", "POST").AllowAnyHeader().AllowCredentials()));

var app = builder.Build();
await using (var db = await app.Services.GetRequiredService<IDbContextFactory<MissionDb>>().CreateDbContextAsync()) {
    await db.Database.MigrateAsync();
    if (!await db.Robots.AnyAsync()) db.Robots.Add(new RobotRuntime());
    var factoryShift = builder.Configuration["Mission:Backend"] is "gazebo-v3" or "isaac-v3";
    if (await db.Stations.AnyAsync() && factoryShift != await db.Stations.AnyAsync(x => x.Id == "v3-a"))
        throw new InvalidOperationException("V3 requires an independent station database");
    var mobileArm = builder.Configuration["Mission:Backend"] == "gazebo-v2";
    if (await db.Stations.AnyAsync() && mobileArm != await db.Stations.AnyAsync(x => x.Id == "v2-a"))
        throw new InvalidOperationException("V2 requires an independent station database");
    if (factoryShift && !await db.Stations.AnyAsync()) {
        db.Stations.AddRange(
            new Station { Id = "v3-a", Name = "A · Giriş", Kind = "transfer", X = .05, Y = -1.65 },
            new Station { Id = "v3-b", Name = "B · İşleme", Kind = "transfer", X = 1.78, Y = 2.4 },
            new Station { Id = "v3-c", Name = "C · Sevkiyat", Kind = "transfer", X = -1.25, Y = 1.67 });
    } else if (mobileArm && !await db.Stations.AnyAsync()) {
        db.Stations.AddRange(
            new Station { Id = "v2-a", Name = "A · Kavrama", Kind = "pickup", X = 0 },
            new Station { Id = "v2-b", Name = "B · Bırakma", Kind = "dropoff", X = 1.6 });
    } else if (!await db.Stations.AnyAsync()) {
        var isaac = builder.Configuration["Mission:Backend"] == "isaac";
        var westX = isaac ? -1.5 : -2.65;
        var eastX = isaac ? 1.5 : 3.15;
        var laneY = isaac ? -2.2 : -1.65;
        db.Stations.AddRange(
            new Station { Id = "pickup-west", Name = "Batı yükleme", Kind = "pickup", X = westX, Y = laneY, Yaw = 0 },
            new Station { Id = "pickup-east", Name = "Doğu yükleme", Kind = "pickup", X = eastX, Y = laneY, Yaw = 3.14 },
            new Station { Id = "dropoff-east", Name = "Doğu teslimat", Kind = "dropoff", X = eastX, Y = laneY, Yaw = 3.14 },
            new Station { Id = "dropoff-west", Name = "Batı teslimat", Kind = "dropoff", X = westX, Y = laneY, Yaw = 0 });
    }
    // A process restart or gateway reconnect never resumes a pre-existing goal.
    foreach (var mission in await db.Missions.Where(x => MissionStates.Active.Contains(x.State)).ToListAsync()) {
        mission.State = MissionStates.Failed;
        mission.FailureReason = "API restarted; operator re-arm required";
        mission.ActiveCommandId = null;
        mission.UpdatedAt = DateTime.UtcNow;
        mission.CompletedAt = mission.UpdatedAt;
        db.Events.Add(new MissionEvent { MissionId = mission.Id, Type = "mission_failed", Message = mission.FailureReason });
    }
    var robot = await db.Robots.SingleOrDefaultAsync();
    if (robot is not null) {
        if (robot.Backend is not ("unknown" or "") &&
            robot.Backend != builder.Configuration["Mission:Backend"] && await db.Missions.AnyAsync())
            throw new InvalidOperationException("Backend switch requires a separate mission database");
        robot.Armed = false;
        robot.GatewaySessionId = null;
        robot.Status = RobotStates.Offline;
    }
    db.Commands.RemoveRange(await db.Commands.Where(x => x.ClaimedAt == null).ToListAsync());
    await db.SaveChangesAsync();
}

app.UseCors();
app.Use(async (context, next) => {
    if (context.Request.Path == "/health") { await next(); return; }
    var gateway = context.Request.Path.StartsWithSegments("/api/gateway");
    var secret = gateway ? gatewayKey : operatorKey;
    var candidate = gateway ? context.Request.Headers["X-Gateway-Key"].ToString()
        : context.Request.Headers["X-Api-Key"].ToString();
    if (!gateway && context.Request.Path.StartsWithSegments("/hubs") && candidate == "") {
        var bearer = context.Request.Headers.Authorization.ToString();
        candidate = bearer.StartsWith("Bearer ", StringComparison.OrdinalIgnoreCase)
            ? bearer[7..] : context.Request.Query["access_token"].ToString();
    }
    var expectedBytes = Encoding.UTF8.GetBytes(secret);
    var suppliedBytes = Encoding.UTF8.GetBytes(candidate);
    if (expectedBytes.Length != suppliedBytes.Length ||
        !CryptographicOperations.FixedTimeEquals(expectedBytes, suppliedBytes)) {
        context.Response.StatusCode = StatusCodes.Status401Unauthorized;
        await context.Response.WriteAsJsonAsync(new { error = "Unauthorized" });
        return;
    }
    try { await next(); }
    catch (DomainError error) {
        context.Response.StatusCode = error.StatusCode;
        await context.Response.WriteAsJsonAsync(new { error = error.Message });
    }
});

app.MapGet("/health", () => Results.Ok(new { status = "ok" }));
app.MapHub<StateHub>("/hubs/state");
app.MapGet("/api/state", (MissionCoordinator c) => c.Snapshot());
app.MapGet("/api/map", (MissionCoordinator c) => c.Map() is { } map ? Results.Ok(map) : Results.NotFound());
app.MapPost("/api/missions", async (CreateMissionRequest body, HttpRequest req, MissionCoordinator c) =>
    Results.Ok(await c.Create(body, req.Headers["Idempotency-Key"].ToString())));
app.MapPost("/api/missions/{id:guid}/confirm-load", (Guid id, MissionCoordinator c) => c.Confirm(id, "load"));
app.MapPost("/api/missions/{id:guid}/confirm-unload", (Guid id, MissionCoordinator c) => c.Confirm(id, "unload"));
app.MapPost("/api/missions/{id:guid}/cancel", (Guid id, MissionCoordinator c) => c.Cancel(id));
app.MapPost("/api/robot/arm", (MissionCoordinator c) => c.Arm());
app.MapPost("/api/robot/disarm", (MissionCoordinator c) => c.Disarm());
app.MapPost("/api/gateway/register", (RegisterGatewayRequest body, MissionCoordinator c) => c.Register(body));
app.MapPost("/api/gateway/heartbeat", async (GatewaySessionRequest body, MissionCoordinator c) => { await c.Heartbeat(body); return Results.Ok(); });
app.MapPost("/api/gateway/claim", (GatewaySessionRequest body, MissionCoordinator c) => c.Claim(body));
app.MapPost("/api/gateway/feedback", async (GoalFeedbackRequest body, MissionCoordinator c) => { await c.Feedback(body); return Results.Ok(); });
app.MapPost("/api/gateway/result", async (GoalResultRequest body, MissionCoordinator c) => { await c.Result(body); return Results.Ok(); });
app.MapPost("/api/gateway/telemetry", async (TelemetryRequest body, MissionCoordinator c) => { await c.Telemetry(body); return Results.Ok(); });
app.MapPost("/api/gateway/map", async (MapRequest body, MissionCoordinator c) => { await c.SetMap(body); return Results.Ok(); });
await app.RunAsync();
