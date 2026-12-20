const $ = (id) => document.getElementById(id);
const colors = ['#70aaff', '#50dbb3', '#c899ff'];
const modes = {
  idle: 'Hazır',
  pickup: 'Alıma gidiyor',
  delivery: 'Yük taşıyor',
  return: 'Dönüş',
  charging: 'Şarj oluyor',
};
const labels = {
  queued: 'Bekliyor',
  assigned: 'Atandı',
  verified: 'Görüntü doğrulandı',
  loaded: 'Yüklendi',
  completed: 'Teslim edildi',
  rejected: 'Parça reddedildi',
  cancelled: 'İptal edildi',
  pause: 'Duraklatıldı',
  start: 'Başlatıldı',
  charged: 'Şarj tamamlandı',
  closed: 'Koridor kapandı',
  opened: 'Koridor açıldı',
};
let current,
  tab = 'jobs',
  pending = false,
  sequence = 0;
const number = (n) => n.toLocaleString('tr-TR', { maximumFractionDigits: 2 });
const time = (t) =>
  [Math.floor(t / 3600), Math.floor(t / 60) % 60, t % 60].map((i) => String(i).padStart(2, '0')).join(':');
const point = ([x, y]) => [70 + 110 * x, 43 + 83 * y];
const translate = (p) => 'translate(' + point(p).join(' ') + ')';
const shape = (points, color, size, dash = '') =>
  '<polyline points="' +
  points.map(point).join(' ') +
  '" fill="none" stroke="' +
  color +
  '" stroke-width="' +
  size +
  '" stroke-dasharray="' +
  dash +
  '" stroke-linejoin="round" stroke-linecap="round"/>';
function map(s) {
  if (!$('routes')) {
    const cells = [...s.aisles, ...Object.values(s.docks), ...s.robots.map((r) => r.home)];
    let roads = '',
      detail = '';
    cells.forEach(([x, y]) => {
      for (let [u, v] of [
        [x + 1, y],
        [x, y + 1],
      ]) {
        if (!cells.some(([a, b]) => a === u && b === v)) continue;
        roads += shape(
          [
            [x, y],
            [u, v],
          ],
          '#223349',
          48,
        );
        detail += shape(
          [
            [x, y],
            [u, v],
          ],
          '#506783',
          1.6,
          '6 7',
        );
      }
    });
    let svg =
      '<defs><pattern width="22" height="22" patternUnits="userSpaceOnUse" id="grid"><path d="M22 0H0V22" stroke="#192638" fill="none"/></pattern></defs><rect width="800" height="418" fill="url(#grid)"/>' +
      roads +
      detail;
    for (let x of [2, 4]) {
      svg +=
        '<g transform="' +
        translate([x, 2]) +
        '"><rect x="-59" y="-45" width="118" height="90" rx="7" fill="#192b3e" stroke="#3b506a"/>';
      for (let i = 0; i < 6; i++)
        svg +=
          '<rect x="' +
          (-51 + (i % 3) * 35) +
          '" y="' +
          (-37 + Math.floor(i / 3) * 40) +
          '" width="32" height="34" rx="3" fill="#2c4057" stroke="#405571"/>';
      svg += '</g>';
    }
    for (const [name, pos] of Object.entries(s.docks)) {
      const fill = pos[1] === 0 ? '#8fbfff' : '#62e0bc';
      svg +=
        '<g transform="' +
        translate(pos) +
        '"><rect x="-40" y="-25" width="80" height="50" rx="8" stroke="' +
        fill +
        '" fill="#1a2b3d"/><text fill="' +
        fill +
        '" x="-54" y="5">' +
        name +
        '</text></g>';
    }
    svg += '<text x="70" y="47" fill="#91a9c5">GİRİŞ</text><text x="70" y="380" fill="#91a9c5">ÇIKIŞ</text>';
    s.robots.forEach((r, i) => {
      svg +=
        '<g transform="' +
        translate(r.home) +
        '"><rect x="-29" y="-29" width="58" height="58" rx="8" fill="#102b32" stroke="#5cadad" stroke-dasharray="5 3"/><text fill="#7ddbc9" y="5">⚡</text><text fill="#89a6ba" y="46">D' +
        (i + 1) +
        '</text></g>';
    });
    svg += '<g id="routes"></g>';
    s.robots.forEach((r, i) => {
      svg +=
        '<g id="unit' +
        i +
        '" class="unit" transform="' +
        translate(r.pos) +
        '"><rect x="-24" y="-20" width="48" height="40" rx="10" fill="' +
        colors[i] +
        '" stroke="#081421" stroke-width="3"/><path d="M-13-17H13 M-13 17H13" stroke="#14263a" stroke-width="4"/><text fill="#0c1722" y="5">0' +
        (i + 1) +
        '</text><rect id="load' +
        i +
        '" x="12" y="-23" width="15" height="15" rx="3" fill="#ffc061" stroke="#533b16"/></g>';
    });
    $('plant').innerHTML = svg;
  }
  let paths = s.closed.length
    ? '<g transform="' +
      translate([3, 2]) +
      '"><path d="M-18-18L18 18M18-18L-18 18" stroke="#ff9078" stroke-width="7"/></g>'
    : '';
  s.robots.forEach((r, i) => {
    paths += shape([r.pos, ...r.path.slice(0, 7)], colors[i], 3.5, '8 7');
    $('unit' + i).setAttribute('transform', translate(r.pos));
    $('load' + i).setAttribute('visibility', r.loaded ? 'visible' : 'hidden');
  });
  $('routes').innerHTML = paths;
}

function records(s) {
  let heads, data;
  const badge = (k) =>
    '<span class="' +
    (k === 'completed' ? 'good' : k === 'rejected' ? 'bad' : '') +
    '">' +
    labels[k] +
    '</span>';
  if (tab === 'jobs') {
    heads = ['Emir', 'Rota', 'Öncelik', 'Robot', 'Durum', 'Algılama', ''];
    data = s.jobs
      .slice()
      .reverse()
      .map((j) => [
        '#' + j.id,
        j.source + ' → ' + j.target,
        ['Normal', 'Yüksek', 'Acil'][j.priority],
        j.robot || '—',
        badge(j.state),
        j.vision ? '%' + number(100 * j.vision.confidence) : '—',
        j.state === 'queued' ? '<button class="cancel" data-id="' + j.id + '">İptal</button>' : '',
      ]);
  } else if (tab === 'events') {
    heads = ['Saat', 'Emir', 'Robot', 'Olay'];
    data = s.events
      .slice()
      .reverse()
      .map((e) => [time(e.t * 4), e.job ? '#' + e.job : '—', e.robot || '—', badge(e.kind)]);
  } else {
    heads = ['Robot', 'Teslimat', 'Mesafe', 'Yüklü yol', 'Bekleme', 'Tüketim', 'Şarj'];
    data = s.robots.map((r) => [
      r.name,
      r.delivered,
      number(r.distance) + ' m',
      number(r.loaded_m) + ' m',
      r.waiting * 4 + ' sn',
      number(r.used) + ' Wh',
      r.charges,
    ]);
  }
  const content = data.length
    ? '<table><thead><tr>' +
      heads.map((k) => '<th>' + k + '</th>').join('') +
      '</tr></thead><tbody>' +
      data.map((row) => '<tr>' + row.map((v) => '<td>' + v + '</td>').join('') + '</tr>').join('') +
      '</tbody></table>'
    : '<div class="empty">Henüz kayıt yok.</div>';
  if ($('rows').innerHTML !== content) $('rows').innerHTML = content;
}
function paint(s) {
  current = s;
  const m = s.metrics;
  $('clock').textContent = time(m.seconds);
  $('connect').textContent = 'Bağlı';
  $('connect').style.setProperty('--dot', '#5de0bc');
  $('run').disabled = !!s.error;
  $('run').classList.toggle('pause', s.running);
  $('run').textContent = s.running ? 'Ⅱ   Duraklat' : '▶   Başlat';
  $('lane').textContent = s.closed.length ? 'Orta koridoru aç' : 'Orta koridoru kapat';
  $('status').textContent = s.running ? 'ÇALIŞIYOR' : 'BEKLEMEDE';
  $('min').textContent = m.closest_m ? 'En yakın merkezler ' + number(m.closest_m) + ' m' : '';
  $('metrics').innerHTML = [
    ['Teslimat', m.completed, 'adet'],
    ['Bekleyen', m.queued, 'emir'],
    ['Üretim hızı', m.per_hour, 'adet/sa'],
    ['Ort. teslim süresi', m.cycle_s, 'sn'],
    ['Filo kullanımı', m.utilization, '%'],
  ]
    .map(
      ([key, n, unit]) =>
        '<div class="metric">' + key + '<strong>' + number(n) + ' <small>' + unit + '</small></strong></div>',
    )
    .join('');
  $('robots').innerHTML = s.robots
    .map((r, i) => {
      const pct = Math.round((r.wh / 48) * 100),
        job = s.jobs[r.job - 1];
      return (
        '<div class="robot" style="--tint:' +
        colors[i] +
        '"><div class="line"><strong>' +
        r.name +
        '</strong><span>' +
        modes[r.mode] +
        '</span><b>%' +
        pct +
        '</b></div><div class="battery"><div style="width:' +
        pct +
        '%"></div></div><div class="line"><small>' +
        (job ? '#' + job.id + ' · ' + job.source + ' → ' + job.target : 'D' + (i + 1) + ' · Şarj yuvası') +
        '</small><small>' +
        r.delivered +
        ' teslimat</small></div></div>'
      );
    })
    .join('');
  $('summary').textContent = m.rejected + ' ret · ' + number(m.consumed_wh) + ' Wh';
  if (s.error) warn(s.error);
  map(s);
  records(s);
}
function warn(msg) {
  $('alert').textContent = msg;
  $('alert').hidden = false;
}
async function request(body) {
  if (pending) return;
  const id = ++sequence;
  if (body) {
    pending = true;
    $('alert').hidden = true;
  }
  try {
    const response = await fetch(
      body ? '/api/command' : '/api/state',
      body
        ? {
            method: 'POST',
            headers: { 'Content-Type': 'application/json', 'X-SmartDrive': 'fleet' },
            body: JSON.stringify(body),
          }
        : {},
    );
    const data = await response.json();
    if (id !== sequence) return;
    if (response.ok) paint(data);
    else warn(data.error);
  } catch {
    $('connect').textContent = 'Bağlantı yok';
    $('connect').style.removeProperty('--dot');
    $('run').disabled = true;
    if (body) warn('Komut sonucu alınamadı. Kayıtları kontrol edin.');
  } finally {
    if (body) pending = false;
  }
}
$('run').onclick = () => request({ action: current.running ? 'pause' : 'start' });
$('lane').onclick = () => request({ action: 'lane' });
$('form').onsubmit = (e) => {
  e.preventDefault();
  const body = Object.fromEntries(new FormData(e.target));
  request({ ...body, priority: Number(body.priority), action: 'submit' });
};
$('rows').onclick = (e) => {
  if (e.target.dataset.id) request({ action: 'cancel', id: Number(e.target.dataset.id) });
};
document.querySelectorAll('nav button').forEach(
  (button) =>
    (button.onclick = () => {
      document.querySelector('nav .selected').classList.remove('selected');
      button.classList.add('selected');
      tab = button.dataset.tab;
      if (current) records(current);
    }),
);
async function poll() {
  await request();
  setTimeout(poll, 260);
}
poll();
