import { useEffect, useMemo, useRef } from 'react';
import { Canvas, useThree } from '@react-three/fiber';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { CanvasTexture, CatmullRomCurve3, Color, Vector3 } from 'three';
import type { Grid, Mission, Robot, Station } from './types';

export type CameraMode = 'iso' | 'top' | 'follow';
export type Quality = 'high' | 'low';

// Coordinates and collision envelopes mirror smartdrive_factory.sdf. The extra
// rack trim, crates, lights and painted lanes are presentation only: they are
// never fed into Gazebo, Isaac, SLAM, costmaps or collision checking.
const walls = [
  { x: 4.5, y: 0, width: 0.16, depth: 7.2 },
  { x: -4.5, y: 0, width: 0.16, depth: 7.2 },
  { x: 0, y: 3.5, width: 9, depth: 0.16 },
  { x: 0, y: -3.5, width: 9, depth: 0.16 }
];
const rackCenters = [0.95, 2.6];

function CameraRig({ mode, focus, robot, zoomStep, resetToken }: {
  mode: CameraMode; focus: Station | null; robot: Robot; zoomStep: number; resetToken: number;
}) {
  const { camera, gl, invalidate } = useThree();
  const controls = useRef<OrbitControls | null>(null);
  const targetX = mode === 'follow' ? (robot.x ?? 0) : (focus?.x ?? 0);
  const targetZ = mode === 'follow' ? -(robot.y ?? 0) : -(focus?.y ?? 0);
  const target = useMemo(() => new Vector3(targetX, 0, targetZ), [targetX, targetZ]);

  useEffect(() => {
    const orbit = new OrbitControls(camera, gl.domElement);
    orbit.enableDamping = false;
    orbit.enablePan = true;
    orbit.minDistance = 2;
    orbit.maxDistance = 25;
    orbit.maxPolarAngle = Math.PI * 0.49;
    const changed = () => invalidate();
    orbit.addEventListener('change', changed);
    controls.current = orbit;
    return () => { orbit.removeEventListener('change', changed); orbit.dispose(); controls.current = null; };
  }, [camera, gl, invalidate]);

  useEffect(() => {
    const orbit = controls.current;
    if (!orbit) return;
    const current = orbit.target.clone();
    if (mode === 'follow') camera.position.add(target.clone().sub(current));
    else if (mode === 'top') camera.position.copy(target.clone().add(new Vector3(0, 10.5, 0.001)));
    else camera.position.copy(target.clone().add(new Vector3(6.8, 7.8, 8.6)));
    orbit.target.copy(target);
    orbit.update();
    invalidate();
  }, [mode, target, resetToken, camera, invalidate]);

  useEffect(() => {
    if (!zoomStep || !controls.current) return;
    const orbit = controls.current;
    camera.position.sub(orbit.target).multiplyScalar(zoomStep > 0 ? 0.8 : 1.25).add(orbit.target);
    orbit.update();
    invalidate();
  }, [zoomStep, camera, invalidate]);
  return null;
}

function Floor({ quality }: { quality: Quality }) {
  const dashes = useMemo(() => Array.from({ length: 14 }, (_, i) => -3.9 + i * 0.6), []);
  return <group>
    <mesh position={[0, -0.055, 0]} receiveShadow={quality === 'high'}>
      <boxGeometry args={[9.1, 0.1, 7.1]} />
      <meshStandardMaterial color="#26313a" roughness={0.88} />
    </mesh>
    <mesh position={[0, 0.001, 1.65]}>
      <boxGeometry args={[8.75, 0.004, 1.25]} />
      <meshStandardMaterial color="#303c43" roughness={0.9} />
    </mesh>
    {[-2.36, -0.94].map(z => <mesh key={z} position={[0, 0.006, z * -1]}>
      <boxGeometry args={[8.55, 0.007, 0.025]} />
      <meshBasicMaterial color="#a47839" />
    </mesh>)}
    {dashes.map(x => <mesh key={x} position={[x, 0.008, 1.65]}>
      <boxGeometry args={[0.28, 0.008, 0.022]} />
      <meshBasicMaterial color="#d1aa5f" />
    </mesh>)}
    {[-3.4, -2.2, -1, 0.2, 1.4, 2.6, 3.8].map(x => <mesh key={x} position={[x, 0.004, -2.8]}>
      <boxGeometry args={[0.012, 0.006, 0.55]} />
      <meshBasicMaterial color="#607078" />
    </mesh>)}
  </group>;
}

function Wall({ x, y, width, depth }: { x: number; y: number; width: number; depth: number }) {
  return <group position={[x, 0, -y]}>
    <mesh position={[0, 0.6, 0]} castShadow receiveShadow>
      <boxGeometry args={[width, 1.2, depth]} />
      <meshStandardMaterial color="#41545b" metalness={0.35} roughness={0.62} />
    </mesh>
    <mesh position={[0, 1.2, 0]}>
      <boxGeometry args={[width + 0.03, 0.035, depth + 0.03]} />
      <meshStandardMaterial color="#55a9ab" metalness={0.6} roughness={0.38} />
    </mesh>
  </group>;
}

function Rack({ x, quality }: { x: number; quality: Quality }) {
  const shelves = [0.12, 0.63, 1.15];
  return <group position={[x, 0, -0.75]}>
    {[-0.17, 0.17].flatMap(dx => [-1.1, 1.1].map(dz => <mesh key={`${dx}-${dz}`} position={[dx, 0.675, dz]} castShadow={quality === 'high'}>
      <boxGeometry args={[0.055, 1.35, 0.055]} />
      <meshStandardMaterial color="#6e8891" metalness={0.75} roughness={0.32} />
    </mesh>))}
    {shelves.map(h => <mesh key={h} position={[0, h, 0]} castShadow={quality === 'high'}>
      <boxGeometry args={[0.42, 0.045, 2.3]} />
      <meshStandardMaterial color="#54727e" metalness={0.7} roughness={0.4} />
    </mesh>)}
    {quality === 'high' && [-0.72, 0, 0.72].map((z, i) => <group key={z} position={[0, 0.33, z]}>
      <mesh castShadow><boxGeometry args={[0.31, 0.35, 0.42]} /><meshStandardMaterial color={i === 1 ? '#b98c50' : '#99724a'} roughness={0.88} /></mesh>
      <mesh position={[0, 0.178, 0]}><boxGeometry args={[0.29, 0.008, 0.025]} /><meshBasicMaterial color="#d5b787" /></mesh>
    </group>)}
    <mesh position={[0, 1.33, 0]}><boxGeometry args={[0.47, 0.055, 2.34]} /><meshStandardMaterial color="#253946" metalness={0.8} /></mesh>
  </group>;
}

function Storage({ x, y, pallet = false }: { x: number; y: number; pallet?: boolean }) {
  return <group position={[x, 0, -y]}>
    {[-0.25, 0, 0.25].map(z => <mesh key={z} position={[0, 0.055, z * (pallet ? 1.4 : 1)]}>
      <boxGeometry args={[pallet ? 0.5 : 0.7, 0.11, 0.13]} />
      <meshStandardMaterial color="#5a4332" roughness={0.95} />
    </mesh>)}
    <mesh position={[0, pallet ? 0.28 : 0.39, 0]} castShadow>
      <boxGeometry args={pallet ? [0.5, 0.39, 0.8] : [0.73, 0.52, 0.7]} />
      <meshStandardMaterial color={pallet ? '#a77848' : '#bd8b53'} roughness={0.9} />
    </mesh>
    <mesh position={[0, pallet ? 0.48 : 0.65, 0]}><boxGeometry args={pallet ? [0.49, 0.01, 0.79] : [0.72, 0.01, 0.69]} /><meshBasicMaterial color="#d0ad78" /></mesh>
  </group>;
}

function StationMarker({ station, active, onSelect }: { station: Station; active: boolean; onSelect: () => void }) {
  const color = station.kind === 'pickup' ? '#e7ae58' : '#4b9bc5';
  return <group position={[station.x, 0, -station.y]} onClick={event => { event.stopPropagation(); onSelect(); }}>
    <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.012, 0]}>
      <ringGeometry args={[active ? 0.31 : 0.26, active ? 0.42 : 0.33, 32]} />
      <meshBasicMaterial color={color} transparent opacity={active ? 0.95 : 0.65} side={2} />
    </mesh>
    <mesh position={[0, 0.19, 0]}><cylinderGeometry args={[0.035, 0.055, 0.38, 8]} /><meshStandardMaterial color="#657982" metalness={0.7} /></mesh>
    <mesh position={[0, 0.41, 0]}><sphereGeometry args={[active ? 0.09 : 0.07, 10, 8]} /><meshStandardMaterial color={color} emissive={color} emissiveIntensity={active ? 1.1 : 0.55} /></mesh>
  </group>;
}

function RobotModel({ robot, online, quality }: { robot: Robot; online: boolean; quality: Quality }) {
  const logo = useMemo(() => {
    const canvas = document.createElement('canvas');
    canvas.width = 256; canvas.height = 96;
    const context = canvas.getContext('2d');
    if (context) {
      context.fillStyle = '#1b2931'; context.fillRect(0, 0, canvas.width, canvas.height);
      context.fillStyle = '#53dbc6'; context.font = 'bold 29px Arial'; context.textAlign = 'center';
      context.fillText('SMARTDRIVE', 128, 57);
    }
    const texture = new CanvasTexture(canvas);
    texture.colorSpace = 'srgb';
    return texture;
  }, []);
  useEffect(() => () => logo.dispose(), [logo]);
  if (robot.x === null || robot.y === null || robot.yaw === null) return null;
  return <group position={[robot.x, 0, -robot.y]} rotation={[0, robot.yaw, 0]}>
    <mesh position={[0, 0.25, 0]} castShadow={quality === 'high'}>
      <boxGeometry args={[0.652, 0.24, 0.555]} />
      <meshStandardMaterial color={online ? '#283841' : '#59636a'} metalness={0.42} roughness={0.48} />
    </mesh>
    <mesh position={[0, 0.38, 0]} castShadow={quality === 'high'}>
      <boxGeometry args={[0.57, 0.025, 0.49]} />
      <meshStandardMaterial color="#192832" metalness={0.65} roughness={0.37} />
    </mesh>
    <mesh position={[-0.04, 0.394, 0]} rotation={[-Math.PI / 2, 0, 0]}>
      <planeGeometry args={[0.31, 0.115]} />
      <meshBasicMaterial map={logo} />
    </mesh>
    {[-0.26, 0.26].map(z => <group key={z} position={[0.01, 0.08, z]}>
      <mesh rotation={[Math.PI / 2, 0, 0]} castShadow={quality === 'high'}>
        <cylinderGeometry args={[0.08, 0.08, 0.035, 18]} />
        <meshStandardMaterial color="#161d21" roughness={0.92} />
      </mesh>
      <mesh position={[0, 0, z > 0 ? 0.02 : -0.02]} rotation={[Math.PI / 2, 0, 0]}>
        <cylinderGeometry args={[0.039, 0.039, 0.006, 16]} />
        <meshStandardMaterial color="#758a92" metalness={0.8} roughness={0.25} />
      </mesh>
    </group>)}
    {[-0.257, 0.233].map(x => <mesh key={x} position={[x, 0.025, 0]} rotation={[Math.PI / 2, 0, 0]}>
      <cylinderGeometry args={[0.025, 0.025, 0.03, 12]} />
      <meshStandardMaterial color="#1d272b" roughness={0.85} />
    </mesh>)}
    {[-0.2, 0.2].map(z => <mesh key={z} position={[0.24, 0.33, z]}>
      <boxGeometry args={[0.038, 0.022, 0.075]} />
      <meshStandardMaterial color="#5cdbc9" emissive="#26a997" emissiveIntensity={online ? 0.8 : 0.05} />
    </mesh>)}
    <mesh position={[0.14, 0.455, 0]}><cylinderGeometry args={[0.058, 0.058, 0.11, 12]} /><meshStandardMaterial color="#253b43" metalness={0.5} /></mesh>
    <mesh position={[0.14, 0.515, 0]}><cylinderGeometry args={[0.06, 0.06, 0.02, 12]} /><meshStandardMaterial color="#4bbcb8" emissive="#126e70" emissiveIntensity={0.3} /></mesh>
    <mesh position={[0.326, 0.25, 0]}><boxGeometry args={[0.012, 0.09, 0.2]} /><meshStandardMaterial color="#52d6c3" metalness={0.45} /></mesh>
  </group>;
}

function Route({ robot }: { robot: Robot }) {
  const route = useMemo(() => {
    try {
      const data = JSON.parse(robot.routeJson || '[]') as unknown;
      if (!Array.isArray(data)) return [];
      return data.filter((point): point is number[] => Array.isArray(point) && point.length >= 2 &&
        Number.isFinite(point[0]) && Number.isFinite(point[1])).slice(0, 300)
        .map(point => new Vector3(point[0], 0.09, -point[1]));
    } catch { return []; }
  }, [robot.routeJson]);
  if (route.length < 2) return null;
  const stride = Math.max(1, Math.floor(route.length / 14));
  return <group>
    <mesh>
      <tubeGeometry args={[new CatmullRomCurve3(route), Math.min(180, route.length * 2), 0.04, 6, false]} />
      <meshBasicMaterial color="#69ffe0" />
    </mesh>
    {route.filter((_, index) => index % stride === 0).map((point, index) => <mesh key={index} position={point}>
      <sphereGeometry args={[0.055, 8, 6]} /><meshBasicMaterial color="#b4fff0" />
    </mesh>)}
  </group>;
}

export function Factory3D({ grid, robot, stations, active, online, quality, cameraMode, focus, zoomStep, resetToken,
  onSelectStation, onContextLost }: {
  grid: Grid | null; robot: Robot; stations: Station[]; active: Mission | undefined; online: boolean;
  quality: Quality; cameraMode: CameraMode; focus: Station | null; zoomStep: number; resetToken: number;
  onSelectStation: (id: string) => void; onContextLost: () => void;
}) {
  const targetId = active?.state === 'NAVIGATING_TO_DROPOFF' || active?.state === 'WAITING_FOR_UNLOAD'
    ? active.dropoffStationId : active?.pickupStationId;
  const routeCount = useMemo(() => {
    if (!active || !['NAVIGATING_TO_PICKUP', 'NAVIGATING_TO_DROPOFF'].includes(active.state) || !robot.routeJson) return 0;
    try { const route = JSON.parse(robot.routeJson) as unknown; return Array.isArray(route) ? route.length : 0; }
    catch { return 0; }
  }, [active, robot.routeJson]);
  return <div className="factory-3d" data-testid="factory-3d" data-robot-x={robot.x ?? ''} data-robot-y={robot.y ?? ''}
    data-robot-yaw={robot.yaw ?? ''} data-target-id={targetId ?? ''} data-route-count={routeCount}
    data-station-count={stations.length} data-map-available={Boolean(grid)}>
    <Canvas dpr={quality === 'low' ? 1 : [1, 1.5]} frameloop="demand" shadows={quality === 'high'}
      gl={{ antialias: quality === 'high', powerPreference: 'low-power' }}
      camera={{ fov: 47, position: [6.8, 7.8, 8.6], near: 0.1, far: 80 }}
      onCreated={({ gl }) => {
        const canvas = gl.domElement;
        canvas.addEventListener('webglcontextlost', () => {
          // R3F also releases the context during an intentional 3D→2D switch.
          // Only fall back when the canvas is still mounted after that event.
          window.setTimeout(() => { if (canvas.isConnected) onContextLost(); }, 0);
        }, { once: true });
      }}>
      <color attach="background" args={[new Color('#111d25')]} />
      <ambientLight intensity={1.35} />
      <directionalLight position={[3, 9, 4]} intensity={2.1} castShadow={quality === 'high'} shadow-mapSize={[512, 512]} />
      <CameraRig mode={cameraMode} focus={focus} robot={robot} zoomStep={zoomStep} resetToken={resetToken} />
      <Floor quality={quality} />
      {walls.map((wall, index) => <Wall key={index} {...wall} />)}
      {rackCenters.map(x => <Rack key={x} x={x} quality={quality} />)}
      <Storage x={-2.45} y={0.85} />
      <Storage x={-3.6} y={2.05} pallet />
      {stations.map(station => <StationMarker key={station.id} station={station}
        active={station.id === targetId} onSelect={() => onSelectStation(station.id)} />)}
      {(active?.state === 'NAVIGATING_TO_PICKUP' || active?.state === 'NAVIGATING_TO_DROPOFF') && <Route robot={robot} />}
      <RobotModel robot={robot} online={online} quality={quality} />
    </Canvas>
    <div className="scene-hud"><span><i className="hud-led" />{online ? 'CANLI POZ' : 'SON BİLİNEN POZ'}</span>
      {routeCount > 1 && <span>NAV2 ROTA · {routeCount} NOKTA</span>}
      <span>SDF GEOMETRİ REFERANSI · GÖRSEL KATMAN</span></div>
  </div>;
}
