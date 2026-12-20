'use strict';
const el = (id) => document.getElementById(id);
const ctx = document.querySelector('canvas').getContext('2d');
const colors = ['#5de0bc', '#75adff', '#c8a4ff'];
const phases = {
  settle: 'Hazırlık',
  approach: 'Yaklaşma',
  down: 'İniş',
  close: 'Kavrama',
  lift: 'Kaldırma',
  drive: 'Taşıma',
  stop: 'Duruş',
  lower: 'İndirme',
  release: 'Bırakma',
  clear: 'Geri çekilme',
  stow: 'Katlanma',
  verify: 'Doğrulama',
};
const source = el('source');
const seek = el('seek');
const play = el('play');
const live = el('live');
let frames = [],
  position = 0,
  playing = false,
  watching = false,
  generation = 0;
const format = (x, digits = 2) => (Number.isFinite(x) ? x.toFixed(digits) : '—');

function rect(x, y, w, h, color, radius = 0) {
  ctx.fillStyle = color;
  ctx.beginPath();
  ctx.roundRect(x, y, w, h, radius);
  ctx.fill();
}

function label(text, x, y, color = '#a8c0da', size = 17) {
  ctx.font = '600 ' + size + 'px "Segoe UI", sans-serif';
  ctx.fillStyle = color;
  ctx.fillText(text, x, y);
}

function heading(name, color) {
  const node = document.createElement('h3');
  node.style.color = color;
  node.textContent = name;
  el('readings').append(node);
}

function reading(name, value) {
  const row = document.createElement('div');
  const item = document.createElement('b');
  item.textContent = value;
  row.append(name, item);
  el('readings').append(row);
}

function vehicle(x, y, yaw, color) {
  ctx.save();
  ctx.translate(x, y);
  ctx.rotate(-yaw);
  for (const side of [-1, 1]) rect(-14, side * 24 - 5, 28, 10, '#070c12', 3);
  rect(-31, -23, 62, 46, color, 9);
  rect(-25, -17, 37, 34, '#192d40', 6);
  label('›', 15, 7, '#0e2333', 24);
  ctx.restore();
}

function transfer(frame) {
  el('phase').textContent = phases[frame.phase];
  label('ALIM', 181, 38);
  label('TESLİM', 717, 38);
  label('1,50 m', 444, 38);
  const x = (v) => 560 + 360 * v;
  frame.robots.forEach(({ base, part, gap, tool }, i) => {
    const color = colors[i],
      name = 'AMR-0' + (i + 1);
    const lane = 2 * i - 2;
    const y = (v) => 161 + i * 160 - (v - lane) * 107;
    const by = y(base[1]),
      bx = x(base[0]);
    rect(25, by - 100, 850, 139, '#142437', 14);
    label(name, 43, by + 6, color, 19);
    for (const dock of [-1, 0.5]) {
      rect(x(dock) - 58, y(lane + 0.54) - 23, 116, 46, '#344961', 6);
      rect(x(dock) - 50, y(lane + 0.54) - 16, 100, 32, '#25374c', 3);
    }
    rect(155, by - 1, 635, 2, '#40546c');
    rect(x(-1), by - 2, Math.max(0, bx - x(-1)), 4, color, 2);
    vehicle(bx, by, 0, color);
    const tx = x(tool[0]),
      ty = y(tool[1]);
    rect(tx - 6, ty, 12, by - ty + 3, '#bed0e6', 5);
    rect(tx - 12, ty + 11, 24, 6, '#849bb6', 2);
    for (const side of [-1, 1]) rect(tx + side * (gap * 180 + 2) - 2, ty - 10, 4, 24, color);
    rect(x(part[0]) - 8, y(part[1]) - 8, 16, 16, '#ffb558', 3);
    heading(name, color);
    reading('Yük konumu · X', format(part[0], 3) + ' m');
    reading('Kaldırma', format((part[2] - 0.704) * 1000, 1) + ' mm');
    reading('Çene açıklığı', format(gap * 1000, 1) + ' mm');
  });
}

function odometry(frame, trail) {
  const [x, y, yaw, v, w] = frame.pose;
  const gazebo = source.value === 'gazebo';
  const scale = gazebo ? 54 : 320;
  const point = ([a, b]) => [450 + (a - x) * scale, 270 - (b - y) * scale];
  const origin = point([0, 0]);
  const step = gazebo ? 54 : 80;
  for (let i = origin[0] % step; i < 900; i += step) rect(i, 0, 1, 540, '#1a2b40');
  for (let i = origin[1] % step; i < 540; i += step) rect(0, i, 900, 1, '#1a2b40');
  ctx.beginPath();
  trail.forEach((p) => ctx.lineTo(...point(p)));
  ctx.lineWidth = 4;
  ctx.strokeStyle = colors[1];
  ctx.stroke();
  const c = Math.cos(yaw),
    s = Math.sin(yaw);
  for (const [a, b] of frame.scan || []) {
    const [u, z] = point([x + (a + 0.211) * c - b * s, y + (a + 0.211) * s + b * c]);
    rect(u - 3, z - 3, 6, 6, colors[0], 3);
  }
  vehicle(450, 270, yaw, colors[1]);
  label(gazebo ? '1 m / kare' : '25 cm / kare', 28, 512);
  label('ODOM  ↑ Y   → X', 28, 38);
  heading('RevF1 · Odometri', colors[1]);
  reading('X / Y', format(x) + ' / ' + format(y) + ' m');
  reading('Yön', format((yaw * 180) / Math.PI, 1) + '°');
  reading('Hız', format(v) + ' m/s');
  reading('Açısal hız', format(w) + ' rad/s');
  if (gazebo) {
    const scan = frame.scan || [];
    el('phase').textContent = scan.length && frame.gyro != null ? 'EKF' : 'Eksik sensör';
    heading('Gazebo · Sensörler', colors[0]);
    reading('IMU · Z', format(frame.gyro, 3) + ' rad/s');
    reading('LiDAR noktası', scan.length);
    reading('En yakın örnek', format(Math.min(...scan.map(([a, b]) => Math.hypot(a, b)))) + ' m');
  } else {
    const m = frame.motor;
    el('phase').textContent = m?.state || 'Veri bekleniyor';
    if (!m) return;
    for (const side of ['left', 'right']) {
      heading(side === 'left' ? 'Sol motor' : 'Sağ motor', colors[0]);
      reading(
        'Hedef / ölçüm',
        format(+m['target_' + side + '_rpm'], 1) +
          ' / ' +
          format(+m['measured_' + side + '_rpm'], 1) +
          ' rpm',
      );
      reading('PWM', format(+m['pwm1000_' + side] / 10, 1) + ' %');
    }
    reading('Seri port', m.connection === 'connected' ? 'Bağlı' : 'Kesildi');
  }
}

function status(text, color) {
  el('connect').textContent = text;
  el('connect').style.setProperty('--dot', color);
}

function draw(frame, index) {
  ctx.clearRect(0, 0, 900, 540);
  el('readings').replaceChildren();
  if (frame.robots) transfer(frame);
  else odometry(frame, frame.path || frames.slice(0, index + 1).map((f) => f.pose));
}

function show() {
  const end = frames.at(-1).t;
  position = Math.min(position, end);
  const index = frames.findLastIndex((f) => f.t <= position);
  draw(frames[Math.max(0, index)], index);
  seek.value = Math.round((position / end) * 1000);
  el('time').textContent = format(position, 1) + ' / ' + format(end, 1) + ' s';
}

function setPlaying(on) {
  playing = on;
  play.textContent = on ? 'Duraklat' : 'Oynat';
}

async function poll(key) {
  if (key !== generation) return;
  try {
    const response = await fetch('/api/twin/' + source.value + '/live', {
      signal: AbortSignal.timeout(1200),
    });
    const data = await response.json();
    if (key !== generation) return;
    if (!data.live) throw Error();
    draw(data.frame);
    el('time').textContent = data.frame.robots ? format(data.frame.stamp, 1) + ' s' : 'ROS 2';
    status('Canlı', colors[0]);
  } catch {
    if (key !== generation) return;
    ctx.clearRect(0, 0, 900, 540);
    el('readings').replaceChildren();
    el('phase').textContent = 'Çevrim dışı';
    label('Simülasyon verisi bekleniyor', 300, 270);
    status('Veri yok', '#ff9583');
  }
  setTimeout(() => poll(key), 250);
}

async function load(watch = false) {
  const key = ++generation;
  watching = watch;
  setPlaying(false);
  play.disabled = seek.disabled = true;
  frames = [];
  seek.value = 0;
  el('time').textContent = '';
  el('phase').textContent = '';
  el('readings').replaceChildren();
  ctx.clearRect(0, 0, 900, 540);
  live.hidden = false;
  live.textContent = watch ? 'Kayda dön' : 'Canlı izle';
  const [scene, note] = {
    transfer: [
      'PhysX · Paralel hatlar',
      'Turuncu kareler 80 g yükleri gösterir. Üstten görünümde hatlar ve araçlar şematik çizilir. Yük ve çene ölçümleri PhysX simülasyonundan gelir.',
    ],
    gazebo: [
      'Gazebo · LiDAR',
      'Yeşil noktalar seyreltilmiş LiDAR örnekleri, mavi çizgi EKF izidir. Görünüm robotu odometri koordinatlarında takip eder.',
    ],
    'stm32-pty': [
      'ROS 2 · Motor testi',
      'Sanal seri port üzerinden ölçülen tekerlek odometrisi ve motor tanısı. Deney sırasında bağlantı kaybı ve motor arızaları uygulanır.',
    ],
  }[source.value];
  el('scene').textContent = scene;
  el('note').textContent = note;
  status('Bağlanıyor', colors[1]);
  if (watch) return poll(key);
  try {
    const response = await fetch('/api/twin/' + source.value + '/replay');
    const data = await response.json();
    if (key !== generation) return;
    frames = data;
    position = 0;
    show();
    play.disabled = seek.disabled = false;
    status('Kayıt', colors[1]);
  } catch {
    if (key === generation) status('Kayıt açılamadı', '#ff9583');
  }
}

source.onchange = () => load();
live.onclick = () => load(!watching);
seek.oninput = () => {
  setPlaying(false);
  position = (seek.value / 1000) * frames.at(-1).t;
  show();
};
play.onclick = () => {
  if (position >= frames.at(-1).t) position = 0;
  setPlaying(!playing);
};
let last = performance.now();
function advance(now) {
  if (playing) {
    position += (now - last) / 1000;
    show();
    if (position >= frames.at(-1).t) setPlaying(false);
  }
  last = now;
  requestAnimationFrame(advance);
}
load();
requestAnimationFrame(advance);
