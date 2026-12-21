using System.Text.Json;
using Microsoft.AspNetCore.SignalR;
using Microsoft.EntityFrameworkCore;

namespace MissionControl.Api;

public sealed class DomainError(int statusCode, string message) : Exception(message)
{
    public int StatusCode { get; } = statusCode;
}

public sealed class StateHub : Hub;

public sealed class MapCache
{
    public object? Current { get; set; }
}

public sealed class MissionCoordinator(
    IDbContextFactory<MissionDb> factory,
    IHubContext<StateHub> hub,
    MapCache map,
    IConfiguration config)
{
    private readonly SemaphoreSlim gate = new(1, 1);
    private const string RobotId = "smartdrive-01";
    private string AllowedBackend => config["Mission:Backend"] ?? "gazebo";

    private bool FactoryShift => AllowedBackend is "gazebo-v3" or "isaac-v3";

    // One workpiece, so each queued pickup must follow the preceding drop.
    private static async Task<string> NextSource(MissionDb db, RobotRuntime robot)
    {
        var last = await db.Missions.Where(m => m.State == MissionStates.Queued ||
            MissionStates.Active.Contains(m.State)).OrderByDescending(m => m.CreatedAt).FirstOrDefaultAsync();
        if (last != null) return last.DropoffStationId;
        var diag = JsonSerializer.Deserialize<Dictionary<string,string>>(robot.DiagnosticsJson ?? "{}");
        return diag?.GetValueOrDefault("cargo") ?? "v3-a";
    }

    private static void Event(MissionDb db, Guid? id, string type, string message) =>
        db.Events.Add(new MissionEvent { MissionId = id, Type = type, Message = message });

    private async Task Notify() => await hub.Clients.All.SendAsync("changed", DateTime.UtcNow);

    private static async Task<RobotRuntime> Robot(MissionDb db) =>
        await db.Robots.SingleAsync(x => x.Id == RobotId);

    private static async Task<Mission?> Active(MissionDb db) =>
        await db.Missions.Where(x => x.RobotId == RobotId && MissionStates.Active.Contains(x.State))
            .SingleOrDefaultAsync();

    private async Task CancelDependents(MissionDb db, Mission mission)
    {
        if (!FactoryShift) return;
        foreach (var dependent in await db.Missions.Where(m => m.State == MissionStates.Queued &&
                 m.CreatedAt > mission.CreatedAt).ToListAsync()) {
            dependent.State = MissionStates.Cancelled;
            dependent.CompletedAt = dependent.UpdatedAt = DateTime.UtcNow;
            Event(db, dependent.Id, "cancelled", "Önceki teslimat tamamlanamadı");
        }
    }

    private async Task FailActive(MissionDb db, Mission? mission, string reason)
    {
        if (mission is null) return;
        await CancelDependents(db, mission);
        mission.State = MissionStates.Failed;
        mission.FailureReason = reason;
        mission.ActiveCommandId = null;
        mission.UpdatedAt = DateTime.UtcNow;
        mission.CompletedAt = mission.UpdatedAt;
        Event(db, mission.Id, "mission_failed", reason);
    }

    private static void EnqueueNavigate(MissionDb db, Mission mission, Station station, string phase)
    {
        var command = new GatewayCommand {
            MissionId = mission.Id, Phase = phase, X = station.X, Y = station.Y, Yaw = station.Yaw
        };
        db.Commands.Add(command);
        mission.ActiveCommandId = command.Id;
        mission.State = phase == "pickup" ? MissionStates.ToPickup : MissionStates.ToDropoff;
        mission.UpdatedAt = DateTime.UtcNow;
        Event(db, mission.Id, "navigation_started", phase);
    }

    private static async Task StartNext(MissionDb db, RobotRuntime robot)
    {
        if (!robot.Armed || robot.Status == RobotStates.Offline || await Active(db) is not null)
            return;
        var next = await db.Missions.Where(x => x.State == MissionStates.Queued)
            .OrderByDescending(x => x.Priority).ThenBy(x => x.CreatedAt).FirstOrDefaultAsync();
        if (next is null) { robot.Status = RobotStates.Idle; return; }
        next.RobotId = RobotId;
        next.State = MissionStates.Assigned;
        next.StartedAt = next.UpdatedAt = DateTime.UtcNow;
        robot.Status = RobotStates.Assigned;
        Event(db, next.Id, "assigned", RobotId);
        var station = await db.Stations.SingleAsync(x => x.Id == next.PickupStationId);
        EnqueueNavigate(db, next, station, "pickup");
        robot.Status = RobotStates.Moving;
    }

    public async Task<object> Snapshot()
    {
        await using var db = await factory.CreateDbContextAsync();
        var robot = await Robot(db);
        // Only history is bounded. Older pending jobs still need operator controls.
        var pending = db.Missions.Where(x => x.State == MissionStates.Queued ||
            MissionStates.Active.Contains(x.State));
        var history = db.Missions.Where(x => x.State == MissionStates.Completed ||
            x.State == MissionStates.Cancelled || x.State == MissionStates.Failed)
            .OrderByDescending(x => x.CreatedAt).ThenByDescending(x => x.Id).Take(100);
        var missions = await pending.Concat(history)
            .OrderByDescending(x => x.CreatedAt).ThenByDescending(x => x.Id).ToListAsync();
        var pendingMissions = missions.Any(x => !MissionStates.IsTerminal(x.State));
        var stations = await db.Stations.OrderBy(x => x.Id).ToListAsync();
        var events = await db.Events.OrderByDescending(x => x.Id).Take(100).ToListAsync();
        return new { robot, missions, pendingMissions, stations, events,
            nextSource = FactoryShift ? await NextSource(db, robot) : null, mapAvailable = map.Current is not null, backend = AllowedBackend };
    }

    public object? Map() => map.Current;

    public async Task<Mission> Create(CreateMissionRequest request, string key)
    {
        if (string.IsNullOrWhiteSpace(key) || key.Length > 128) throw new DomainError(400, "Idempotency-Key required (1–128 chars)");
        if (request.Priority is < 0 or > 100) throw new DomainError(400, "Priority must be 0–100");
        if (request.PickupStationId == request.DropoffStationId) throw new DomainError(400, "Pickup and dropoff must differ");
        await gate.WaitAsync();
        try {
            await using var db = await factory.CreateDbContextAsync();
            var existing = await db.Missions.SingleOrDefaultAsync(x => x.IdempotencyKey == key);
            if (existing is not null) {
                if (existing.PickupStationId != request.PickupStationId ||
                    existing.DropoffStationId != request.DropoffStationId || existing.Priority != request.Priority)
                    throw new DomainError(409, "Idempotency key reused with different content");
                return existing;
            }
            var stations = await db.Stations.Where(x =>
                x.Id == request.PickupStationId || x.Id == request.DropoffStationId).ToListAsync();
            if (FactoryShift) {
                if (request.Priority != 0 || stations.Count != 2 || stations.Any(x => x.Kind != "transfer"))
                    throw new DomainError(400, "Factory transfers use FIFO, priority 0 and stations A/B/C");
                if (request.PickupStationId != await NextSource(db, await Robot(db)))
                    throw new DomainError(409, "Küpün sıradaki istasyonu değişti. Kuyruğu yenileyin.");
            } else if (stations.Count != 2 ||
                !stations.Any(x => x.Id == request.PickupStationId && x.Kind == "pickup") ||
                !stations.Any(x => x.Id == request.DropoffStationId && x.Kind == "dropoff"))
                throw new DomainError(400, "Invalid pickup or dropoff station");
            var mission = new Mission { PickupStationId = request.PickupStationId,
                DropoffStationId = request.DropoffStationId, Priority = request.Priority, IdempotencyKey = key };
            db.Missions.Add(mission);
            Event(db, mission.Id, "queued", "Transport mission created");
            await db.SaveChangesAsync();
            await StartNext(db, await Robot(db));
            await db.SaveChangesAsync();
            await Notify();
            return mission;
        } finally { gate.Release(); }
    }

    public async Task<Mission> Confirm(Guid id, string stage)
    {
        await gate.WaitAsync();
        try {
            await using var db = await factory.CreateDbContextAsync();
            var mission = await db.Missions.SingleOrDefaultAsync(x => x.Id == id) ?? throw new DomainError(404, "Mission not found");
            if (stage == "load" && mission.State == MissionStates.ToDropoff ||
                stage == "unload" && mission.State == MissionStates.Completed) return mission;
            var expected = stage == "load" ? MissionStates.WaitingLoad : MissionStates.WaitingUnload;
            if (mission.State != expected) throw new DomainError(409, $"Mission is {mission.State}");
            var robot = await Robot(db);
            if (!robot.Armed || robot.Status == RobotStates.Offline) throw new DomainError(409, "Robot is not armed and online");
            if (stage == "load") {
                var dropoff = await db.Stations.SingleAsync(x => x.Id == mission.DropoffStationId);
                Event(db, id, "load_confirmed", "Operator confirmed loading");
                EnqueueNavigate(db, mission, dropoff, "dropoff");
                robot.Status = RobotStates.Moving;
            } else {
                mission.State = MissionStates.Completed;
                mission.ActiveCommandId = null;
                mission.CompletedAt = mission.UpdatedAt = DateTime.UtcNow;
                robot.Status = RobotStates.Idle;
                Event(db, id, "unload_confirmed", "Operator confirmed unloading; mission completed");
                await db.SaveChangesAsync();
                await StartNext(db, robot);
            }
            await db.SaveChangesAsync();
            await Notify();
            return mission;
        } finally { gate.Release(); }
    }

    public async Task<Mission> Cancel(Guid id)
    {
        await gate.WaitAsync();
        try {
            await using var db = await factory.CreateDbContextAsync();
            var mission = await db.Missions.SingleOrDefaultAsync(x => x.Id == id) ?? throw new DomainError(404, "Mission not found");
            if (mission.State == MissionStates.Cancelled) return mission;
            if (MissionStates.IsTerminal(mission.State)) throw new DomainError(409, $"Mission is {mission.State}");
            var active = mission.RobotId is not null;
            await CancelDependents(db, mission);
            mission.State = MissionStates.Cancelled;
            mission.ActiveCommandId = null;
            mission.CompletedAt = mission.UpdatedAt = DateTime.UtcNow;
            Event(db, id, "cancelled", "Operator cancelled mission");
            if (active) {
                var robot = await Robot(db);
                robot.Armed = false; // explicit re-arm prevents the next queued task from moving
                robot.Status = RobotStates.Idle;
                db.Commands.RemoveRange(await db.Commands.Where(x => x.MissionId == id && x.ClaimedAt == null).ToListAsync());
                db.Commands.Add(new GatewayCommand { MissionId = id, Kind = "cancel" });
            }
            await db.SaveChangesAsync();
            await Notify();
            return mission;
        } finally { gate.Release(); }
    }

    public async Task<RobotRuntime> Arm()
    {
        await gate.WaitAsync();
        try {
            await using var db = await factory.CreateDbContextAsync();
            var robot = await Robot(db);
            if (robot.LastSeenAt is null || DateTime.UtcNow - robot.LastSeenAt > TimeSpan.FromSeconds(5) ||
                robot.Status == RobotStates.Offline || robot.Backend != AllowedBackend)
                throw new DomainError(409, "Gateway must be online in the configured simulation backend");
            if (robot.DiagnosticsJson?.Contains("ERROR:", StringComparison.OrdinalIgnoreCase) == true ||
                robot.DiagnosticsJson?.Contains("FAULT", StringComparison.OrdinalIgnoreCase) == true)
                throw new DomainError(409, "Robot diagnostics report a fault");
            robot.Armed = true;
            Event(db, null, "armed", "Operator enabled mission dispatch");
            await StartNext(db, robot);
            await db.SaveChangesAsync();
            await Notify();
            return robot;
        } finally { gate.Release(); }
    }

    public async Task<RobotRuntime> Disarm()
    {
        await gate.WaitAsync();
        try {
            await using var db = await factory.CreateDbContextAsync();
            var robot = await Robot(db);
            robot.Armed = false;
            var active = await Active(db);
            if (active is not null) {
                await FailActive(db, active, "Operator disarmed robot");
                db.Commands.RemoveRange(await db.Commands.Where(x => x.MissionId == active.Id && x.ClaimedAt == null).ToListAsync());
                db.Commands.Add(new GatewayCommand { MissionId = active.Id, Kind = "cancel" });
            }
            robot.Status = robot.Status == RobotStates.Offline ? RobotStates.Offline : RobotStates.Idle;
            Event(db, null, "disarmed", "Operator disabled mission dispatch");
            await db.SaveChangesAsync();
            await Notify();
            return robot;
        } finally { gate.Release(); }
    }

    private static void Verify(RobotRuntime robot, string sessionId)
    {
        if (string.IsNullOrWhiteSpace(sessionId) || robot.GatewaySessionId != sessionId)
            throw new DomainError(409, "Stale gateway session");
    }

    public async Task<RobotRuntime> Register(RegisterGatewayRequest request)
    {
        if (request.Backend != AllowedBackend || request.Backend is not ("gazebo" or "isaac" or "gazebo-v2" or "gazebo-v3" or "isaac-v3"))
            throw new DomainError(403, "Mission gateway is limited to the configured simulation backend");
        if (string.IsNullOrWhiteSpace(request.SessionId) || request.SessionId.Length > 128)
            throw new DomainError(400, "Invalid session ID");
        await gate.WaitAsync();
        try {
            await using var db = await factory.CreateDbContextAsync();
            var robot = await Robot(db);
            await FailActive(db, await Active(db), "Gateway reconnected; operator re-arm required");
            db.Commands.RemoveRange(await db.Commands.Where(x => x.ClaimedAt == null).ToListAsync());
            if (FactoryShift) robot.DiagnosticsJson = null;
            robot.GatewaySessionId = request.SessionId;
            robot.Backend = request.Backend;
            robot.Armed = false;
            robot.Status = RobotStates.Idle;
            robot.LastSeenAt = DateTime.UtcNow;
            Event(db, null, "gateway_registered", request.Backend);
            await db.SaveChangesAsync();
            await Notify();
            return robot;
        } finally { gate.Release(); }
    }

    public async Task Heartbeat(GatewaySessionRequest request)
    {
        await gate.WaitAsync();
        try {
            await using var db = await factory.CreateDbContextAsync();
            var robot = await Robot(db);
            Verify(robot, request.SessionId);
            robot.LastSeenAt = DateTime.UtcNow;
            if (robot.Status == RobotStates.Offline) robot.Status = RobotStates.Idle;
            await db.SaveChangesAsync();
        } finally { gate.Release(); }
    }

    public async Task<GatewayCommand?> Claim(GatewaySessionRequest request)
    {
        await gate.WaitAsync();
        try {
            await using var db = await factory.CreateDbContextAsync();
            var robot = await Robot(db);
            Verify(robot, request.SessionId);
            var command = await db.Commands.Where(x => x.ClaimedAt == null &&
                    (x.Kind == "cancel" || robot.Armed))
                .OrderBy(x => x.Kind == "cancel" ? 0 : 1).ThenBy(x => x.CreatedAt)
                .FirstOrDefaultAsync();
            if (command is not null) {
                command.ClaimedAt = DateTime.UtcNow;
                command.SessionId = request.SessionId;
                await db.SaveChangesAsync();
            }
            return command;
        } finally { gate.Release(); }
    }

    public async Task Feedback(GoalFeedbackRequest request)
    {
        if (!double.IsFinite(request.DistanceRemainingM) || request.DistanceRemainingM < 0 ||
            !double.IsFinite(request.NavigationTimeS) || request.NavigationTimeS < 0) return;
        await gate.WaitAsync();
        try {
            await using var db = await factory.CreateDbContextAsync();
            Verify(await Robot(db), request.SessionId);
            var mission = await db.Missions.SingleOrDefaultAsync(x => x.ActiveCommandId == request.CommandId);
            if (mission is null) return;
            mission.LastDistanceRemainingM = request.DistanceRemainingM;
            mission.LastNavigationTimeS = request.NavigationTimeS;
            await db.SaveChangesAsync();
            await Notify();
        } finally { gate.Release(); }
    }

    public async Task Result(GoalResultRequest request)
    {
        await gate.WaitAsync();
        try {
            await using var db = await factory.CreateDbContextAsync();
            var robot = await Robot(db);
            Verify(robot, request.SessionId);
            var mission = await db.Missions.SingleOrDefaultAsync(x => x.ActiveCommandId == request.CommandId);
            if (mission is null) return; // duplicate or stale result
            mission.ActiveCommandId = null;
            mission.UpdatedAt = DateTime.UtcNow;
            if (AllowedBackend == "gazebo-v2" || FactoryShift) {
                if (request.Status == "LOADED" && mission.State == MissionStates.ToPickup) {
                    Event(db, mission.Id, "load_verified", $"{char.ToUpperInvariant(mission.PickupStationId[^1])} · Kavrama ve taşıma pozisyonu doğrulandı");
                    var station = await db.Stations.SingleAsync(x => x.Id == mission.DropoffStationId);
                    EnqueueNavigate(db, mission, station, "dropoff");
                } else if (request.Status == "DELIVERED" && mission.State == MissionStates.ToDropoff) {
                    mission.State = MissionStates.Completed;
                    mission.CompletedAt = mission.UpdatedAt;
                    robot.Status = RobotStates.Idle;
                    Event(db, mission.Id, "delivery_verified", $"{char.ToUpperInvariant(mission.DropoffStationId[^1])} · Bırakma ve kolun toplanması doğrulandı");
                    await db.SaveChangesAsync();
                    await StartNext(db, robot);
                } else {
                    await FailActive(db, mission, $"{AllowedBackend} {request.Status}: {request.Error ?? "unexpected phase"}");
                    robot.Armed = false;
                    robot.Status = RobotStates.Fault;
                }
            } else if (request.Status == "SUCCEEDED" && mission.State == MissionStates.ToPickup) {
                mission.State = MissionStates.WaitingLoad;
                robot.Status = RobotStates.Waiting;
                Event(db, mission.Id, "pickup_arrived", "Waiting for operator load confirmation");
            } else if (request.Status == "SUCCEEDED" && mission.State == MissionStates.ToDropoff) {
                mission.State = MissionStates.WaitingUnload;
                robot.Status = RobotStates.Waiting;
                Event(db, mission.Id, "dropoff_arrived", "Waiting for operator unload confirmation");
            } else {
                await FailActive(db, mission, $"Nav2 {request.Status}: {request.Error ?? "unknown"}");
                robot.Armed = false;
                robot.Status = RobotStates.Fault;
            }
            await db.SaveChangesAsync();
            await Notify();
        } finally { gate.Release(); }
    }

    public async Task Telemetry(TelemetryRequest request)
    {
        var values = new[] { request.X, request.Y, request.Yaw, request.LinearSpeedMps, request.AngularSpeedRadps };
        if (values.Any(x => x.HasValue && !double.IsFinite(x.Value)) || request.Route?.Length > 8192 ||
            request.Route?.Any(point => point is null || point.Length != 2 || point.Any(value => !double.IsFinite(value))) == true ||
            request.Diagnostics?.Count > 50) throw new DomainError(400, "Invalid telemetry");
        await gate.WaitAsync();
        try {
            await using var db = await factory.CreateDbContextAsync();
            var robot = await Robot(db);
            Verify(robot, request.SessionId);
            robot.LastSeenAt = DateTime.UtcNow;
            robot.X = request.X; robot.Y = request.Y; robot.Yaw = request.Yaw;
            robot.LinearSpeedMps = request.LinearSpeedMps;
            robot.AngularSpeedRadps = request.AngularSpeedRadps;
            if (request.Route is not null) robot.RouteJson = JsonSerializer.Serialize(request.Route);
            if (request.Diagnostics is not null) {
                var previous = robot.DiagnosticsJson is null
                    ? new Dictionary<string, string>()
                    : JsonSerializer.Deserialize<Dictionary<string, string>>(robot.DiagnosticsJson) ?? new();
                var faultLines = request.Diagnostics.Where(x => !x.Key.Contains('/') &&
                    (x.Value.StartsWith("ERROR:", StringComparison.OrdinalIgnoreCase) ||
                     x.Value.Contains("FAULT", StringComparison.OrdinalIgnoreCase))).ToList();
                foreach (var fault in faultLines) {
                    if (!previous.TryGetValue(fault.Key, out var old) || old != fault.Value)
                        Event(db, null, "diagnostic_fault", $"{fault.Key}: {fault.Value}");
                }
                if (faultLines.Count > 0 && robot.Armed) {
                    var active = await Active(db);
                    if (active is not null) {
                        await FailActive(db, active, "ROS diagnostic fault");
                        db.Commands.RemoveRange(await db.Commands.Where(x => x.MissionId == active.Id && x.ClaimedAt == null).ToListAsync());
                        db.Commands.Add(new GatewayCommand { MissionId = active.Id, Kind = "cancel" });
                    }
                    robot.Armed = false;
                    robot.Status = RobotStates.Fault;
                }
                robot.DiagnosticsJson = JsonSerializer.Serialize(request.Diagnostics);
            }
            robot.TelemetryAt = DateTime.UtcNow;
            await db.SaveChangesAsync();
            await Notify();
        } finally { gate.Release(); }
    }

    public async Task SetMap(MapRequest request)
    {
        await using var db = await factory.CreateDbContextAsync();
        Verify(await Robot(db), request.SessionId);
        if (request.Width is < 1 or > 1000 || request.Height is < 1 or > 1000 ||
            request.Width * request.Height != request.Data.Length ||
            !double.IsFinite(request.Resolution) || request.Resolution is <= 0 or > 1)
            throw new DomainError(400, "Invalid occupancy grid");
        map.Current = new { request.Width, request.Height, request.Resolution,
            request.OriginX, request.OriginY, request.Data, at = DateTime.UtcNow };
        await hub.Clients.All.SendAsync("mapChanged");
    }

    public async Task CheckTimeout()
    {
        await gate.WaitAsync();
        try {
            await using var db = await factory.CreateDbContextAsync();
            var robot = await Robot(db);
            if (robot.Status == RobotStates.Offline || robot.LastSeenAt is null ||
                DateTime.UtcNow - robot.LastSeenAt <= TimeSpan.FromSeconds(6)) return;
            await FailActive(db, await Active(db), "Mission gateway heartbeat lost");
            db.Commands.RemoveRange(await db.Commands.Where(x => x.ClaimedAt == null).ToListAsync());
            robot.Armed = false;
            robot.Status = RobotStates.Offline;
            robot.GatewaySessionId = null;
            Event(db, null, "gateway_offline", "Heartbeat exceeded 6 seconds");
            await db.SaveChangesAsync();
            await Notify();
        } finally { gate.Release(); }
    }
}

public sealed class HeartbeatWatchdog(IServiceScopeFactory scopes) : BackgroundService
{
    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        while (!stoppingToken.IsCancellationRequested) {
            await Task.Delay(TimeSpan.FromSeconds(2), stoppingToken);
            using var scope = scopes.CreateScope();
            await scope.ServiceProvider.GetRequiredService<MissionCoordinator>().CheckTimeout();
        }
    }
}
