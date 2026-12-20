// Live isolated acceptance. Run from mission-control/web with the V2 gateway online.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { chromium } from 'playwright';

const work = '../../build/v2';
const env = fs.readFileSync('../../build/acceptance/profiles/gazebo-v2/.env', 'utf8');
const key = env.match(/^MISSION_OPERATOR_KEY=(.+)$/m)[1];
const url = 'http://127.0.0.1:3006';
const report = { backend: 'gazebo-v2', cancelled: false, deliveries: [], passed: false };
const count = Number(process.argv[2] || 1);
assert.ok(Number.isInteger(count) && count >= 1 && count <= 10);
async function api(path = '/api/state', method = 'GET') {
  const res = await fetch(url + path, { method, headers: { 'X-Api-Key': key } });
  assert.ok(res.ok, path + ' ' + res.status);
  return res.json();
}
const initial = await api();
assert.equal(initial.backend, report.backend);
assert.equal(initial.robot.status, 'IDLE');
assert.equal(initial.robot.armed, false);
assert.equal(initial.pendingMissions, false);
const browser = await chromium.launch({ channel: process.env.CHROME_CHANNEL || 'msedge', headless: true });
let id;
try {
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  await page.goto(url);
  await page.locator('input[type=password]').fill(key);
  const click = name => page.getByRole('button', { name }).click();
  await click(/Panele bağlan/);
  await page.getByRole('heading', { name: 'İstasyonlar arası taşıma' }).waitFor();
  await page.getByText('SignalR canlı').waitFor();
  for (let i = 0; i <= count; i++) {
    if (i <= 1) await click('Robotu etkinleştir');
    await page.getByRole('button', { name: 'Devre dışı bırak' }).waitFor();
    const response = page.waitForResponse(r => r.url() === url + '/api/missions' && r.request().method() === 'POST');
    await click('Görev oluştur');
    const created = await response;
    assert.ok(created.ok());
    id = (await created.json()).id;
    assert.ok(id);
    await page.getByRole('button', { name: 'Görevi iptal et' }).waitFor();
    const seen = new Set();
    let captured = false;
    const deadline = Date.now() + 240000;
    for (;;) {
      assert.ok(Date.now() < deadline, 'delivery timeout');
      const state = await api();
      const mission = state.missions.find(m => m.id === id);
      const { phase } = JSON.parse(state.robot.diagnosticsJson || '{}');
      if (!seen.has(mission.state)) console.log(i, mission.state);
      seen.add(mission.state);
      assert.ok(!mission.state.startsWith('WAITING'));
      assert.notEqual(mission.state, 'FAILED', mission.failureReason);
      if (!i && phase === 'drive' && state.robot.x < -.1 && !report.cancelled) {
        await click('Görevi iptal et');
        report.cancelled = true;
      }
      if (!i && mission.state === 'CANCELLED') {
        assert.ok(!state.robot.armed);
        break;
      }
      if (i && mission.state === 'NAVIGATING_TO_DROPOFF' && !captured && phase === 'drive'
          && state.robot.x > .65 && state.robot.x < 1.35) {
        await page.locator('.delivery-caption strong').waitFor();
        await page.screenshot({ path: work + '/live-delivery.png' });
        captured = true;
      }
      if (mission.state === 'COMPLETED') {
        const events = state.events.filter(event => event.missionId === id).map(event => event.type);
        assert.ok(events.includes('load_verified') && events.includes('delivery_verified'));
        assert.ok(seen.has('NAVIGATING_TO_DROPOFF') && captured);
        const result = JSON.parse(fs.readFileSync(work + '/missions/' + id + '/result.json'));
        assert.ok(result.passed);
        report.deliveries.push({ duration_s: result.duration_s, error_mm: result.placement_error_mm,
          loaded_mm: result.loaded_travel_mm, marker_errors_mm: result.stations.map(s => s.position_error_mm),
          events: events.reverse() });
        break;
      }
      await page.waitForTimeout(400);
    }
    await page.getByRole('button', { name: 'Görevi iptal et' }).waitFor({ state: 'hidden' });
    id = undefined;
  }
  assert.deepEqual(errors, []);
  report.passed = report.cancelled && report.deliveries.length === count;
} finally {
  await browser.close();
  if (id) await api('/api/missions/' + id + '/cancel', 'POST').catch(() => {});
  await api('/api/robot/disarm', 'POST');
  fs.writeFileSync(work + '/delivery-live.json', JSON.stringify(report, null, 2) + '\n');
}
