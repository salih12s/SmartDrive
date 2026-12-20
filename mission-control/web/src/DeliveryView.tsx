import type { Robot, Station } from './types';

const phases: Record<string, string> = {
  drive: 'Nav2 sürüşü', brake: 'Duruş kontrolü', dock: 'Görsel yanaşma', scan: 'RGB-D tarama',
  unfold: 'Kol açılıyor', approach: 'Küpe yaklaşma', grip: 'Kavrama', lift: 'Kaldırma',
  carry: 'Taşıma pozisyonu', loaded: 'Yük doğrulandı', extend: 'Bırakma noktasına yaklaşma',
  lower: 'İndirme', release: 'Bırakma', retract: 'Geri çekilme', fold: 'Toplanma', parked: 'Park',
};

export function DeliveryView({ robot, stations, sample, online, active }: {
  robot: Robot; stations: Station[]; sample: Record<string, string> | null; online: boolean; active: boolean;
}) {
  const x = (m: number) => 438 + 226 * m;
  const y = (m: number) => 310 - 226 * m;
  const value = (key: string) => Number(sample?.[key]);
  const seen = online && sample?.phase && robot.x !== null && robot.y !== null;
  const reach = .36 * Math.cos(value('shoulder_pitch')) +
    .32 * Math.cos(value('shoulder_pitch') + value('elbow_pitch'));
  const phase = !online ? 'Bağlantı yok' : !active ? 'Son ölçüm' : 'Canlı ölçüm';
  return <div className="delivery-view">
    <svg role="img" aria-label="A ve B istasyonları, robot kolu ve küpün üstten görünümü" viewBox="0 0 1000 470">
      <defs>
        <pattern id="floor-grid" width="45.2" height="45.2" patternUnits="userSpaceOnUse">
          <path d="M45.2 0H0V45.2" fill="none" stroke="#344964" />
        </pattern>
      </defs>
      <rect width="1000" height="470" fill="url(#floor-grid)" />
      <path d="M36 225H964 M36 395H964" stroke="#72869d" strokeWidth="2" strokeDasharray="20 8" />
      <path d="M122 310H800" stroke="#50c9bf" strokeDasharray="7 7" strokeWidth="3" />
      <text x="122" y="201" fill="#b5c8dc" fontSize="18" textAnchor="middle">Başlangıç</text>
      {stations.map(s => {
        const pickup = s.kind === 'pickup';
        const accent = pickup ? '#85b9ff' : '#50e0bd';
        return <g key={s.id} transform={`translate(${x(s.x)} ${y(s.y)})`}>
          <text y="-193" fill={accent} textAnchor="middle" fontSize="21" fontWeight="600">{s.name}</text>
          <rect x="-86" y="-165" width="172" height="81" rx="5" fill="#374c61" stroke="#8295ab" />
          <rect x={pickup ? 28 : -53} y="-130" width="25" height="25" fill={accent} opacity=".85" />
          <rect x={pickup ? -36 : 27} y="-147" width="9" height="36" fill="#ff6474" />
          <rect x="-78" y="-67" width="156" height="134" rx="6" stroke={accent} fill="none" strokeDasharray="12 5" strokeWidth="2" />
          <text y="116" fontSize="16" textAnchor="middle" fill="#b5c8dc">ArUco {pickup ? '07' : '12'}</text>
        </g>;
      })}
      {seen && <>
        <g transform={`translate(${x(robot.x!)} ${y(robot.y!)}) rotate(${-(robot.yaw ?? 0)*180/Math.PI})`}>
          <rect x="-73" y="-60" width="146" height="120" rx="19" fill="#cfdae5" stroke="#101928" strokeWidth="5" />
          <rect x="-65" y="-51" width="130" height="102" rx="14" fill="#637992" />
          <path d="M48 -12L61 0L48 12Z" fill="#91fff6" />
          <g transform={`rotate(${-value('shoulder_pan')*180/Math.PI})`}>
            <circle r="21" fill="#132132" stroke="#5be4d3" strokeWidth="3" />
            <path d={`M0 0H${226*reach}`} stroke="#f5faff" strokeWidth="14" strokeLinecap="round" />
            <circle cx={226*reach} r="10" fill="#132132" stroke="#f5faff" strokeWidth="3" />
          </g>
        </g>
        <rect x={x(value('part_x'))-6} y={y(value('part_y'))-6} width="12" height="12" fill="#ff9527" stroke="#fff0cb" strokeWidth="2" />
      </>}
    </svg>
    <div className="delivery-caption">
      <span>{seen ? phase : !online ? phase : active ? 'İlk ölçüm bekleniyor' : 'Görev bekleniyor'}</span>
      {seen && <><strong>{phases[sample.phase] ?? sample.phase}</strong>
        <span>Çene {Math.round(1000*(value('left_finger')+value('right_finger')))} mm</span>
        <span>Küp merkezi {Math.round(1000*value('part_z'))} mm</span></>}
    </div>
  </div>;
}
