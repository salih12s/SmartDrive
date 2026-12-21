using System.Text.Json;
using Microsoft.Data.Sqlite;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using MissionControl.Api;
using Xunit;

public sealed class SnapshotTests
{
    [Fact]
    public async Task HistoryLimitPreservesActiveMissionAndEntireQueue()
    {
        await using var connection = new SqliteConnection("Data Source=:memory:");
        await connection.OpenAsync();
        var services = new ServiceCollection();
        services.AddLogging();
        services.AddSignalR();
        services.AddSingleton<IConfiguration>(new ConfigurationBuilder().Build());
        services.AddSingleton<MapCache>();
        services.AddSingleton<MissionCoordinator>();
        services.AddDbContextFactory<MissionDb>(options => options.UseSqlite(connection));
        await using var provider = services.BuildServiceProvider();
        var coordinator = provider.GetRequiredService<MissionCoordinator>();
        await using var db = await provider.GetRequiredService<IDbContextFactory<MissionDb>>()
            .CreateDbContextAsync();
        await db.Database.EnsureCreatedAsync();

        var robot = new RobotRuntime();
        db.Robots.Add(robot);
        var start = DateTime.UtcNow;
        Mission Make(int i, string state) => new() {
            State = state, CreatedAt = start.AddSeconds(i), IdempotencyKey = $"job-{i}"
        };
        var active = Make(0, MissionStates.WaitingLoad);
        active.RobotId = robot.Id;
        db.Missions.Add(active);
        db.Missions.AddRange(Enumerable.Range(1, 101).Select(i => Make(i, MissionStates.Queued)));
        db.Missions.AddRange(Enumerable.Range(102, 101).Select(i => Make(i, MissionStates.Cancelled)));
        await db.SaveChangesAsync();

        var snapshot = JsonSerializer.SerializeToElement(await coordinator.Snapshot(), JsonSerializerOptions.Web);
        var missions = snapshot.GetProperty("missions").Deserialize<Mission[]>(JsonSerializerOptions.Web)!;
        Assert.True(snapshot.GetProperty("pendingMissions").GetBoolean());
        Assert.Equal(active.Id, Assert.Single(missions, m => m.State == MissionStates.WaitingLoad).Id);
        Assert.Equal(101, missions.Count(m => m.State == MissionStates.Queued));
        Assert.Equal(100, missions.Count(m => m.State == MissionStates.Cancelled));
        Assert.DoesNotContain(missions, m => m.IdempotencyKey == "job-102");
    }
}
