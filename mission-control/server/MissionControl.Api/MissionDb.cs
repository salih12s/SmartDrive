using Microsoft.EntityFrameworkCore;

namespace MissionControl.Api;

public sealed class MissionDb(DbContextOptions<MissionDb> options) : DbContext(options)
{
    public DbSet<Mission> Missions => Set<Mission>();
    public DbSet<Station> Stations => Set<Station>();
    public DbSet<RobotRuntime> Robots => Set<RobotRuntime>();
    public DbSet<GatewayCommand> Commands => Set<GatewayCommand>();
    public DbSet<MissionEvent> Events => Set<MissionEvent>();

    protected override void OnModelCreating(ModelBuilder model)
    {
        model.Entity<Station>().HasKey(x => x.Id);
        model.Entity<Mission>().HasKey(x => x.Id);
        model.Entity<Mission>().HasIndex(x => x.IdempotencyKey).IsUnique();
        model.Entity<Mission>().HasIndex(x => new { x.State, x.Priority, x.CreatedAt });
        model.Entity<Mission>().HasIndex(x => x.RobotId).IsUnique().HasFilter(
            "\"RobotId\" IS NOT NULL AND \"State\" IN ('ASSIGNED','NAVIGATING_TO_PICKUP','WAITING_FOR_LOAD','NAVIGATING_TO_DROPOFF','WAITING_FOR_UNLOAD')");
        model.Entity<RobotRuntime>().HasKey(x => x.Id);
        model.Entity<GatewayCommand>().HasKey(x => x.Id);
        model.Entity<GatewayCommand>().HasIndex(x => new { x.ClaimedAt, x.CreatedAt });
        model.Entity<MissionEvent>().HasKey(x => x.Id);
    }
}
