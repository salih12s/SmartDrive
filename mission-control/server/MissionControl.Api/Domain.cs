namespace MissionControl.Api;

public static class MissionStates
{
    public const string Queued = "QUEUED";
    public const string Assigned = "ASSIGNED";
    public const string ToPickup = "NAVIGATING_TO_PICKUP";
    public const string WaitingLoad = "WAITING_FOR_LOAD";
    public const string ToDropoff = "NAVIGATING_TO_DROPOFF";
    public const string WaitingUnload = "WAITING_FOR_UNLOAD";
    public const string Completed = "COMPLETED";
    public const string Cancelled = "CANCELLED";
    public const string Failed = "FAILED";
    public static readonly string[] Active = [Assigned, ToPickup, WaitingLoad, ToDropoff, WaitingUnload];
    public static bool IsTerminal(string value) => value is Completed or Cancelled or Failed;
}

public static class RobotStates
{
    public const string Offline = "OFFLINE";
    public const string Idle = "IDLE";
    public const string Assigned = "ASSIGNED";
    public const string Moving = "MOVING";
    public const string Waiting = "WAITING_FOR_OPERATOR";
    public const string Fault = "FAULT";
}

public sealed class Station
{
    public string Id { get; set; } = "";
    public string Name { get; set; } = "";
    public string Kind { get; set; } = "";
    public double X { get; set; }
    public double Y { get; set; }
    public double Yaw { get; set; }
}

public sealed class Mission
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public string PickupStationId { get; set; } = "";
    public string DropoffStationId { get; set; } = "";
    public int Priority { get; set; }
    public string State { get; set; } = MissionStates.Queued;
    public string? RobotId { get; set; }
    public string IdempotencyKey { get; set; } = "";
    public Guid? ActiveCommandId { get; set; }
    public string? FailureReason { get; set; }
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;
    public DateTime? StartedAt { get; set; }
    public DateTime? CompletedAt { get; set; }
    public double? LastDistanceRemainingM { get; set; }
    public double? LastNavigationTimeS { get; set; }
}

public sealed class RobotRuntime
{
    public string Id { get; set; } = "smartdrive-01";
    public string Status { get; set; } = RobotStates.Offline;
    public string Backend { get; set; } = "unknown";
    public string? GatewaySessionId { get; set; }
    public bool Armed { get; set; }
    public DateTime? LastSeenAt { get; set; }
    public double? X { get; set; }
    public double? Y { get; set; }
    public double? Yaw { get; set; }
    public double? LinearSpeedMps { get; set; }
    public double? AngularSpeedRadps { get; set; }
    public string? RouteJson { get; set; }
    public string? DiagnosticsJson { get; set; }
    public DateTime? TelemetryAt { get; set; }
}

public sealed class GatewayCommand
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid MissionId { get; set; }
    public string Kind { get; set; } = "navigate";
    public string Phase { get; set; } = "";
    public double? X { get; set; }
    public double? Y { get; set; }
    public double? Yaw { get; set; }
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    public DateTime? ClaimedAt { get; set; }
    public string? SessionId { get; set; }
}

public sealed class MissionEvent
{
    public long Id { get; set; }
    public Guid? MissionId { get; set; }
    public string Type { get; set; } = "";
    public string Message { get; set; } = "";
    public DateTime At { get; set; } = DateTime.UtcNow;
}

public sealed record CreateMissionRequest(string PickupStationId, string DropoffStationId, int Priority);
public sealed record RegisterGatewayRequest(string SessionId, string Backend);
public sealed record GatewaySessionRequest(string SessionId);
public sealed record GoalFeedbackRequest(string SessionId, Guid CommandId, double DistanceRemainingM, double NavigationTimeS);
public sealed record GoalResultRequest(string SessionId, Guid CommandId, string Status, string? Error);
public sealed record TelemetryRequest(string SessionId, double? X, double? Y, double? Yaw,
    double? LinearSpeedMps, double? AngularSpeedRadps, double[][]? Route,
    Dictionary<string, string>? Diagnostics, DateTime ObservedAt);
public sealed record MapRequest(string SessionId, int Width, int Height, double Resolution,
    double OriginX, double OriginY, sbyte[] Data);
