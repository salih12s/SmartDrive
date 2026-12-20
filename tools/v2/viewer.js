/* global RUN */
import * as T from 'three'
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js'
import { OrbitControls } from 'three/addons/controls/OrbitControls.js'
import { Line2 } from 'three/addons/lines/Line2.js'
import { LineGeometry } from 'three/addons/lines/LineGeometry.js'
import { LineMaterial } from 'three/addons/lines/LineMaterial.js'

const ui = id => document.getElementById(id)
const factory = RUN.result.scenario === 'factory'
const delivery = factory || RUN.result.scenario === 'delivery'
const dock = delivery ? RUN.result.stations[0] : RUN.result.docking
const phases = {
  drive: 'Sürüş', dock: 'Yanaşma', brake: 'Duruş', scan: 'Tarama', unfold: 'Kol açılıyor',
  carry: 'Taşıma pozisyonu', loaded: 'Yük doğrulandı', extend: 'B istasyonu',
  fold: 'Toplanma', parked: 'Park',
  ready: 'Hazır', align: 'Hizalama', approach: 'Yaklaşma', grip: 'Kavrama', lift: 'Kaldırma',
  transfer: 'Taşıma', lower: 'İndirme', release: 'Bırakma', retract: 'Geri çekilme', settle: 'Kontrol',
}
const [header, ...samples] = RUN.trace.trim().split('\n')
const keys = header.split(',')
const rows = samples.map(line => Object.fromEntries(line.split(',').map((s, i) =>
  [keys[i], keys[i] === 'phase' ? s : Number(s)])))
const numbers = s => s.trim().split(/\s+/).map(Number)
const xml = s => new DOMParser().parseFromString(s, 'application/xml')
const robot = xml(RUN.urdf)
const bench = xml(RUN.table)
const scene = new T.Scene()
scene.background = new T.Color(0x101b28)
scene.fog = new T.FogExp2(0x101b28, factory ? .021 : .145)
const camera = new T.PerspectiveCamera(32, 1, .01, 28)
camera.up.set(0, 0, 1)
const renderer = new T.WebGLRenderer({antialias: true})
renderer.setPixelRatio(Math.min(2, devicePixelRatio))
renderer.shadowMap.enabled = true
renderer.shadowMap.type = T.PCFShadowMap
document.body.appendChild(renderer.domElement)
const controls = new OrbitControls(camera, renderer.domElement)
controls.minDistance = .25
controls.maxDistance = factory ? 23 : delivery ? 7 : 5
controls.maxPolarAngle = 1.55
const labels = new T.Group()
scene.add(labels)
const fixtures = []
const views = factory ? [
  ['Genel plan', [4.5, -10.8, 12.8], [0, 0, .3]],
  ['Yakın plan', [1.93, -.58, 1.63], [.04, .25, .52]],
  ['Üstten', [0, -.001, 15.9], [0, 0, .3]],
] : delivery ? [
  ['Genel plan', [3.65, -3.55, 2.87], [.26, .15, .52]],
  ['Yakın plan', [1.38, -.42, 1.56], [0, .27, .7]],
  ['Üstten', [.12, .149, 4.78], [.12, .15, .45]],
] : [
  ['Genel plan', [2.12, -2.66, 1.83], [.225, 0, .56]],
  ['Yakın plan', RUN.paths ? [1.06, -.48, 1.82] : [1.45, -.46, 1.26],
    RUN.paths ? [.48, -.04, .79] : [.51, 0, .79]],
  ['Üstten', [.53, -.001, 2.12], [.53, 0, .79]],
]
let view = 0, dirty = true, tracking = 0, trackingY = 0
controls.addEventListener('change', () => { dirty = true })
function resetView() {
  dirty = true
  camera.aspect = innerWidth / innerHeight
  camera.fov = Math.max(32, 2 * Math.atan((delivery && view !== 1 ? .49 : dock && !view ? .34 : .26) / camera.aspect) * 180 / Math.PI)
  tracking = trackingY = 0
  labels.visible = view !== 1
  for (const obj of fixtures) {
    obj.material.transparent = view === 1
    obj.material.depthWrite = view !== 1
    obj.material.opacity = view === 1 ? .08 : 1
    obj.children[0].visible = view !== 1
  }
  camera.updateProjectionMatrix()
  renderer.setSize(innerWidth, innerHeight)
  camera.position.set(...views[view][1])
  controls.target.set(...views[view][2])
  ui('view').textContent = views[(view + 1) % views.length][0]
  controls.update()
}
resetView()
window.addEventListener('resize', resetView)
ui('view').onclick = () => {
  view = (view + 1) % views.length
  resetView()
}
function mesh(parent, geometry, color, metalness=.18) {
  const obj = new T.Mesh(geometry, new T.MeshStandardMaterial({color, metalness, roughness:.5}))
  obj.castShadow = obj.receiveShadow = true
  parent.add(obj)
  return obj
}
scene.add(new T.HemisphereLight(0xe1f1ff, 0x738396, 1.5))
const sun = new T.DirectionalLight(0xfff6e5, 2.25)
sun.position.set(2, -2, 4)
sun.castShadow = true
sun.shadow.mapSize.set(1536, 1536)
Object.assign(sun.shadow.camera, {left:-2.4, right:2.4, top:2.4, bottom:-2.4, near:.1, far:10})
sun.shadow.normalBias = .0015
scene.add(sun)
const rim = new T.DirectionalLight(0x9bdfff, 2.1)
rim.position.set(-2, 2, 2)
scene.add(rim)
const floor = mesh(scene, new T.PlaneGeometry(40, 40), 0x233140, 0)
floor.castShadow = false
floor.position.z = -.001
const grid = new T.GridHelper(18, 90, 0x354958, 0x354958)
grid.rotation.x = Math.PI/2
grid.material.transparent = true
grid.material.opacity = .48
scene.add(grid)

// Rebuild primitive arm visuals and joint axes from the exact URDF used for this run.
const frames = {base_link: new T.Group()}
frames.base_link.position.z = -numbers(robot.querySelector('joint[name="base_footprint_joint"] origin').getAttribute('xyz'))[2]
const axle = frames.base_link.position.z
scene.add(frames.base_link)
const joints = []
const palette = {ivory:0xe0e8ec, anthracite:0x192432, petrol_green:0x018e83,
  machined_metal:0x8c9ba8, status_lens:0x48f7cf, rubber_detail:0x17202b}
function mount(parent) {
  for (const joint of robot.querySelectorAll('joint')) {
    if (joint.querySelector('parent').getAttribute('link') !== parent) continue
    const name = joint.getAttribute('name')
    if (parent === 'base_link' && name !== 'mast_mount') continue
    const child = joint.querySelector('child').getAttribute('link')
    const frame = frames[child] = new T.Group()
    frames[parent].add(frame)
    const base = new T.Vector3(...numbers(joint.querySelector('origin').getAttribute('xyz')))
    frame.position.copy(base)
    const axis = joint.querySelector('axis')
    if (axis) joints.push({frame, name, base, axis:new T.Vector3(...numbers(axis.getAttribute('xyz'))),
                           slide:joint.getAttribute('type') === 'prismatic'})
    for (const visual of robot.querySelectorAll('link[name="' + child + '"] > visual')) {
      const box = visual.querySelector('box')
      const cyl = visual.querySelector('cylinder')
      const radius = Number(cyl?.getAttribute('radius'))
      const shape = box ? new T.BoxGeometry(...numbers(box.getAttribute('size')))
        : new T.CylinderGeometry(radius, radius, Number(cyl.getAttribute('length')), 48).rotateX(Math.PI/2)
      const obj = mesh(frame, shape, palette[visual.querySelector('material').getAttribute('name')])
      const origin = visual.querySelector('origin')
      obj.position.fromArray(numbers(origin.getAttribute('xyz')))
      obj.rotation.set(...numbers(origin.getAttribute('rpy') || '0 0 0'), 'ZYX')
    }
    mount(child)
  }
}
mount('base_link')
const table = {}
let cart
for (const visual of bench.querySelectorAll('model[name="station"] visual')) {
  const name = visual.getAttribute('name')
  const size = numbers(visual.querySelector('size').textContent)
  const color = {source:0x4587fd, target:0x18ceb1, pedestal:0x364558, tabletop:0x788998, barrier:0xd84255}[name.replace(/_[bc]$/, '')]
  const obj = table[name] = mesh(scene, new T.BoxGeometry(...size), color)
  obj.position.fromArray(numbers(visual.querySelector('pose').textContent))
  if (name.startsWith('barrier')) {
    obj.add(new T.LineSegments(new T.EdgesGeometry(obj.geometry), new T.LineBasicMaterial({color:0xff9b97})))
  }
}
if (factory) {
  document.title = 'SmartDrive V2.5 · Fabrika turu'
  document.querySelector('header b').textContent = 'SMARTDRIVE V2.5'
  for (const model of bench.querySelectorAll('model')) {
    const shape = model.querySelector('link[name="body"] collision size')
    if (!shape) continue
    const name = model.getAttribute('name')
    const [dx,dy,dz] = numbers(shape.textContent)
    const [x,y,z] = numbers(model.querySelector('pose').textContent)
    const wall = name.endsWith('_wall')
    const body = mesh(scene, new T.BoxGeometry(dx, dy, dz),
      wall ? 0x465363 : name.startsWith('rack') ? 0x426785 : 0xa17a4f)
    body.position.set(x,y,z)
    if (!wall && name !== 'crossing') fixtures.push(body)
    if (name === 'crossing') {
      cart = {body, y}
      body.material.color.setHex(0xffc344)
    }
    if (wall) Object.assign(body.material, {transparent:true, opacity:.26, depthWrite:false})
    body.add(new T.LineSegments(new T.EdgesGeometry(body.geometry),
      new T.LineBasicMaterial({color:wall ? 0x46576b : 0x97b6ca})))
  }
}
const size = numbers(bench.querySelector('model[name="workpiece"] visual size').textContent)
const block = mesh(scene, new T.BoxGeometry(...size), 0xff8c21)
const restZ = table.source.position.z + size[2]/2
const duration = rows.at(-1).time
const fmt = n => n.toFixed(1).replace('.', ',')
let activeFrame
if (RUN.result.vision) {
  document.querySelector('section small').textContent = RUN.paths ? 'GAZEBO   /   TEST 03' : 'GAZEBO   /   TEST 02'
  document.querySelector('h1').textContent = RUN.paths ? 'Engelden kaçınma' : 'Kameralı kavrama'
  showFrame(RUN.result.vision, RUN)
}
function showFrame(vision, frame) {
  activeFrame = frame
  ui('capture').hidden = false
  ui('point').textContent = vision.center_m.map((n,i) => 'XYZ'[i] + ' ' + fmt(n*1000)).join('  ') + ' mm'
  ui('image').onload = () => {
    const { naturalWidth:w, naturalHeight:h } = ui('image')
    const [x, y, width, height] = vision.top_box_px
    Object.assign(ui('box').style, {left:100*x/w+'%', top:100*y/h+'%',
      width:100*width/w+'%', height:100*height/h+'%'})
  }
  let depth = false
  ui('channel').textContent = 'İlk kare · RGB'
  ui('sensor').textContent = 'Derinlik'
  ui('image').src = frame.rgb
  ui('sensor').onclick = () => {
    depth = !depth
    ui('image').src = depth ? frame.depth : frame.rgb
    ui('channel').textContent = depth ? 'İlk kare · Derinlik' : 'İlk kare · RGB'
    ui('sensor').textContent = depth ? 'RGB' : 'Derinlik'
  }
}
const routes = {}
function line(group, points, style) {
  const geometry = new LineGeometry().setPositions(points.flat())
  const obj = new Line2(geometry, new LineMaterial(style))
  obj.computeLineDistances()
  group.add(obj)
}
let showRoutes = true
if (RUN.paths) {
  document.querySelector('section p').textContent = 'MoveIt 2  ·  OMPL  ·  80 g'
  for (const [phase, path] of Object.entries(RUN.paths)) {
    const group = routes[phase] = new T.Group()
    scene.add(group)
    if (RUN.result.planning.legs[phase].direct_collision) {
      line(group, path.reference, {color:0xffb677, linewidth:3, dashed:true, dashSize:.014, gapSize:.008})
    }
    line(group, path.planned, {color:0x42ffdd, linewidth:4})
  }
}
if (dock) {
  document.querySelector('section small').textContent = 'GAZEBO   /   TEST 04'
  document.querySelector('h1').textContent = dock.status === 'held' ? 'Erken duruş' : 'Yanaş ve taşı'
  document.querySelector('section p').textContent = 'Nav2  ·  RevF1  ·  MoveIt 2'
  ui('station').hidden = false
  ui('capture').hidden = true
  routes.drive = new T.Group()
  scene.add(routes.drive)
  if (factory) {
    for (const stop of RUN.result.stations) {
      for (const path of stop.paths) line(routes.drive, path.map(([x,y]) => [x,y,.005]),
        {color:stop.action === 'place' ? 0x42ffdd : 0x86acff, linewidth:3})
      if (!stop.paths.length) continue
      const [x,y] = stop.goal
      const canvas = document.createElement('canvas')
      canvas.width = canvas.height = 128
      const ctx = canvas.getContext('2d')
      ctx.fillStyle = '#172535'
      ctx.beginPath()
      ctx.arc(64, 64, 60, 0, 2*Math.PI)
      ctx.fill()
      ctx.strokeStyle = ctx.fillStyle = '#75f2da'
      ctx.lineWidth = 5
      ctx.stroke()
      ctx.font = 'bold 72px sans-serif'
      ctx.textAlign = 'center'
      ctx.fillText(stop.station, 64, 89)
      const label = new T.Sprite(new T.SpriteMaterial({map:new T.CanvasTexture(canvas)}))
      label.scale.setScalar(.44)
      label.position.set(x-.44,y+.54,1.08)
      labels.add(label)
    }
  } else line(routes.drive, RUN.approach.map(([x,y]) => [x,y,.004]), {color:0x42ffdd, linewidth:4})
  if (delivery) {
    document.querySelector('section small').textContent = 'GAZEBO   /   TEST 05'
    document.querySelector('h1').textContent = 'A → B teslimatı'
    document.querySelector('section p').textContent = 'ArUco  ·  RGB-D  ·  MoveIt 2'
    ui('leg').textContent = 'Nav2 rotası'
    ui('rejected').hidden = true
  }
  if (factory) {
    document.querySelector('section small').textContent = 'GAZEBO   /   VARDİYA 01'
    document.querySelector('h1').textContent = 'A → B → C'
    document.querySelector('section p').textContent = RUN.result.passed
      ? '2 teslimat  ·  D’ye dönüş' : RUN.result.completed_jobs + ' teslimat  ·  Tur durdu'
  }
  // Station alignment marks surround the nominal RevF1 footprint.
  const docks = factory ? RUN.result.stations.filter(s => s.paths.length).map(s => s.goal)
    : delivery ? RUN.result.stations.map(s => [s.goal_x_m,0]) : [[0,0]]
  for (const [offset,dy] of docks) {
    for (const x of [-1,1]) for (const y of [-1,1]) {
      line(routes.drive, [[offset+.24*x,dy+.30*y,.004],[offset+.35*x,dy+.30*y,.004],[offset+.35*x,dy+.19*y,.004]],
        {color:0xbbd6ec, linewidth:3})
    }
  }
}
if (RUN.paths || dock) {
  ui('routes').hidden = false
  ui('toggle').onclick = () => {
    showRoutes = !showRoutes
    ui('key').hidden = !showRoutes
    ui('toggle').textContent = showRoutes ? 'Rotaları gizle' : 'Rotaları göster'
    ui('toggle').setAttribute('aria-pressed', String(showRoutes))
    dirty = true
  }
}
const near = (a, b) => Math.hypot(a.part_x-b.x, a.part_y-b.y, a.part_z-restZ)
let playing = true, elapsed = 0, last = 0
function setPlaying(value) {
  playing = value
  dirty = true
  const icon = playing ? 'M6 4h4v16H6zM14 4h4v16h-4z' : 'M6 3l14 9-14 9z'
  ui('play').innerHTML = '<svg width="20" height="20" viewBox="0 0 24 24" fill="currentColor"><path d="'+icon+'"/></svg>'
}
ui('play').onclick = () => {
  if (elapsed >= duration) elapsed = 0
  setPlaying(!playing)
}
ui('seek').oninput = e => {
  elapsed = Number(e.target.value) * duration
  setPlaying(false)
}
function render(now) {
  requestAnimationFrame(render)
  if (playing && last) elapsed = Math.min(duration, elapsed + (now-last)/1000)
  last = now
  if (!playing && !dirty) return
  if (elapsed >= duration && playing) setPlaying(false)
  const r = rows[Math.max(0, Math.round(elapsed / duration * rows.length) - 1)]
  if (cart) cart.body.position.y = cart.y + r.cart_travel
  const station = factory ? RUN.result.stations.find(s => !s.end_tick || s.end_tick >= r.time*1000)
      ?? RUN.result.stations.at(-1)
    : delivery && r.time*1000 >= dock.first_arm_tick+dock.planning.checked_samples
    ? RUN.result.stations[1] : dock
  const driving = delivery ? ['drive', 'brake', 'dock', 'scan'].includes(r.phase) : dock && (dock.status === 'held' || r.time < dock.arm_start_s)
  if (dock) {
    frames.base_link.position.set(r.base_x, r.base_y, r.base_z)
    frames.base_link.rotation.set(r.roll, r.pitch, r.yaw, 'ZYX')
    if (delivery && view === 1) {
      camera.position.x += r.base_x - tracking
      controls.target.x += r.base_x - tracking
      camera.position.y += r.base_y - trackingY
      controls.target.y += r.base_y - trackingY
      trackingY = r.base_y
      tracking = r.base_x
      controls.update()
    } else if (!delivery && !view) {
      const shift = Math.max(0, -r.base_x) - tracking
      tracking += shift
      controls.target.x -= shift * .45
      camera.position.add(new T.Vector3(-.24, -.38, .18).multiplyScalar(shift))
      controls.update()
    }
    if (!factory) ui('capture').hidden = !(r.time >= RUN.captureTime)
    routes.drive.visible = showRoutes && driving
    const held = dock.status === 'held' && r.time >= duration - .18
    ui('station').classList.toggle('hold', held)
    ui('lock').textContent = held ? 'Kol açılmadı' : r.time * 1000 >= dock.verified_tick
      ? 'Duruş doğrulandı' : 'Açılma izni yok'
    if (delivery && !factory) {
      ui('lock').textContent = r.time*1000 >= station.verified_tick
        ? 'ArUco ' + station.marker + ' doğrulandı'
        : station === dock ? 'A istasyonuna doğru' : 'B istasyonuna doğru'
      ui('capture').hidden = r.time < RUN.captureTime || station !== dock
      ui('key').hidden = !showRoutes || (!driving && view === 1)
      ui('leg').textContent = station === dock ? 'A · Yükleme' : 'B · Teslimat'
      routes.drive.visible = showRoutes && (driving || view !== 1)
    }
    if (factory) {
      const action = {pick:'Yükleme', place:'Teslimat', park:'Park'}[station.action]
      ui('leg').textContent = station.station + ' · ' + action
      routes.drive.visible = showRoutes && (driving || view !== 1)
      ui('key').hidden = !routes.drive.visible
      ui('lock').textContent = r.time*1000 >= station.verified_tick
        ? 'ArUco ' + station.marker + ' doğrulandı' : station.station + ' istasyonuna doğru'
      if ((r.cart_travel > .1 && r.cart_travel < 3 && r.phase === 'brake') ||
          RUN.result.lidar_stops.some(s => r.time*1000 >= s.start_ms && r.time*1000 <= s.end_ms)) {
        ui('lock').textContent = 'Lidar · Yol kapalı'
        ui('station').classList.add('hold')
      }
      const frame = station.vision && RUN.captures[station.station]
      if (frame && r.time >= frame.stamp && activeFrame !== frame) showFrame(station.vision, frame)
      ui('capture').hidden = !frame || r.time < frame.stamp
    }
    ui('metric1').textContent = driving ? 'Şasi hızı' : 'Tabladan yükseklik'
    ui('metric2').textContent = driving ? 'Kol konumu' : 'Çene açıklığı'
    ui('metric3').textContent = driving ? 'İstasyona uzaklık' : 'Hedefe uzaklık'
    if (driving && !delivery) {
      ui('leg').textContent = 'Nav2 rotası'
      ui('rejected').hidden = true
    }
  }
  for (const j of joints) {
    if (j.slide) j.frame.position.copy(j.base).addScaledVector(j.axis, r[j.name])
    else j.frame.quaternion.setFromAxisAngle(j.axis, r[j.name])
  }
  block.position.set(r.part_x, r.part_y, r.part_z)
  block.quaternion.set(r.qx, r.qy, r.qz, r.qw)
  if (RUN.paths) {
    const phase = ['unfold', 'ready', 'align', 'approach', 'grip'].includes(r.phase) ? 'align' : 'transfer'
    routes.align.visible = !driving && showRoutes && phase === 'align'
    routes.transfer.visible = !driving && showRoutes && phase === 'transfer'
    if (!driving) {
      ui('rejected').hidden = !RUN.result.planning.legs[phase].direct_collision
      ui('leg').textContent = phases[phase] + ' rotası'
    }
  }
  ui('height').textContent = driving ? fmt(100*r.speed) + ' cm/s' : fmt(1000*Math.max(0, r.part_z-restZ)) + ' mm'
  ui('gap').textContent = driving ? (r.stowed ? 'Toplu' : 'Açık') : fmt(1000*(r.left_finger+r.right_finger)) + ' mm'
  let target = table.target?.position
  if (factory) {
    const next = RUN.result.stations[RUN.result.stations.indexOf(station)+1]
    const destination = station.action === 'pick' && next ? next : station
    target = {x:destination.goal[0]+.16, y:destination.goal[1]+.54}
  }
  const distance = driving ? Math.hypot(r.base_x - (factory ? station.goal[0] : station.goal_x_m),
    r.base_y - (factory ? station.goal[1] : 0)) : near(r, target)
  ui('distance').textContent = fmt(1000*distance) + ' mm'
  ui('phase').textContent = factory && r.phase === 'extend' ? station.station + ' istasyonu' : phases[r.phase]
  ui('seek').value = elapsed / duration
  ui('clock').textContent = fmt(elapsed) + ' / ' + fmt(duration) + ' s'
  renderer.render(scene, camera)
  dirty = false
}
new GLTFLoader().parse(Uint8Array.from(atob(RUN.base), c => c.charCodeAt(0)).buffer, '', gltf => {
  gltf.scene.rotation.x = Math.PI/2
  gltf.scene.traverse(o => { if (o.isMesh) o.castShadow = o.receiveShadow = true })
  gltf.scene.position.z = -axle
  frames.base_link.add(gltf.scene)
  ui('notice').hidden = true
  ui('result').textContent = dock?.status === 'held' ? 'Kol açılmadı' : RUN.result.passed ? 'Test başarılı' : 'Test başarısız'
  ui('result').classList.toggle('fail', !RUN.result.passed)
  setPlaying(playing)
  requestAnimationFrame(render)
}, () => { ui('notice').textContent = 'RevF1 modeli yüklenemedi.' })
