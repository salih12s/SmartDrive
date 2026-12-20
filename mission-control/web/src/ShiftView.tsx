import type { Robot, Station } from './types';

export function ShiftView({ robot, stations, sample, online }: {
  robot: Robot; stations: Station[]; sample: Record<string,string> | null; online: boolean;
}) {
  const n = (key: string) => Number(sample?.[key]);
  const pose = (x: number, y: number) => 'translate(' + (500+80*x) + ',' + (310-80*y) + ')';
  const seen = online && robot.x !== null && robot.y !== null && sample?.phase;
  const colors = ['#91bffc','#68e7cf','#f6cc81'];
  return <div className="delivery-view">
    <svg role="img" aria-label="Fabrika ve şarj istasyonu" viewBox="0 0 1000 620">
      <defs><pattern id="square" width="40" height="40" patternUnits="userSpaceOnUse">
        <path d="M0 40V0H40" fill="none" stroke="#30445a" /></pattern></defs>
      <rect x="140" y="30" width="720" height="560" rx="6" stroke="#657b92" fill="url(#square)" />
      {[[.95,.75,.42,2.3],[2.6,.75,.42,2.3],[-2.45,.85,.75,.72],[-3.6,2.05,.52,.85]].map(([x,y,w,h]) =>
        <rect key={x} transform={pose(x,y)} x={-40*w} y={-40*h} width={80*w} height={80*h} rx="4" fill="#385372" stroke="#718ea8" />)}
      {stations.map((s,i) => <g key={s.id} transform={pose(s.x,s.y)}>
        <rect x="-31" y="-59" width="62" height="28" fill={colors[i]} opacity=".65" />
        <rect x="-28" y="-24" width="56" height="48" stroke={colors[i]} fill="none" strokeDasharray="5 4"/>
        <text x="-40" y="-38" textAnchor="end" fontSize="18" fill={colors[i]}>{s.name}</text>
      </g>)}
      <g transform={pose(-1.85,-1.65)}><rect x="-30" y="-25" width="60" height="50" fill="#24514f" stroke="#56dcc1"/>
        <text y="50" textAnchor="middle" fontSize="18" fill="#56dcc1">D · Şarj</text></g>
      {seen && <>
        <g transform={pose(robot.x!,robot.y!) + ' rotate(' + -(robot.yaw ?? 0)*180/Math.PI + ')'}>
          <rect x="-26" y="-22" width="52" height="44" rx="8" fill="#cedce9" stroke="#061322" strokeWidth="3"/>
          <path d="M12 -9L23 0L12 9Z" fill="#107972"/>
          <path d={'M0 0L'+80*n('arm_x')+' '+(-80*n('arm_y'))} stroke="#8fb8cf" strokeWidth="9"/>
        </g>
        <circle transform={pose(n('part_x'),n('part_y'))} r="6" fill="#ff9e37" stroke="#fff"/>
        {sample.fork_x && <rect transform={pose(n('fork_x'),n('fork_y'))} x="-21" y="-22" width="42" height="44" rx="5" fill="#e9ae36"/>}
        {sample.walk_x && <circle transform={pose(n('walk_x'),n('walk_y'))} r="13" fill="#e98898"/>}
      </>}
    </svg>
    <div className="delivery-caption">{seen ? <>
      <strong>{sample.phase}</strong><span>Batarya %{sample.soc}</span>
      <span>{sample.jobs} teslimat</span><span>{sample.replans} yeni rota</span>
      <span>{sample.recoveries} toparlanma</span></> : <strong>{online ? 'Görev bekleniyor' : 'Bağlantı yok'}</strong>}
    </div>
  </div>;
}
