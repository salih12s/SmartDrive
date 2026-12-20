'use strict';
const $ = (id) => document.getElementById(id);
const names = ['X', 'Y', 'Z'];
const colors = ['#5de0bc', '#7ab1ff', '#caa3ff'];
const pad = (n) => String(n).padStart(2, '0');
function time(t) {
  return [Math.floor(t / 3600) % 24, Math.floor(t / 60) % 60, t % 60].map(pad).join(':');
}
const px = (x) => 96 + 118 * x,
  py = (y) => 88 + 77 * y;
const group = (x, y, content) => `<g transform="translate(${x} ${y})">${content}</g>`;
const box = (x, y, w, h, fill, r = 4) =>
  `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${r}" fill="${fill}"/>`;
const text = (x, y, value, kind = '') => `<text x="${x}" y="${y}" class="${kind}">${value}</text>`;
const crate = (x, y) => group(x, y, box(-10, -10, 20, 20, '#ffb861', 3) + box(-2, -10, 4, 10, '#ffdc99', 0));
const path = (pts, color, width, dash = '') =>
  `<polyline points="${pts.map(([x, y]) => px(x) + ',' + py(y)).join(' ')}" stroke="${color}" stroke-width="${width}" stroke-linecap="round" stroke-linejoin="round" fill="none" stroke-dasharray="${dash}"/>`;

function initFloor(s) {
  let svg =
    `<defs><pattern id="grid" width="24" height="24" patternUnits="userSpaceOnUse"><path d="M24 0H0V24" fill="none" stroke="#1b2b3f"/></pattern></defs>` +
    box(0, 0, 900, 536, 'url(#grid)');
  const roads = [
    [
      [0, 1],
      [5, 1],
    ],
    [
      [0, 3],
      [5, 3],
    ],
    [
      [5, 2],
      [6, 2],
    ],
    ...[1, 3, 5].map((x) => [
      [x, 0],
      [x, 4],
    ]),
  ];
  for (const [stroke, width] of [
    ['#32465d', 55],
    ['#1d2d40', 52],
  ])
    for (const road of roads) svg += path(road, stroke, width);
  for (const road of roads) svg += path(road, '#3b5067', 2, '6 9');
  for (const x of [2, 4]) {
    svg += path(
      [
        [x, 0],
        [x, 4],
      ],
      '#34435a',
      40,
    );
    for (const dx of [-22, 22])
      svg += `<path d="M${px(x) + dx} 70V414" stroke="#b69e5b" stroke-width="2" stroke-dasharray="9 7"/>`;
    for (const y of [1, 3])
      for (let i = -2; i <= 2; i++) svg += box(px(x) - 18, py(y) + i * 10 - 2, 36, 4, '#66809a', 0);
    svg += text(px(x), 47, x === 2 ? 'FORKLİFT' : 'YAYA', 'caption');
  }
  svg +=
    text(78, 46, 'HAMMADDE', 'caption') +
    text(78, 490, 'ÜRETİM', 'caption') +
    text(819, 490, 'ÜRÜN', 'caption');
  s.robots.forEach((r, i) => {
    svg += group(
      px(r.home[0]),
      py(r.home[1]),
      '<rect x="-32" y="-30" width="64" height="60" rx="10" fill="#122e3a" stroke="#53acac" stroke-dasharray="5 4"/>' +
        text(0, 5, '⚡') +
        text(0, 49, 'D' + (i + 1), 'caption'),
    );
  });
  svg += '<g id="equipment"></g><g id="routes"></g>';
  s.robots.forEach((r, i) => {
    svg += `<g id="amr${i}" class="actor">${box(-23, -20, 46, 40, '#0b111a', 11)}${box(-21, -18, 42, 36, colors[i], 9)}${box(-12, -19, 24, 4, '#1d3851', 2)}${box(-12, 15, 24, 4, '#1d3851', 2)}<text y="5" style="fill:#0e1b29;font-weight:800">0${i + 1}</text><g id="payload${i}">${crate(18, -15)}</g></g>`;
  });
  svg += `<g id="forklift" class="actor"><g id="forks"><path d="M-9 -10V-32 M9 -10V-32" stroke="#e7edf6" stroke-width="4"/>${box(-20, -15, 40, 35, '#111c29', 6)}${box(-16, -16, 32, 38, '#f9dc73', 6)}${box(-12, -11, 24, 20, '#182639')}${box(-8, -8, 16, 11, '#536b80')}${box(-19, -20, 38, 5, '#9cacc3')}</g></g>`;
  svg +=
    '<g id="worker" class="actor"><circle r="20" fill="#f581a4" opacity=".18"/><rect x="-14" y="-6" width="28" height="14" rx="7" fill="#ff8aa7"/><circle cy="-3" r="9" fill="#ffd0df" stroke="#77334d" stroke-width="2"/></g>';
  $('floor').innerHTML = svg;
  $('lines').innerHTML = names
    .map(
      (name) => `<article id="line${name}">
    <div class="line"><h3>${name} hattı <span></span></h3><b class="mode"></b></div>
    <div class="values"><div>Hammadde<b></b></div><div>Tampon<b></b></div><div>Ürün rafı<b></b></div></div>
    <div class="progress"><div></div></div>
    <div class="buttons"><button data-line="${name}"></button><button data-line="${name}" data-action="supply">Stok ekle</button><button data-line="${name}" data-action="ship">Sevk et</button></div>
  </article>`,
    )
    .join('');
}

function mode(l, machine) {
  if (l.fault) return ['fault', 'Arıza · ' + l.downtime + ' sn'];
  if (machine.stop)
    return [
      'blocked',
      (machine.stop === 'service' ? 'Bakım' : 'Onarım') + ' · ' + machine.remaining_s + ' sn',
    ];
  if (l.rack === state.rack_limit && l.belt[2]) return ['blocked', 'Raf dolu'];
  if (l.belt[1]) return ['active', 'İşleniyor · ' + 4 * l.remaining + ' sn'];
  if (l.belt.some(Boolean) || l.queue.length) return ['active', 'Bant çalışıyor'];
  if (l.inbound) return ['active', 'Parça bekliyor'];
  if (!l.stock) return ['blocked', 'Stok yok'];
  return ['idle', 'Hazır'];
}

function equipment(name, l, i) {
  const [status, label] = mode(l, state.insights.machines[name]);
  const article = $('line' + name);
  article.dataset.mode = status;
  article.querySelector('h3 span').textContent =
    l.source + ' rafı' + (l.refill ? ' · ikmal ' + (l.refill - state.tick) * 4 + ' sn' : '');
  article.querySelector('.mode').textContent = label;
  const counts = [
    l.stock + ' / ' + state.raw_limit,
    l.inbound + l.queue.length + ' / 2',
    l.rack + ' / ' + state.rack_limit,
  ];
  article.querySelectorAll('.values b').forEach((e, j) => (e.textContent = counts[j]));
  article.querySelector('.progress div').style.width =
    (l.belt[1] ? 100 * (1 - l.remaining / l.cycle) : 0) + '%';
  const [fault, supply, ship] = article.querySelectorAll('button');
  fault.dataset.action = l.fault ? 'repair' : 'fault';
  fault.textContent = l.fault ? 'Onar' : 'Arıza ver';
  supply.disabled = l.stock === state.raw_limit;
  ship.disabled = !l.rack;
  let rack = box(-85, 17, 170, 46, '#2b4057', 7) + text(-62, 46, l.source, 'name');
  for (let j = 0; j < state.raw_limit; j++)
    rack += box(-41 + j * 14, 28, 11, 24, j < l.stock ? '#c9995c' : '#162535', 2);
  rack += box(-42, py(0) - 20, 84, 40, '#35506b', 7) + text(0, py(0) + 5, 'ALIM', 'caption');
  const tint = l.fault ? '#ff9078' : l.belt[1] ? '#5de0bc' : '#7694b3';
  let belt = box(-28, 374, 56, 151, '#394e65', 8) + box(-23, 379, 46, 141, '#172537', 5);
  belt += `<path d="M0 387V519" stroke="#415970" stroke-width="36" stroke-dasharray="3 7" class="${state.running && !l.fault && l.belt.some(Boolean) && status !== 'blocked' ? 'moving' : ''}"/>`;
  belt += box(-35, 442, 70, 46, tint, 6) + box(-28, 446, 56, 38, '#1a3044', 4) + text(-66, 470, name, 'name');
  belt += box(41, 445, 48, 75, '#2b4057', 6);
  for (let j = 0; j < state.rack_limit; j++)
    belt += box(48, 500 - j * 16, 34, 12, j < l.rack ? '#64d3af' : '#172537', 2);
  l.belt.forEach((id, j) => {
    if (id) belt += crate(0, 428 + 36 * j);
  });
  l.queue.forEach((id, j) => {
    belt += crate(-53 - 25 * j, 404);
  });
  return group(px(1 + 2 * i), 0, rack + belt);
}

let state,
  busy = false,
  seq = 0;
function paint(s) {
  if (!state) initFloor(s);
  const previous = state;
  state = s;
  if (!$('analysis').hidden) showInsights(s);
  $('clock').textContent = time(s.clock);
  $('shift').textContent = s.shift === 'day' ? 'Gündüz vardiyası' : 'Gece vardiyası';
  $('connect').textContent = 'Bağlı';
  $('connect').style.setProperty('--dot', '#5de0bc');
  $('run').disabled = !!s.error;
  $('run').classList.toggle('pause', s.running);
  $('run').textContent = s.running ? 'Ⅱ  Duraklat' : '▶  Başlat';
  $('status').textContent = s.running ? 'ÇALIŞIYOR' : 'BEKLEMEDE';
  for (const key of ['automatic', 'logistics']) $(key).checked = s[key];
  const lines = Object.values(s.lines);
  const total = (fn) => lines.reduce((n, l) => n + fn(l), 0);
  const measures = [
    ['Açık sipariş', s.orders.filter((o) => !o.finished).length],
    ['Hammadde', total((l) => l.stock)],
    ['Süreçte', total((l) => l.queue.length + l.inbound + l.belt.filter(Boolean).length)],
    ['Üretilen', total((l) => l.shipped + l.rack)],
    ['Sevk edilen', total((l) => l.shipped)],
    ['Ret', total((l) => l.scrap)],
  ];
  $('metrics').innerHTML = measures
    .map(([k, v]) => `<div class="metric">${k}<strong>${v} <small>adet</small></strong></div>`)
    .join('');
  const move = (id, [x, y]) => ($(id).style.transform = `translate(${px(x)}px,${py(y)}px)`);
  if (
    !previous ||
    previous.tick !== s.tick ||
    previous.running !== s.running ||
    JSON.stringify(previous.lines) !== JSON.stringify(s.lines) ||
    JSON.stringify(previous.insights.machines) !== JSON.stringify(s.insights.machines)
  ) {
    $('equipment').innerHTML = names.map((name, i) => equipment(name, s.lines[name], i)).join('');
    $('routes').innerHTML = s.robots
      .map((r, i) => path([r.pos, ...r.path.slice(0, 6)], colors[i], 3, '7 6'))
      .join('');
    s.robots.forEach((r, i) => {
      move('amr' + i, r.pos);
      $('payload' + i).setAttribute('visibility', r.loaded ? 'visible' : 'hidden');
    });
    for (const [kind, point] of Object.entries(s.traffic)) move(kind, point);
    $('forks').setAttribute('transform', s.tick % 24 < 12 ? 'rotate(180)' : 'rotate(0)');
  }
  $('orders').innerHTML = s.orders
    .slice()
    .reverse()
    .map((o) => {
      const l = s.lines[o.line];
      const label = o.finished
        ? 'Tamamlandı'
        : l.fault
          ? 'Arıza'
          : s.insights.machines[o.line].stop
            ? 'Bakım'
            : o.pending === o.qty
              ? 'Sırada'
              : 'Üretimde';
      return `<tr><td>#${o.id}</td><td>${o.line}</td><td>${['Normal', 'Yüksek', 'Acil'][o.priority]}</td><td>${o.done} / ${o.qty}</td><td class="${o.finished ? 'good' : l.fault ? 'bad' : ''}">${label}</td></tr>`;
    })
    .join('');
  $('summary').textContent = s.orders.length + ' sipariş';
  $('events').innerHTML = s.events
    .slice()
    .reverse()
    .map(([t, msg]) => `<div><time>${time(s.clock + (t - s.tick) * 4)}</time>${msg}</div>`)
    .join('');
  $('safety').textContent = s.gap ? 'En yakın robot ve geçiş trafiği · ' + s.gap.toFixed(2) + ' m' : '';
  if (s.error) warn(s.error);
}
function warn(message) {
  $('alert').textContent = message;
  $('alert').hidden = false;
}
async function request(body) {
  if (busy) return;
  const id = ++seq;
  if (body) {
    busy = true;
    $('alert').hidden = true;
  }
  try {
    const response = await fetch(
      '/api/production',
      body
        ? {
            method: 'POST',
            headers: { 'Content-Type': 'application/json', 'X-SmartDrive': 'fleet' },
            body: JSON.stringify(body),
          }
        : {},
    );
    const data = await response.json();
    if (id !== seq) return;
    if (response.ok) paint(data);
    else warn(data.error);
  } catch {
    if (id !== seq) return;
    $('connect').textContent = 'Bağlantı yok';
    $('connect').style.removeProperty('--dot');
    $('run').disabled = true;
    if (!$('analysis').hidden) $('skip-hint').textContent = 'Bağlantı yok';
    if (body) warn('Komut sonucu alınamadı. Kayıtları kontrol edin.');
  } finally {
    if (body) busy = false;
  }
}
$('run').onclick = () => request({ action: state.running ? 'pause' : 'start' });
$('lines').onclick = (e) => {
  if (e.target.dataset.action) request({ ...e.target.dataset });
};
for (const action of ['automatic', 'logistics'])
  $(action).onchange = (e) => request({ action, enabled: e.target.checked });
$('order').onsubmit = (e) => {
  e.preventDefault();
  const item = Object.fromEntries(new FormData(e.target));
  request({
    action: 'order',
    line: item.line,
    priority: Number(item.priority),
    qty: Number(item.qty),
    defect: !!item.defect,
  });
};
async function poll() {
  await request();
  setTimeout(poll, 220);
}
setupInsights(request, () => state);
poll();
