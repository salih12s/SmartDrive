import * as T from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';

const V = T.Vector3;
const cylinder = new T.CylinderGeometry(0.5, 0.5, 1, 18);
const geometry = {
  box: new T.BoxGeometry(),
  Y: cylinder,
  X: cylinder.clone().rotateZ(Math.PI / 2),
  Z: cylinder.clone().rotateX(Math.PI / 2),
};
const material = new T.MeshStandardMaterial({ roughness: 0.64, metalness: 0.18 });
const lamp = new T.MeshBasicMaterial();

// Instance the repeating structure by shape, keeping each moving assembly independent.
function assembly(parts) {
  const group = new T.Group();
  const batches = new Map();
  for (const [color, x, y, z, w, h, d, type] of parts) {
    const glow = ['21eab5', 'ff4144', 'a3dbeb', '42c9ec'].includes(color);
    const key = type + glow;
    if (!batches.has(key)) batches.set(key, { type, glow, parts: [] });
    batches
      .get(key)
      .parts.push([new T.Matrix4().makeScale(w, h, d).setPosition(x, y, z), new T.Color('#' + color)]);
  }
  for (const { type, glow, parts } of batches.values()) {
    const mesh = new T.InstancedMesh(geometry[type], glow ? lamp : material, parts.length);
    parts.forEach(([matrix, color], i) => {
      mesh.setMatrixAt(i, matrix);
      mesh.setColorAt(i, color);
    });
    mesh.receiveShadow = !glow;
    mesh.castShadow = !glow;
    group.add(mesh);
  }
  return group;
}

function sign(text, w, h, x, y, z) {
  const canvas = document.createElement('canvas');
  canvas.width = 1024;
  canvas.height = Math.ceil((1024 * h) / w);
  const c = canvas.getContext('2d');
  c.fillStyle = '#142c3e';
  c.fillRect(0, 0, canvas.width, canvas.height);
  c.fillStyle = '#61f4cf';
  c.fillRect(0, 0, 26, canvas.height);
  c.font = 'bold ' + Math.floor(canvas.height * 0.57) + 'px Arial';
  c.textAlign = 'center';
  c.textBaseline = 'middle';
  c.fillStyle = '#fff';
  c.fillText(text, 519, canvas.height * 0.53, 928);
  const texture = new T.CanvasTexture(canvas);
  texture.colorSpace = T.SRGBColorSpace;
  const plate = new T.Mesh(new T.PlaneGeometry(w, h), new T.MeshBasicMaterial({ map: texture }));
  plate.position.set(x, y, z);
  return plate;
}

export async function viewer(layout, select) {
  const viewport = document.querySelector('#viewport');
  const renderer = new T.WebGLRenderer({ antialias: true, alpha: true });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 1.6));
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = T.PCFShadowMap;
  viewport.append(renderer.domElement);
  const scene = new T.Scene();
  const pmrem = new T.PMREMGenerator(renderer);
  const room = new RoomEnvironment();
  scene.environment = pmrem.fromScene(room).texture;
  scene.environmentIntensity = 0.43;
  pmrem.dispose();
  room.dispose();
  const sun = new T.DirectionalLight(0xfff2dc, 2.35);
  sun.position.set(-7, 15, 8);
  sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048);
  Object.assign(sun.shadow.camera, { left: -15, right: 15, top: 15, bottom: -15, near: 0.2, far: 42 });
  sun.shadow.normalBias = 0.015;
  sun.shadow.bias = -0.00015;
  sun.shadow.radius = 3;
  scene.add(sun, new T.HemisphereLight(0xcdeaff, 0x7794a8, 1.05), assembly(layout.parts.floor));
  const camera = new T.PerspectiveCamera(40, 1, 0.035, 160);
  const controls = new OrbitControls(camera, renderer.domElement);
  controls.maxPolarAngle = Math.PI * 0.487;
  controls.minDistance = 2;
  controls.maxDistance = 54;
  controls.enableDamping = true;
  const templates = {};
  for (const [key, parts] of Object.entries(layout.parts))
    if (key !== 'floor') templates[key] = assembly(parts);
  const cad = (await new GLTFLoader().loadAsync('/revf2.glb')).scene;
  cad.traverse((m) => {
    if (m.isMesh) m.castShadow = m.receiveShadow = true;
  });
  templates.revf2 = cad;
  const objects = new Map(),
    tags = new Map(),
    pickables = [];
  let state,
    mode = 'view',
    robot = 'AMR-01',
    line = 'X',
    showLabels = true,
    dirty = true,
    started = 0,
    animating = false;
  const ring = new T.Mesh(new T.RingGeometry(0.583, 0.613, 56), new T.MeshBasicMaterial({ color: 0x46ffe4 }));
  ring.rotation.x = -Math.PI / 2;
  scene.add(ring);
  const route = new T.Line(
    new T.BufferGeometry(),
    new T.LineDashedMaterial({ color: 0x3effe8, dashSize: 0.15, gapSize: 0.055 }),
  );
  scene.add(route);
  function tag(key, text, pos, action) {
    const el = document.createElement('button');
    el.className = 'tag' + (pos ? '' : ' amr');
    el.dataset.key = key;
    el.textContent = text;
    el.onclick = () => select(action);
    document.querySelector('#tags').append(el);
    tags.set(key, { el, pos, action });
  }
  for (const [i, key] of [...'XYZ'].entries()) {
    const src = 'ABC'[i],
      x = layout.docks[key][0];
    scene.add(
      sign('DEPO   /   ' + src, 2.45, 0.46, x, 2.83, -5.34),
      sign('HAT   ' + key, 0.78, 0.18, x, 1.65, 6.45),
    );
    tag(src, src + '  ·  Depo', new V(x, 3.45, -5.35), key);
    tag(key, 'Hat ' + key, new V(x, 2.38, 5.98), key);
    for (const z of [-5.85, 5.95]) {
      const mesh = new T.Mesh(
        new T.BoxGeometry(3.75, 2.48, 3.15),
        new T.MeshBasicMaterial({ visible: false }),
      );
      mesh.position.set(x, 1.24, z);
      mesh.userData.key = key;
      scene.add(mesh);
      pickables.push(mesh);
    }
  }
  let down;
  viewport.onpointerdown = (e) => {
    down = [e.clientX, e.clientY];
  };
  viewport.onpointerup = (e) => {
    if (!down || Math.hypot(e.clientX - down[0], e.clientY - down[1]) > 5) return;
    const rect = viewport.getBoundingClientRect();
    const ray = new T.Raycaster();
    ray.setFromCamera(
      { x: (2 * (e.clientX - rect.x)) / rect.width - 1, y: 1 - (2 * (e.clientY - rect.y)) / rect.height },
      camera,
    );
    const hit = ray.intersectObjects(pickables, false)[0];
    if (hit) select(hit.object.userData.key);
  };
  function setMode(value) {
    mode = value;
    controls.enabled = mode === 'view';
    camera.fov = mode === 'driver' ? 76 : 40;
    camera.updateProjectionMatrix();
    if (mode === 'view') {
      const d = Math.max(28.7, 38 / camera.aspect);
      controls.target.set(0, 0.55, 0);
      camera.position.set(0.19 * d, 0.73 * d, 0.66 * d);
      controls.maxDistance = Math.max(54, d + 2);
      controls.update();
    }
    if (mode === 'store' || mode === 'belt') {
      const x = layout.docks[line][0],
        belt = mode === 'belt';
      camera.position.set(x + (x > 0 ? -2.75 : 2.75), belt ? 4.5 : 3.3, belt ? 10.5 : 0.5);
      camera.lookAt(x, 1, belt ? 5.8 : -5.4);
    }
    dirty = true;
  }
  new ResizeObserver(() => {
    const { clientWidth: w, clientHeight: h } = viewport;
    camera.aspect = w / h;
    renderer.setSize(w, h);
    setMode(mode);
  }).observe(viewport);
  controls.addEventListener('change', () => {
    dirty = true;
  });
  function refresh() {
    const path = state.robots.find((r) => r.name === robot).route;
    route.visible = path.length > 1 && !['driver', 'detail'].includes(mode);
    route.geometry.dispose();
    route.geometry = new T.BufferGeometry().setFromPoints(path.map(([x, z]) => new V(x, 0.047, z)));
    route.computeLineDistances();
    for (const { el, action } of tags.values())
      el.setAttribute('aria-pressed', action === robot || action === line);
    dirty = true;
  }
  function update(next) {
    const moved = !state || state.tick !== next.tick;
    const consecutive = state && next.tick === state.tick + 1;
    // Never cut through a corner when the tab missed one or more reservations.
    state = next;
    for (const [id, actor] of objects)
      if (!(id in state.poses) || actor.type !== state.poses[id][0]) {
        scene.remove(actor.body);
        actor.body.traverse((o) => {
          if (o.isInstancedMesh) o.dispose();
        });
        objects.delete(id);
      }
    for (const [id, [type, x, y, z, yaw, pitch]] of Object.entries(state.poses)) {
      let actor = objects.get(id);
      if (!actor) {
        const body = templates[type].clone();
        body.position.set(x, y, z);
        body.rotation.set(pitch, yaw, 0, 'YXZ');
        scene.add(body);
        actor = { body, type };
        objects.set(id, actor);
        if (type === 'revf2') {
          const base = body.getObjectByName('base_link');
          actor.wheels = base.children.filter((part) => part.name.endsWith('_wheel_link'));
          actor.radius = base.position.y;
          tag(id, id.slice(-2), null, id);
          const box = new T.Mesh(
            new T.BoxGeometry(0.98, 0.54, 0.80),
            new T.MeshBasicMaterial({ visible: false }),
          );
          box.userData.key = id;
          box.position.y = 0.25;
          body.add(box);
          pickables.push(box);
        }
      }
      const to = new V(x, y, z);
      const target = new T.Quaternion().setFromEuler(new T.Euler(pitch, yaw, 0, 'YXZ'));
      if (consecutive) {
        Object.assign(actor, { from: actor.to || to, to, q: actor.target || target, target });
      } else if (moved || !actor.to?.equals(to) || !actor.target?.equals(target)) {
        actor.body.position.copy(to);
        actor.body.quaternion.copy(target);
        Object.assign(actor, { from: null, to, target });
      }
    }
    if (moved) {
      started = performance.now();
      animating = !!consecutive;
    }
    refresh();
  }
  function draw(now) {
    if (!state) return;
    if (controls.enabled) controls.update();
    if (!dirty && !animating) return;
    if (animating) {
      const alpha = Math.min(1, Math.max(0, (now - started) / (1000 * layout.interval)));
      for (const a of objects.values())
        if (a.from) {
          const { x, z } = a.body.position;
          const heading = a.body.rotation.y;
          a.body.position.lerpVectors(a.from, a.to, alpha);
          a.body.quaternion.slerpQuaternions(a.q, a.target, alpha);
          if (a.wheels) {
            // Y up, +X forward. The right CAD wheels face the opposite way.
            const yaw = a.body.rotation.y;
            const turn = Math.atan2(Math.sin(yaw - heading), Math.cos(yaw - heading));
            const travel = (a.body.position.x - x) * Math.cos(yaw)
              - (a.body.position.z - z) * Math.sin(yaw);
            for (const wheel of a.wheels) {
              const lateral = wheel.position.z;
              wheel.rotateZ(Math.sign(lateral) * (travel + lateral * turn) / a.radius);
            }
          }
        }
      animating = alpha < 1;
    }
    const body = objects.get(robot).body;
    const p = body.position;
    ring.position.set(p.x, 0.05, p.z);
    ring.visible = !['driver', 'detail'].includes(mode);
    if (mode === 'detail') {
      const offset = new V(1.14, 0.88, 1.55).multiplyScalar(Math.max(1, 1.22 / camera.aspect));
      camera.position.copy(p).add(offset.applyQuaternion(body.quaternion));
      camera.lookAt(p.x, p.y + 0.19, p.z);
    }
    if (mode === 'follow' || mode === 'driver') {
      const driver = mode === 'driver';
      const forward = new V(1, 0, 0).applyQuaternion(body.quaternion);
      camera.position.copy(p).addScaledVector(forward, driver ? 0.52 : -2.35);
      camera.position.y = driver ? 0.51 : 1.94;
      camera.lookAt(new V(p.x, driver ? 0.31 : 0.27, p.z).addScaledVector(forward, driver ? 3 : 0.69));
    }
    camera.updateMatrixWorld();
    const w = viewport.clientWidth,
      h = viewport.clientHeight;
    for (const [key, { el, pos }] of tags) {
      const v = (pos || objects.get(key).body.position).clone();
      if (!pos) v.y += 0.86;
      v.project(camera);
      el.hidden =
        !showLabels ||
        ['driver', 'detail'].includes(mode) ||
        (mode === 'follow' && key === robot) ||
        Math.abs(v.x) > 0.94 ||
        Math.abs(v.y) > 0.9 ||
        Math.abs(v.z) > 1;
      if (!el.hidden) {
        el.style.left = ((v.x + 1) * w) / 2 + 'px';
        el.style.top = ((1 - v.y) * h) / 2 + 'px';
      }
    }
    renderer.render(scene, camera);
    dirty = false;
  }
  renderer.setAnimationLoop(draw);
  return {
    update,
    focus(key, id, value, labels) {
      line = key;
      robot = id;
      showLabels = labels;
      if (mode !== value || mode !== 'view') setMode(value);
      refresh();
    },
    home() {
      setMode('view');
      refresh();
    },
  };
}
