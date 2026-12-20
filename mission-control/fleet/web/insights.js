'use strict';
const formatValue = (n, precision = 1) =>
  n == null ? '—' : n.toLocaleString('tr-TR', { maximumFractionDigits: precision });
const minutes = (seconds) => Math.floor(seconds / 60) + ' dk ' + (seconds % 60) + ' sn';
function setupInsights(send, getState) {
  function navigate() {
    const active = location.hash === '#analiz';
    $('analysis').hidden = !active;
    $('operations').hidden = active;
    document.querySelector('h1').textContent = active ? 'Analiz ve bakım' : 'Üretim merkezi';
    $('switch').textContent = active ? '← Üretim merkezi' : 'Analiz ve bakım →';
    $('switch').href = active ? '#saha' : '#analiz';
    if (active && getState()) showInsights(getState());
  }
  window.addEventListener('hashchange', navigate);
  navigate();
  for (const name of ['eco', 'predictive', 'demand']) {
    $(name).onchange = (e) =>
      send({ action: name === 'demand' ? 'automatic' : name, enabled: e.target.checked });
  }
  $('advance').onclick = async () => {
    $('advance').disabled = true;
    await send({ action: 'advance' });
    $('advance').disabled = !!getState()?.running;
  };
  $('machines').onclick = (e) => {
    const line = e.target.dataset.machine;
    if (line) send({ action: 'service', line });
  };
}

function demandChart(s) {
  const a = s.insights;
  const rows = a.history;
  const peak = Math.max(2, ...rows.map((r) => Math.max(r.values[0], r.estimate ?? 0)));
  const max = Math.ceil(peak / 2) * 2;
  const y = (n) => 142 - (123 * n) / max;
  const width = 632 / Math.max(rows.length, 6);
  const x = (i) => 40 + width * (i + 0.5);
  const end = s.clock - (300 - a.window_left_s);
  let svg = '';
  for (const v of [0, max / 2, max]) {
    svg += `<path d="M40 ${y(v)}H672" stroke="#2c3c50"/><text x="18" y="${y(v) + 4}">${v}</text>`;
  }
  let points = [];
  rows.forEach((r, i) => {
    const stamp = time(end - 300 * (rows.length - i - 1)).slice(0, 5);
    const value = r.values[0];
    svg += `<rect x="${x(i) - 13}" y="${y(value)}" width="26" height="${142 - y(value)}" rx="4" fill="#6098ef"><title>${stamp} · ${value} sipariş</title></rect><text x="${x(i)}" y="164">${stamp}</text>`;
    if (r.estimate !== null) points.push([x(i), y(r.estimate), r.estimate]);
  });
  if (points.length)
    svg +=
      `<polyline points="${points.map(([u, v]) => u + ',' + v).join(' ')}" fill="none" stroke="#60e3bd" stroke-width="2.5"/>` +
      points
        .map(
          ([u, v, n]) =>
            `<circle cx="${u}" cy="${v}" r="4" fill="#60e3bd" stroke="#0b111a"><title>${formatValue(n, 2)}</title></circle>`,
        )
        .join('');
  if (!rows.length) svg += '<text x="350" y="100">İlk 5 dakikanın tamamlanması bekleniyor</text>';
  $('chart').innerHTML = svg;
  $('accuracy').textContent = a.mae == null ? '' : 'Ort. mutlak hata · ' + formatValue(a.mae, 3) + ' sipariş';
  $('forecast').innerHTML = a.forecast
    ? `<span>${time(end).slice(0, 5)} – ${time(end + 300).slice(0, 5)} &nbsp; <b>${formatValue(a.forecast[0], 2)} sipariş</b></span><span>${names.map((k, i) => k + ' · ' + formatValue(a.forecast[i + 1])).join(' &nbsp; ')} adet</span>`
    : 'İlk tahmin için ' + minutes(a.warmup_s) + ' veri gerekiyor.';
}

function showInsights(s) {
  const a = s.insights;
  $('eco').checked = s.eco;
  $('predictive').checked = s.predictive;
  $('demand').checked = s.automatic;
  $('advance').disabled = s.running;
  $('skip-hint').textContent = s.running
    ? 'İlerletmek için duraklat'
    : 'Simülasyon süresi · ' + time(a.elapsed_s);
  const m = Object.values(a.machines);
  const down = m.reduce((n, v) => n + v.lost_s, 0);
  const repairs = m.reduce((n, v) => n + v.failures, 0);
  $('indicators').innerHTML = [
    ['Üretim hızı', a.per_hour, 'adet/sa'],
    ['Filo tüketimi', a.energy_wh, 'Wh'],
    ['Ürün başına', a.per_unit_wh, 'Wh'],
    ['Toplam hat duruşu', down / 60, 'dk'],
    ['Aşınma arızası', repairs, 'adet'],
  ]
    .map(
      ([k, v, unit]) =>
        `<div class="metric">${k}<strong>${formatValue(v, 2)} <small>${unit}</small></strong></div>`,
    )
    .join('');
  demandChart(s);
  $('strategy').textContent = s.eco ? 'Enerji önceliği' : 'Süre önceliği';
  $('energy').innerHTML = s.robots
    .map((r, i) => {
      const pct = Math.round((r.wh / 48) * 100);
      return `<div><div class="line"><strong style="color:${colors[i]}">${r.name}</strong><small>${a.robots[i].delivered} teslimat</small><b>${formatValue(a.robots[i].used, 2)} Wh</b></div>
    <div class="cell"><div style="width:${pct}%;background:${colors[i]}"></div></div>
    <div class="line"><small>Batarya %${pct}</small><small>${a.robots[i].charges} şarj</small></div></div>`;
    })
    .join('');
  if (!$('machines').children.length) {
    $('machines').innerHTML = names
      .map(
        (k) =>
          `<section class="panel"><div class="bar"><h2>${k} hattı</h2><b id="health${k}"></b></div><div id="stats${k}" class="measure"></div><button data-machine="${k}">Bakım başlat · 24 sn</button></section>`,
      )
      .join('');
  }
  for (const k of names) {
    const machine = a.machines[k],
      l = s.lines[k];
    const label = $('health' + k);
    label.className = machine.stop || l.fault || machine.warning ? 'warn' : 'good';
    label.textContent = l.fault
      ? 'Arıza'
      : machine.stop
        ? (machine.stop === 'service' ? 'Bakım' : 'Onarım') + ' · ' + machine.remaining_s + ' sn'
        : machine.warning
          ? 'Bakım yaklaşıyor'
          : machine.life_s == null
            ? 'Ölçüm bekleniyor'
            : 'Normal';
    const samples = machine.samples;
    const remaining = machine.life_s == null ? '—' : minutes(machine.life_s);
    const recent = samples.at(-1);
    const spark = samples.length
      ? `<svg viewBox="0 0 180 40" aria-label="Titreşim geçmişi"><path d="M0 4H180" stroke="#fb987e" opacity=".7" stroke-dasharray="4 4"/><polyline points="${samples.map((n, i) => [i * 11 + 5, 40 - n * 8].join(',')).join(' ')}" fill="none" stroke="#60e3bd" stroke-width="2"/></svg>`
      : '';
    $('stats' + k).innerHTML =
      `<div class="signal"><div><small>Titreşim</small><strong>${formatValue(recent, 2)} <small>mm/s</small></strong></div>${spark}</div>` +
      [
        ['Tahmini kalan süre', remaining],
        ['Aktif işlem', machine.working_pct == null ? '—' : '%' + formatValue(machine.working_pct)],
        [
          'Duruş / raf bekleme',
          formatValue(machine.lost_s / 60) + ' / ' + formatValue(machine.blocked_s / 60) + ' dk',
        ],
        ['Bakım / aşınma arızası', machine.services + ' / ' + machine.failures],
      ]
        .map(([name, val]) => `<div class="line"><span>${name}</span><b>${val}</b></div>`)
        .join('');
    document.querySelector('[data-machine="' + k + '"]').disabled = !!(machine.stop || l.fault);
  }
}
