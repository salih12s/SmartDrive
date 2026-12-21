import { viewer } from './hall-view.js';
const $ = (id) => document.getElementById(id);
const time = (s) => new Date(s * 1000).toISOString().slice(11, 19);
const labels = {
  idle: 'Hazır',
  pickup: 'Alıma gidiyor',
  delivery: 'Taşıyor',
  return: 'Dönüyor',
  charging: 'Şarjda',
};
let state,
  view,
  line = 'X',
  robot = 'AMR-01',
  tags = true,
  busy = false,
  seq = 0;
const api = '/api/hall';
async function request(path, options) {
  const res = await fetch(path, { ...options, signal: AbortSignal.timeout(7000) });
  if (!res.ok) throw new Error((await res.json()).error || 'Sunucu hatası');
  const data = await res.json();
  if (data.error) throw new Error(data.error);
  return data;
}
function focus() {
  view.focus(line, robot, $('camera').value, tags);
  const mode = $('camera').value;
  $('hint').textContent =
    mode === 'view'
      ? 'Sürükle ve döndür　 /　Tekerlek ile yaklaş　 /　Görev için hat seç'
      : ['follow', 'driver', 'detail'].includes(mode)
        ? robot + '  ·  ' + labels[state.robots.find((r) => r.name === robot).mode]
        : state.lines[line].source + ' → ' + line + '   /   Hat kamerası';
}
function select(key) {
  if (key.startsWith('AMR')) robot = key;
  else line = key;
  paint();
  focus();
}
function button(parent, id, action) {
  const b = document.createElement('button');
  b.id = id;
  b.onclick = action;
  $(parent).append(b);
  return b;
}
function paint() {
  const l = state.lines[line];
  $('run').textContent = state.running ? 'Ⅱ  Duraklat' : '▶  Başlat';
  $('status').textContent = state.running ? 'Çalışıyor' : 'Duraklatıldı';
  $('status').classList.toggle('live', state.running);
  $('clock').textContent = time(state.clock);
  $('pending').textContent = state.pending;
  $('shipped').textContent = Object.values(state.lines).reduce((a, b) => a + b.shipped, 0);
  $('active').textContent = state.robots.filter((r) => r.order).length + ' / 6';
  for (const [key, v] of Object.entries(state.lines)) {
    const b = $(key);
    b.classList.toggle('off', v.fault || v.maintenance);
    b.setAttribute('aria-pressed', key === line);
  }
  $('stock').textContent = l.fault
    ? 'Hat arızalı'
    : l.maintenance
      ? 'Bakımda'
      : 'Stok ' + l.stock + '/8　Bant ' + l.belt.filter(Boolean).length + '/3　Raf ' + l.rack + '/4';
  $('fault').textContent = l.fault ? 'Onar' : 'Arıza ver';
  $('automatic').checked = state.automatic;
  $('logistics').checked = state.logistics;
  $('manual').hidden = state.logistics;
  $('ship').disabled = !l.rack;
  $('supply').disabled = l.stock === 8;
  for (const r of state.robots) {
    const b = $(r.name);
    b.setAttribute('aria-pressed', r.name === robot);
    b.querySelector('span').textContent = '%' + r.battery;
    b.querySelector('small').textContent =
      labels[r.mode] + (r.order ? ' · ' + r.target + ' #' + r.order : '');
  }
  const m = state.manual;
  $('receipt').textContent = m
    ? 'Son görev #' +
      m.id +
      ' · Hat ' +
      m.line +
      ' · ' +
      m.done +
      '/' +
      m.qty +
      (m.finished ? ' tamamlandı' : state.running ? ' üretildi' : ' · Bekliyor')
    : '';
  $('events').replaceChildren(
    ...state.events
      .slice()
      .reverse()
      .map(([tick, message]) => {
        const el = document.createElement('div'),
          stamp = document.createElement('span');
        el.className = 'event';
        stamp.textContent = time(state.clock - 4 * (state.tick - tick));
        el.append(stamp, message);
        return el;
      }),
  );
}
function accept(data) {
  const changed = !state || state.tick !== data.tick;
  state = data;
  paint();
  view.update(state);
  if (changed) focus();
  $('run').disabled = false;
}
async function command(action, fields = {}) {
  if (busy) return;
  busy = true;
  seq++;
  const buttons = document.querySelectorAll('#order button,#fault,#run,#automatic,#logistics,#ship,#supply');
  buttons.forEach((el) => {
    el.disabled = true;
  });
  try {
    const next = await request(api, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-SmartDrive': 'fleet' },
      body: JSON.stringify({ action, ...fields }),
    });
    accept(next);
    $('notice').textContent =
      action === 'order' && !next.running ? 'Kuyruğa eklendi. Başlat ile çalıştır.' : '';
  } catch (e) {
    $('notice').textContent = e.message;
    paint();
  } finally {
    busy = false;
    buttons.forEach((el) => {
      el.disabled = false;
    });
    paint();
  }
}
async function main() {
  const layout = await request('/api/layout');
  view = await viewer(layout, select);
  const initial = await request(api);
  for (const [key, v] of Object.entries(initial.lines)) {
    const b = button('lines', key, () => select(key));
    b.textContent = v.source + ' → ' + key;
    b.className = 'line';
  }
  for (const r of initial.robots) {
    const b = button('fleet', r.name, () => select(r.name));
    b.append(document.createElement('span'), r.name, document.createElement('small'));
  }
  $('run').onclick = () => command(state.running ? 'pause' : 'start');
  $('order').onsubmit = (e) => {
    e.preventDefault();
    command('order', { line, qty: +$('qty').value, priority: +$('priority').value });
  };
  $('fault').onclick = () => command(state.lines[line].fault ? 'repair' : 'fault', { line });
  for (const id of ['automatic', 'logistics']) $(id).onchange = () => command(id, { enabled: $(id).checked });
  for (const id of ['ship', 'supply']) $(id).onclick = () => command(id, { line });
  $('camera').onchange = focus;
  $('home').onclick = () => {
    $('camera').value = 'view';
    view.home();
    focus();
  };
  $('labels').onclick = () => {
    tags = !tags;
    $('labels').setAttribute('aria-pressed', tags);
    focus();
  };
  if (location.hash === '#ssdrive') $('camera').value = 'detail';
  accept(initial);
  $('loading').hidden = true;
  async function poll() {
    const id = seq;
    if (!busy)
      try {
        const next = await request(api);
        if (seq === id) {
          if (next.tick !== state.tick || JSON.stringify(next) !== JSON.stringify(state)) accept(next);
          $('loading').hidden = true;
        }
      } catch (e) {
        $('loading').hidden = false;
        $('loading').textContent = 'Bağlantı kesildi · ' + e.message;
      }
    setTimeout(poll, Math.max(45, Math.min(layout.interval * 170, 160)));
  }
  poll();
}
main().catch((e) => {
  console.error(e);
  $('loading').textContent = 'Sahne açılamadı · ' + e.message;
});
