export type Station = { id: string; name: string; kind: string; x: number; y: number; yaw: number };
export type Mission = {
  id: string; pickupStationId: string; dropoffStationId: string; priority: number;
  state: string; failureReason: string | null; createdAt: string; startedAt: string | null;
  completedAt: string | null; lastDistanceRemainingM: number | null;
  lastNavigationTimeS: number | null;
};
export type Robot = {
  id: string; status: string; backend: string; armed: boolean; lastSeenAt: string | null;
  x: number | null; y: number | null; yaw: number | null;
  linearSpeedMps: number | null; angularSpeedRadps: number | null;
  routeJson: string | null; diagnosticsJson: string | null; telemetryAt: string | null;
};
export type Event = { id: number; missionId: string | null; type: string; message: string; at: string };
export type Snapshot = { nextSource?: string | null; robot: Robot; missions: Mission[]; stations: Station[];
  events: Event[]; mapAvailable: boolean; backend: string };
export type Grid = { width: number; height: number; resolution: number;
  originX: number; originY: number; data: number[]; at: string };
export type RoutePoint = [number, number];

export function routeToStation(value: string | null, target: Station | undefined): RoutePoint[] {
  if (!value || !target) return [];
  try {
    const points: unknown = JSON.parse(value);
    if (!Array.isArray(points) || points.length < 2 ||
        !points.every(point => Array.isArray(point) && Number.isFinite(point[0]) && Number.isFinite(point[1]))) return [];
    const [endX, endY] = points[points.length - 1];
    // The previous leg can still be present in telemetry before Nav2 replans.
    return Math.hypot(endX - target.x, endY - target.y) <= 0.25 ? points : [];
  } catch {
    return [];
  }
}

export const activeStates = new Set([
  'ASSIGNED', 'NAVIGATING_TO_PICKUP', 'WAITING_FOR_LOAD',
  'NAVIGATING_TO_DROPOFF', 'WAITING_FOR_UNLOAD'
]);
export const labels: Record<string, string> = {
  QUEUED: 'Kuyrukta', ASSIGNED: 'Atandı', NAVIGATING_TO_PICKUP: 'Yüklemeye gidiyor',
  WAITING_FOR_LOAD: 'Yükleme onayı bekliyor', NAVIGATING_TO_DROPOFF: 'Teslimata gidiyor',
  WAITING_FOR_UNLOAD: 'Boşaltma onayı bekliyor', COMPLETED: 'Tamamlandı',
  CANCELLED: 'İptal edildi', FAILED: 'Başarısız', IDLE: 'Hazır', OFFLINE: 'Çevrimdışı',
  MOVING: 'Hareket ediyor', WAITING_FOR_OPERATOR: 'Operatör bekliyor', FAULT: 'Arıza'
};
export function duration(mission: Mission): string {
  if (!mission.startedAt) return '—';
  const end = mission.completedAt ? new Date(mission.completedAt) : new Date();
  const seconds = Math.max(0, Math.round((end.getTime() - new Date(mission.startedAt).getTime()) / 1000));
  return `${Math.floor(seconds / 60)} dk ${seconds % 60} sn`;
}
