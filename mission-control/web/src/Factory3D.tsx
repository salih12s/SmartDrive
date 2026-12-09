import { Component, Suspense, useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react';
import type { ReactNode, RefObject } from 'react';
import { Canvas, useFrame, useLoader, useThree } from '@react-three/fiber';
import {
  BufferGeometry, CanvasTexture, Float32BufferAttribute, InstancedMesh, Object3D,
  RepeatWrapping, SRGBColorSpace, Vector3
} from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import layouts from './factory-layout.json';
import type { Grid, Mission, Robot, RoutePoint, Station } from './types';

export type CameraMode = 'iso' | 'top' | 'follow' | 'free';
export type Quality = 'high' | 'low';
type Box = { name: string; center: number[]; size: number[] };
type BatchItem = { center: number[]; size: number[] };
type Label = { id: string; position: [number, number, number] };

function CameraRig({ mode, focus, robot, zoomStep, resetToken }: {
  mode: CameraMode; focus: Station | null; robot: Robot; zoomStep: number; resetToken: number;
}) {
  const { camera, gl, invalidate, size } = useThree();
  const controls = useRef<OrbitControls | null>(null);
  const lastZoom = useRef(zoomStep);
  const initialMode = useRef<CameraMode | null>(null);
  const targetX = mode === 'follow' ? robot.x ?? 0 : focus?.x ?? 0;
  const targetZ = mode === 'follow' ? -(robot.y ?? 0) : -(focus?.y ?? 0);
  const aspect = size.width / Math.max(1, size.height);
  useEffect(() => {
    const orbit = new OrbitControls(camera, gl.domElement);
    orbit.minDistance = 0.95;
    orbit.maxDistance = 45;
    orbit.maxPolarAngle = Math.PI * 0.48;
    orbit.addEventListener('change', invalidateFrame);
    controls.current = orbit;
    function invalidateFrame() { invalidate(); }
    return () => { orbit.dispose(); controls.current = null; };
  }, [camera, gl, invalidate]);

  useEffect(() => {
    const orbit = controls.current;
    if (!orbit || mode === 'free') { initialMode.current = mode; return; }
    const target = new Vector3(targetX, mode === 'follow' ? 0.2 : 0, targetZ);
    if (mode === 'follow' && initialMode.current === 'follow') {
      camera.position.add(target.clone().sub(orbit.target));
    } else {
      const offset = mode === 'top' ? new Vector3(0, 11.9, 0.01)
        : mode === 'follow' ? new Vector3(1.3, 1.05, 1.4)
          : focus ? new Vector3(2.5, 2.7, 3.3) : new Vector3(3.2, 9.25, 8.1);
      if (!focus && mode !== 'follow') offset.multiplyScalar(Math.max(1.015, 1.22 / Math.max(0.55, aspect)));
      camera.position.copy(target).add(offset);
    }
    initialMode.current = mode;
    orbit.target.copy(target);
    orbit.update();
    invalidate();
  }, [mode, targetX, targetZ, focus, resetToken, camera, invalidate, aspect]);

  useEffect(() => {
    const orbit = controls.current;
    const delta = zoomStep - lastZoom.current;
    lastZoom.current = zoomStep;
    if (!orbit || !delta) return;
    camera.position.sub(orbit.target).multiplyScalar(0.8 ** delta).add(orbit.target);
    orbit.update();
    invalidate();
  }, [zoomStep, camera, invalidate]);
  return null;
}

function Instances({ items, color, metal = 0, shadow = false }: {
  items: BatchItem[]; color: string; metal?: number; shadow?: boolean;
}) {
  const ref = useRef<InstancedMesh>(null!);
  useLayoutEffect(() => {
    if (!ref.current) return;
    const transform = new Object3D();
    items.forEach(({ center, size }, index) => {
      transform.position.set(center[0], center[2], -center[1]);
      transform.scale.set(size[0], size[2], size[1]);
      transform.updateMatrix();
      ref.current.setMatrixAt(index, transform.matrix);
    });
    ref.current.instanceMatrix.needsUpdate = true;
    ref.current.computeBoundingSphere();
  }, [items]);
  if (!items.length) return null;
  return <instancedMesh key={items.length} ref={ref} args={[undefined, undefined, items.length]} castShadow={shadow}>
    <boxGeometry /><meshStandardMaterial color={color} metalness={metal} roughness={0.68} />
  </instancedMesh>;
}

function Factory({ boxes, quality }: { boxes: Box[]; quality: Quality }) {
  const floor = boxes.find(box => box.name === 'Floor');
  const floorSize = floor?.size ?? [9.2, 7.17, 0.15];
  const batch = useMemo(() => {
    const paint: BatchItem[] = [], concrete: BatchItem[] = [], rails: BatchItem[] = [];
    const steel: BatchItem[] = [], beams: BatchItem[] = [], cartons: BatchItem[] = [];
    const timber: BatchItem[] = [], labels: BatchItem[] = [], crossings: BatchItem[] = [];
    const add = (list: BatchItem[], x: number, y: number, z: number, w: number, d: number, h: number) =>
      list.push({ center: [x, y, z], size: [w, d, h] });
    for (const box of boxes) {
      const name = box.name.toLowerCase();
      const [x, y, z] = box.center;
      const [w, d, h] = box.size;
      if (name.includes('wall')) {
        // Short presentation cutaway on the camera-facing walls.
        const height = name.includes('south') || name.includes('east') ? 0.31 : h;
        add(concrete, x, y, height / 2, w, d, height);
        add(rails, x, y, height, w + 0.035, d + 0.035, 0.075);
        for (const along of [-0.4, -0.2, 0, 0.2, 0.4]) {
          add(steel, x + (w > d ? w * along : 0), y + (d > w ? d * along : 0), height / 2,
            w > d ? 0.075 : w + 0.035, d > w ? 0.075 : d + 0.035, height);
        }
      } else if (name.includes('rack')) {
        for (const side of [-1, 1]) for (const end of [-1, 0, 1])
          add(steel, x + side * (w / 2 - 0.025), y + end * (d / 2 - 0.035), h / 2, 0.049, 0.06, h);
        for (const shelf of [0.12, 0.54, 0.97, 1.32]) {
          add(steel, x, y, shelf, w, d, 0.042);
          for (const side of [-1, 1]) add(beams, x + side * (w / 2 - 0.012), y, shelf, 0.024, d, 0.055);
          if (shelf > 1) continue;
          for (let slot = 0; slot < 6; slot++) {
            if ((slot + Math.round(shelf * 10)) % 6 === 4) continue;
            const height = 0.14 + (slot % 3) * 0.05;
            const slotY = y + (slot - 2.5) * (d / 6);
            add(cartons, x, slotY, shelf + height / 2 + 0.022, w * 0.81, d / 7.3, height);
            add(labels, x - w * 0.411, slotY, shelf + 0.10, 0.008, d / 23, 0.039);
          }
        }
      } else if (name === 'crate' || name === 'pallet') {
        for (const side of [-1, 0, 1]) add(timber, x + side * w * 0.28, y, 0.055, w * 0.24, d, 0.11);
        add(timber, x, y, 0.124, w, d, 0.035);
        add(cartons, x, y, (h + 0.14) / 2, w * 0.95, d * 0.94, h - 0.14);
        for (const strap of [-0.25, 0.25]) add(steel, x + strap * w, y, h + 0.005, 0.035, d * 0.93, 0.01);
      } else if (name !== 'floor') {
        (name.includes('dock') || name.includes('obstacle') ? beams : concrete).push({ center: [x, y, z], size: box.size });
      }
    }
    for (const y of [-2.28, -0.91]) add(paint, 0, y, 0.007, 8.59, 0.028, 0.008);
    for (let i = 0; i < 14; i++) add(paint, -3.93 + i * 0.603, -1.59, 0.009, 0.29, 0.026, 0.008);
    for (let i = 0; i < 7; i++) add(crossings, -0.98, -2.18 + i * 0.193, 0.016, 0.67, 0.102, 0.006);
    for (const x of [-3.95, 3.95]) {
      add(paint, x, -2.84, 0.009, 0.74, 0.028, 0.01);
      add(paint, x, -2.59, 0.009, 0.74, 0.028, 0.01);
      for (const end of [-0.37, 0.37]) add(paint, x + end, -2.715, 0.009, 0.025, 0.25, 0.01);
    }
    return { paint, concrete, rails, steel, beams, cartons, timber, labels, crossings };
  }, [boxes]);
  const texture = useMemo(() => {
    const canvas = document.createElement('canvas');
    canvas.width = canvas.height = 128;
    const context = canvas.getContext('2d')!;
    const pixels = context.createImageData(128, 128);
    let seed = 42;
    for (let i = 0; i < pixels.data.length; i += 4) {
      seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
      const value = 139 + (seed >>> 27);
      pixels.data.set([value, value + 3, value + 6, 255], i);
    }
    context.putImageData(pixels, 0, 0);
    context.fillStyle = '#666b71';
    context.fillRect(0, 0, 1, 128);
    context.fillRect(0, 0, 128, 1);
    const map = new CanvasTexture(canvas);
    map.colorSpace = SRGBColorSpace;
    map.wrapS = map.wrapT = RepeatWrapping;
    map.repeat.set(8, 6);
    map.anisotropy = 4;
    return map;
  }, []);
  useEffect(() => () => texture.dispose(), [texture]);
  const shadow = quality === 'high';
  return <>
    <mesh position={[0, -floorSize[2] / 2, 0]} receiveShadow={shadow}>
      <boxGeometry args={[floorSize[0], floorSize[2], floorSize[1]]} />
      <meshStandardMaterial map={texture} color="#dce2eb" roughness={0.89} />
    </mesh>
    <Instances items={batch.concrete} color="#6f7b88" shadow={shadow} />
    <Instances items={batch.rails} color="#a3aebc" metal={0.4} />
    <Instances items={batch.steel} color="#314459" metal={0.42} shadow={shadow} />
    <Instances items={batch.beams} color="#b27736" metal={0.26} shadow={shadow} />
    <Instances items={batch.cartons} color="#ad855c" shadow={shadow} />
    <Instances items={batch.timber} color="#826249" shadow={shadow} />
    <Instances items={batch.labels} color="#e2d9c7" />
    <Instances items={batch.paint} color="#f5c354" />
    <Instances items={batch.crossings} color="#ddd9c7" />
  </>;
}

function CADModel({ onReady }: { onReady: () => void }) {
  const gltf = useLoader(GLTFLoader, `${import.meta.env.BASE_URL}models/revf1.glb`);
  const instance = useMemo(() => {
    const model = gltf.scene.clone(true);
    model.traverse(object => { if ('isMesh' in object) object.castShadow = true; });
    return model;
  }, [gltf]);
  useEffect(onReady, [onReady]);
  return <primitive object={instance} />;
}

class ModelBoundary extends Component<{ children: ReactNode; fallback: ReactNode; onFailure: () => void }, { failed: boolean }> {
  state = { failed: false };
  static getDerivedStateFromError() { return { failed: true }; }
  componentDidCatch() { this.props.onFailure(); }
  render() { return this.state.failed ? this.props.fallback : this.props.children; }
}

function RobotModel({ robot, online, onSelect, onReady, onFailure }: {
  robot: Robot; online: boolean; onSelect: () => void; onReady: () => void; onFailure: () => void;
}) {
  const logo = useMemo(() => {
    const canvas = document.createElement('canvas');
    canvas.width = 256;
    canvas.height = 64;
    const context = canvas.getContext('2d')!;
    context.fillStyle = '#f1f5f9';
    context.font = 'bold 31px Arial';
    context.textAlign = 'center';
    context.fillText('SMARTDRIVE', 128, 43);
    const map = new CanvasTexture(canvas);
    map.colorSpace = SRGBColorSpace;
    return map;
  }, []);
  useEffect(() => () => logo.dispose(), [logo]);
  if (robot.x === null || robot.y === null || robot.yaw === null) return null;
  const color = robot.status === 'FAULT' ? '#e35a52' : !online ? '#8d99aa' : robot.armed ? '#5395ff' : '#f5ae40';
  const fallback = <mesh position={[0, 0.16, 0]}><boxGeometry args={[0.652, 0.32, 0.555]} />
    <meshStandardMaterial color="#45536b" /></mesh>;
  return <group position={[robot.x, 0, -robot.y]} rotation={[0, robot.yaw, 0]} onClick={event => { event.stopPropagation(); onSelect(); }}>
    <ModelBoundary onFailure={onFailure} fallback={fallback}>
      <Suspense fallback={null}><CADModel onReady={onReady} /></Suspense>
    </ModelBoundary>
    <mesh position={[-0.095, 0.354, 0]} rotation={[-Math.PI / 2, 0, Math.PI / 2]}>
      <planeGeometry args={[0.23, 0.058]} /><meshBasicMaterial map={logo} transparent depthWrite={false} />
    </mesh>
    <mesh position={[0, 0.013, 0]} rotation={[-Math.PI / 2, 0, 0]}>
      <ringGeometry args={[0.35, 0.372, 32]} /><meshBasicMaterial color={color} />
    </mesh>
  </group>;
}

function Route({ points }: { points: RoutePoint[] }) {
  const geometry = useMemo(() => {
    const vertices: number[] = [];
    for (let i = 1; i < points.length; i++) {
      const [ax, ay] = points[i - 1];
      const [bx, by] = points[i];
      const length = Math.hypot(bx - ax, by - ay);
      if (!length) continue;
      const dx = (by - ay) * 0.024 / length, dz = (bx - ax) * 0.024 / length;
      const a = [ax + dx, 0.027, -ay + dz], b = [ax - dx, 0.027, -ay - dz];
      const c = [bx + dx, 0.027, -by + dz], d = [bx - dx, 0.027, -by - dz];
      vertices.push(...a, ...b, ...c, ...c, ...b, ...d);
    }
    return new BufferGeometry().setAttribute('position', new Float32BufferAttribute(vertices, 3));
  }, [points]);
  useEffect(() => () => geometry.dispose(), [geometry]);
  return <mesh geometry={geometry}><meshBasicMaterial color="#2563eb" side={2} /></mesh>;
}

function LabelProjector({ labels, elements }: {
  labels: Label[]; elements: RefObject<Map<string, HTMLButtonElement>>;
}) {
  const vector = useMemo(() => new Vector3(), []);
  useFrame(({ camera, size }) => {
    camera.updateMatrixWorld();
    for (const label of labels) {
      const element = elements.current.get(label.id);
      if (!element) continue;
      vector.set(...label.position).project(camera);
      const visible = vector.z > -1 && vector.z < 1 && Math.abs(vector.x) < 0.95 && Math.abs(vector.y) < 0.91;
      element.style.visibility = visible ? 'visible' : 'hidden';
      element.style.transform = `translate(${(vector.x + 1) * size.width / 2}px, ${(1 - vector.y) * size.height / 2}px) translate(-50%, -100%)`;
    }
  });
  return null;
}

export function Factory3D({ grid, robot, stations, active, online, points, quality, cameraMode, focus, zoomStep, resetToken,
  backend, onSelectStation, onSelectRobot, onContextLost }: {
  grid: Grid | null; robot: Robot; stations: Station[]; active: Mission | undefined; online: boolean;
  points: RoutePoint[];
  quality: Quality; cameraMode: CameraMode; focus: Station | null; zoomStep: number; resetToken: number;
  backend: 'gazebo' | 'isaac'; onSelectStation: (id: string) => void; onSelectRobot: () => void; onContextLost: () => void;
}) {
  const [modelState, setModelState] = useState('loading');
  const modelCallbacks = useMemo(() => ({ ready: () => setModelState('cad'), fail: () => setModelState('fallback') }), []);
  const elements = useRef(new Map<string, HTMLButtonElement>());
  const targetId = active?.state === 'NAVIGATING_TO_DROPOFF' || active?.state === 'WAITING_FOR_UNLOAD'
    ? active.dropoffStationId : active?.pickupStationId;
  const labeledStations = stations.map((station, index) => ({
    ...station, number: String(index + 1).padStart(2, '0'),
  }));
  const markers: Label[] = labeledStations.map(station => ({
    id: station.id, position: [station.x, 0.055, -station.y + (station.kind === 'pickup' ? 0.5 : -0.42)]
  }));
  if (robot.x !== null && robot.y !== null) markers.push({ id: 'robot', position: [robot.x, 0.63, -robot.y] });

  function labelRef(id: string) {
    return (element: HTMLButtonElement | null) => {
      if (element) elements.current.set(id, element);
      else elements.current.delete(id);
    };
  }

  return <div className="factory-3d" data-testid="factory-3d" data-robot-x={robot.x ?? ''}
    data-robot-y={robot.y ?? ''} data-robot-yaw={robot.yaw ?? ''} data-target-id={targetId ?? ''}
    data-route-count={points.length} data-station-count={stations.length} data-map-available={Boolean(grid)}
    data-robot-model={robot.x === null ? 'awaiting-pose' : modelState} data-factory-backend={backend}>
    <Canvas dpr={quality === 'low' ? 1 : [1, 1.5]} frameloop="demand" shadows={quality === 'high'}
      gl={{ antialias: true, powerPreference: 'low-power' }}
      camera={{ fov: 44, position: [3.2, 9.25, 8.1], near: 0.05, far: 70 }}
      onCreated={({ gl }) => {
        const canvas = gl.domElement;
        canvas.addEventListener('webglcontextlost', () => {
          window.setTimeout(() => { if (canvas.isConnected) onContextLost(); }, 0);
        }, { once: true });
      }}>
      <color attach="background" args={['#263140']} />
      <hemisphereLight args={['#f1f5ff', '#647180', 1.45]} />
      <directionalLight position={[-3, 8, 5]} intensity={2.25} castShadow={quality === 'high'}
        shadow-mapSize={[1024, 1024]} shadow-camera-left={-7} shadow-camera-right={7}
        shadow-camera-top={6} shadow-camera-bottom={-6} shadow-normalBias={0.018} />
      <directionalLight position={[3, 4, -5]} intensity={0.8} color="#dae7ff" />
      <CameraRig mode={cameraMode} focus={focus} robot={robot} zoomStep={zoomStep} resetToken={resetToken} />
      <Factory boxes={layouts[backend]} quality={quality} />
      {points.length > 1 && <Route points={points} />}
      {stations.map(station => {
        const target = station.id === targetId;
        const color = station.kind === 'pickup' ? '#e9a423' : '#5c8eff';
        const radius = target ? 0.36 : station.kind === 'pickup' ? 0.27 : 0.20;
        return <group key={station.id} position={[station.x, 0.02, -station.y]}
          onClick={event => { event.stopPropagation(); onSelectStation(station.id); }}>
          <mesh position={[0, 0.008, 0]} rotation={[-Math.PI / 2, 0, 0]}>
            <circleGeometry args={[radius, 28]} /><meshBasicMaterial color={color} transparent opacity={0.14} depthWrite={false} />
          </mesh>
          <mesh position={[0, 0.015, 0]} rotation={[-Math.PI / 2, 0, 0]}>
            <ringGeometry args={[radius - (target ? 0.065 : 0.029), radius, 28]} /><meshBasicMaterial color={color} />
          </mesh>
        </group>;
      })}
      <RobotModel robot={robot} online={online} onSelect={onSelectRobot}
        onReady={modelCallbacks.ready} onFailure={modelCallbacks.fail} />
      <LabelProjector labels={markers} elements={elements} />
    </Canvas>
    <div className="scene-labels">
      {labeledStations.map(station => <button key={station.id} ref={labelRef(station.id)}
        className={`station-label ${station.kind} ${station.id === targetId ? 'target' : ''}`}
        onClick={() => onSelectStation(station.id)}><b>{station.number}</b>{station.name}</button>)}
      {robot.x !== null && <button ref={labelRef('robot')} className="robot-label" onClick={onSelectRobot}>
        <i className={online ? 'online' : 'offline'} />RevF1 · {online ? 'Canlı' : 'Son poz'}
      </button>}
    </div>
    <div className="scene-hud">
      <span>{modelState === 'fallback' ? 'CAD yüklenemedi · Yedek model' : modelState === 'cad' ? 'RevF1 / CAD' : 'RevF1 / Poz bekleniyor'}</span>
      {points.length > 1 && <span><i />Nav2 · {points.length} nokta</span>}
    </div>
  </div>;
}
