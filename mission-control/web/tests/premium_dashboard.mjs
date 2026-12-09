import fs from 'node:fs';
import assert from 'node:assert/strict';
import { chromium } from 'playwright';

const acceptance = process.argv.includes('--acceptance');
const env = Object.fromEntries(fs.readFileSync(acceptance ? '../../build/acceptance/profiles/gazebo/.env' : '../.env', 'utf8').split(/\r?\n/)
  .filter(line => line && !line.startsWith('#')).map(line => line.split(/=(.*)/s).slice(0, 2)));
const base = acceptance ? 'http://127.0.0.1:3004' : 'http://127.0.0.1:3000';
const key = env.MISSION_OPERATOR_KEY;
const work = acceptance ? '../../build/acceptance/browser' :
  process.argv.includes('--record') ? '../../build/closure/gazebo-demo' : '../../build/premium-dashboard';
const figures = acceptance || process.argv.includes('--record') ? `${work}/screenshots` : '../../docs/learning/figures/v1-release/premium-dashboard';
fs.mkdirSync(figures, { recursive: true });
fs.mkdirSync(work, { recursive: true });
const report = { category: 'Real Edge, Gazebo RevF1, Nav2, Mission Control and PostgreSQL', checks: {}, observation: {}, error: null, passed: false };
const expectedChecks = [
  'cad_loaded', 'gazebo_and_map', 'desktop_1440', 'desktop_1920', 'robot_inspector', 'station_focus',
  'camera_and_quality', 'records_and_navigation', 'two_dimensional_map', 'fullscreen', 'mobile',
  'mission_created_and_armed', 'live_pose_heading_route_target', 'load_confirmation',
  'unload_confirmation', 'completed_record', 'webgl_fallback', 'cad_fallback', 'no_page_errors'
];
let browser;
let fallback;
let missionId;
let recording;
const badPages = [];
const software = process.env.SMARTDRIVE_BROWSER_SOFTWARE === '1';
const captureDir = process.argv.includes('--record') ? `${work}/frames` : undefined;

async function startRecording(page) {
  if (!captureDir) return;
  fs.mkdirSync(captureDir, { recursive: true });
  const session = await page.context().newCDPSession(page);
  const frames = [];
  session.on('Page.screencastFrame', ({ data, metadata, sessionId }) => {
    const file = `frame-${String(frames.length).padStart(5, '0')}.jpg`;
    fs.writeFileSync(`${captureDir}/${file}`, Buffer.from(data, 'base64'));
    frames.push({ file, time: metadata.timestamp });
    void session.send('Page.screencastFrameAck', { sessionId }).catch(() => {});
  });
  await session.send('Page.startScreencast', { format: 'jpeg', quality: 82, maxWidth: 1440, maxHeight: 900, everyNthFrame: 3 });
  return async () => {
    await session.send('Page.stopScreencast');
    fs.writeFileSync(`${captureDir}/frames.json`, JSON.stringify(frames, null, 2));
  };
}

async function api(path, method = 'GET') {
  const response = await fetch(base + path, { method, headers: { 'X-Api-Key': key, 'Content-Type': 'application/json' },
    ...(method === 'POST' ? { body: '{}' } : {}) });
  assert.ok(response.ok, `${path}: ${response.status}`);
  return response.json();
}

async function login(instance, width, height, track = true) {
  const page = await instance.newPage({ viewport: { width, height }, deviceScaleFactor: 1 });
  if (track) page.on('pageerror', error => badPages.push(error.message));
  await page.goto(base, { waitUntil: 'domcontentloaded' });
  await page.locator('input[type=password]').fill(key);
  await page.getByRole('button', { name: /Panele bağlan/ }).click();
  await page.getByRole('heading', { name: 'Canlı Operasyon' }).waitFor();
  return page;
}

async function until(fn, ms = 25000) {
  const deadline = Date.now() + ms;
  do {
    const result = await fn();
    if (result) return result;
    await new Promise(resolve => setTimeout(resolve, 300));
  } while (Date.now() < deadline);
  throw new Error('Timed out waiting for dashboard or mission state');
}
const scene = page => page.locator('[data-testid=factory-3d]');
const fit = page => page.evaluate(() => document.documentElement.scrollHeight <= innerHeight + 1 &&
  document.documentElement.scrollWidth <= innerWidth + 1);
const sizeReady = page => page.waitForFunction(() => {
  const viewport = document.querySelector('.scene-frame')?.getBoundingClientRect();
  const canvas = document.querySelector('[data-testid=factory-3d] canvas')?.getBoundingClientRect();
  return viewport && canvas && Math.abs(viewport.width - canvas.width) < 2 &&
    Math.abs(viewport.height - canvas.height) < 2;
});

try {
  const initial = await until(async () => {
    const snap = await api('/api/state');
    return snap.robot.status === 'IDLE' && snap.robot.backend === 'gazebo' && snap.mapAvailable ? snap : null;
  }, 60000);
  const terminal = ['COMPLETED', 'FAILED', 'CANCELLED'];
  assert.ok(initial.missions.every(mission => terminal.includes(mission.state)), 'Use a test database with an empty queue');
  const oldIds = new Set(initial.missions.map(mission => mission.id));
  browser = await chromium.launch({ channel: 'msedge', headless: true,
    args: software ? ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'] : [] });
  const desktop = await login(browser, 1440, 900);
  await desktop.locator('[data-robot-model=cad] canvas').waitFor({ timeout: 40000 });
  report.checks.cad_loaded = true;
  report.observation.webglRenderer = await desktop.evaluate(() => {
    const context = document.querySelector('[data-testid=factory-3d] canvas')?.getContext('webgl2');
    const ext = context?.getExtension('WEBGL_debug_renderer_info');
    return ext ? context.getParameter(ext.UNMASKED_RENDERER_WEBGL) : null;
  });
  report.checks.gazebo_and_map = await until(async () => await scene(desktop).getAttribute('data-map-available') === 'true' &&
    await scene(desktop).getAttribute('data-factory-backend') === 'gazebo');
  report.checks.desktop_1440 = await fit(desktop);
  const canvasBounds = await desktop.locator('[data-testid=factory-3d] canvas').boundingBox();
  await desktop.mouse.move(canvasBounds.x + 150, canvasBounds.y + 110);
  await desktop.mouse.down();
  const cadence = desktop.evaluate(() => new Promise(resolve => {
    const start = performance.now();
    let frames = 0;
    function next(now) {
      frames++;
      if (now - start < 1000) requestAnimationFrame(next);
      else resolve({ frames, durationMs: now - start, callbacksPerSecond: frames * 1000 / (now - start) });
    }
    requestAnimationFrame(next);
  }));
  await desktop.mouse.move(canvasBounds.x + 390, canvasBounds.y + 95, { steps: 48 });
  await desktop.mouse.up();
  report.observation.orbitBrowserFrameCadence = await cadence;
  await desktop.getByRole('button', { name: 'Kamerayı sıfırla' }).click();

  await desktop.locator('.robot-label').click();
  await desktop.getByRole('heading', { name: 'Robot telemetrisi' }).waitFor();
  report.checks.robot_inspector = true;
  await desktop.getByRole('button', { name: 'Robot takibi' }).click();
  await desktop.screenshot({ path: `${figures}/robot-closeup.png` });
  await desktop.getByLabel('İstasyona odaklan').selectOption('pickup-west');
  report.checks.station_focus = await desktop.getByLabel('İstasyona odaklan').inputValue() === 'pickup-west';
  await desktop.getByRole('button', { name: 'Üstten' }).click();
  await desktop.getByRole('button', { name: 'Serbest' }).click();
  const previousQuality = await desktop.locator('.quality-button').innerText();
  await desktop.locator('.quality-button').click();
  report.checks.camera_and_quality = await desktop.getByRole('button', { name: 'Serbest' }).getAttribute('aria-pressed') === 'true' &&
    previousQuality !== await desktop.locator('.quality-button').innerText();
  await desktop.locator('.quality-button').click();
  await desktop.getByRole('button', { name: 'Kamerayı sıfırla' }).click();

  await desktop.getByRole('button', { name: 'Menüyü daralt' }).click();
  await desktop.getByRole('button', { name: 'Menüyü genişlet' }).click();
  await desktop.getByRole('tab', { name: 'Olaylar' }).click();
  await desktop.getByRole('columnheader', { name: 'Olay', exact: true }).waitFor();
  await desktop.getByRole('button', { name: 'Kayıtları daralt' }).click();
  await desktop.getByRole('tab', { name: /Kuyruk/ }).click();
  report.checks.records_and_navigation = await desktop.getByRole('columnheader', { name: 'Öncelik' }).isVisible();

  await desktop.getByRole('tab', { name: '2D harita' }).click();
  await desktop.locator('.map-canvas').waitFor();
  report.checks.two_dimensional_map = true;
  await desktop.getByRole('tab', { name: '3D sahne' }).click();
  await desktop.locator('[data-robot-model=cad] canvas').waitFor();
  await desktop.getByRole('tab', { name: 'Görev', exact: true }).click();
  if (!initial.robot.armed) await desktop.getByRole('button', { name: 'Robotu etkinleştir' }).click();
  await desktop.getByRole('button', { name: 'Devre dışı bırak' }).waitFor();

  // Capture the wide and mobile layouts before dispatch. During the next
  // steps the desktop actively observes the live job instead of using fixtures.
  await desktop.setViewportSize({ width: 1920, height: 1080 });
  await sizeReady(desktop);
  report.checks.desktop_1920 = await fit(desktop);
  await desktop.getByRole('tab', { name: /^Geçmiş/ }).click();
  await desktop.screenshot({ path: `${figures}/desktop-1920.png` });
  await desktop.setViewportSize({ width: 1440, height: 900 });
  const mobile = await login(browser, 390, 844);
  await mobile.locator('.map-canvas').waitFor();
  report.checks.mobile = await mobile.getByRole('tab', { name: '2D harita' }).getAttribute('aria-selected') === 'true' &&
    await mobile.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1);
  await mobile.screenshot({ path: `${figures}/mobile.png`, fullPage: true });
  await mobile.close();

  recording = await startRecording(desktop);
  if (recording) {
    await desktop.locator('.robot-label').click();
    await desktop.getByRole('button', { name: 'Robot takibi' }).click();
    await desktop.waitForTimeout(2200);
    await desktop.getByRole('button', { name: 'Kamerayı sıfırla' }).click();
    await desktop.getByRole('tab', { name: 'Görev', exact: true }).click();
  }
  const start = Date.now();
  await desktop.getByRole('button', { name: 'Görev oluştur' }).click();
  missionId = await until(async () => (await api('/api/state')).missions.find(mission => !oldIds.has(mission.id))?.id);
  report.observation.missionId = missionId;
  report.checks.mission_created_and_armed = (await api('/api/state')).robot.armed;
  const sample = await until(async () => {
    const live = await api('/api/state');
    const mission = live.missions.find(mission => mission.id === missionId);
    if (mission?.state === 'FAILED') throw new Error(mission.failureReason);
    if (mission?.state !== 'NAVIGATING_TO_PICKUP') return null;
    const rendered = await scene(desktop).evaluate(node => ({ ...node.dataset }));
    const plan = JSON.parse(live.robot.routeJson || '[]');
    const destination = live.stations.find(station => station.id === mission.pickupStationId);
    const endpoint = plan.at(-1);
    const goalError = endpoint ? Math.hypot(endpoint[0] - destination.x, endpoint[1] - destination.y) : Infinity;
    const distance = Math.hypot(Number(rendered.robotX) - live.robot.x, Number(rendered.robotY) - live.robot.y);
    const delta = Number(rendered.robotYaw) - live.robot.yaw;
    const yaw = Math.abs(Math.atan2(Math.sin(delta), Math.cos(delta)));
    if (rendered.robotModel !== 'cad' || plan.length < 20 || plan.length !== Number(rendered.routeCount) ||
        rendered.targetId !== mission.pickupStationId || distance >= 0.15 || yaw >= 0.25 || goalError > 0.25) return null;
    return { routePoints: plan.length, routeEndpointErrorM: goalError, poseErrorM: distance, yawErrorRad: yaw,
      pose: [live.robot.x, live.robot.y, live.robot.yaw] };
  }, 40000);
  Object.assign(report.observation, sample);
  report.checks.live_pose_heading_route_target = true;
  await desktop.screenshot({ path: `${figures}/desktop-1440.png` });
  await desktop.getByRole('button', { name: 'Tam ekran', exact: true }).click();
  await desktop.locator('.visual-card.is-full').waitFor();
  await sizeReady(desktop);
  report.checks.fullscreen = await desktop.locator('.scene-frame').evaluate(node => node.getBoundingClientRect().width >= innerWidth - 2);
  await desktop.screenshot({ path: `${figures}/factory-fullscreen.png` });
  await desktop.getByRole('button', { name: 'Tam ekrandan çık' }).click();
  const waitMission = expected => until(async () => {
    const mission = (await api('/api/state')).missions.find(item => item.id === missionId);
    if (mission?.state === 'FAILED' || mission?.state === 'CANCELLED') throw new Error(mission.failureReason || mission.state);
    return mission?.state === expected ? mission : null;
  }, 100000);
  await waitMission('WAITING_FOR_LOAD');
  if (recording) await desktop.waitForTimeout(1200);
  await desktop.getByRole('button', { name: 'Yüklemeyi onayla' }).click();
  await waitMission('WAITING_FOR_UNLOAD');
  if (recording) await desktop.waitForTimeout(1200);
  report.checks.load_confirmation = true;
  await desktop.getByRole('button', { name: 'Boşaltmayı onayla' }).click();
  const completed = await waitMission('COMPLETED');
  report.checks.unload_confirmation = true;
  report.observation.wallSeconds = (Date.now() - start) / 1000;
  report.observation.completedAt = completed.completedAt;
  await desktop.getByRole('tab', { name: /^Geçmiş/ }).click();
  const row = desktop.getByRole('row').filter({ hasText: missionId.slice(0, 8).toUpperCase() });
  await row.getByText('Tamamlandı', { exact: true }).waitFor();
  if (recording) {
    await desktop.waitForTimeout(1800);
    await recording();
    recording = undefined;
  }
  report.checks.completed_record = Boolean(completed.completedAt);
  await desktop.getByRole('button', { name: 'Devre dışı bırak' }).click();

  fallback = await chromium.launch({ channel: 'msedge', headless: true, args: ['--disable-webgl'] });
  const noWebgl = await login(fallback, 1440, 900, false);
  await noWebgl.getByRole('status').filter({ hasText: 'WebGL2' }).waitFor();
  await noWebgl.locator('.map-canvas').waitFor();
  report.checks.webgl_fallback = await noWebgl.getByRole('tab', { name: '2D harita' }).getAttribute('aria-selected') === 'true';
  const missingModel = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  await missingModel.route('**/models/revf1.glb', route => route.abort());
  await missingModel.goto(base, { waitUntil: 'domcontentloaded' });
  await missingModel.locator('input[type=password]').fill(key);
  await missingModel.getByRole('button', { name: /Panele bağlan/ }).click();
  await missingModel.locator('[data-robot-model=fallback] canvas').waitFor({ timeout: 20000 });
  report.checks.cad_fallback = await missingModel.getByText('CAD yüklenemedi · Yedek model', { exact: true }).isVisible();
  report.checks.no_page_errors = badPages.length === 0;
} catch (error) {
  report.error = `${error.name}: ${error.message}`;
  if (missionId) await api(`/api/missions/${missionId}/cancel`, 'POST').catch(() => {});
} finally {
  if (recording) await recording().catch(() => {});
  if (badPages.length) report.pageErrors = badPages;
  if (browser) await browser.close();
  if (fallback) await fallback.close();
  report.passed = report.error === null && expectedChecks.every(check => report.checks[check] === true);
  fs.writeFileSync(`${work}/browser-report.json`, JSON.stringify(report, null, 2) + '\n');
  console.log(JSON.stringify(report));
}
if (!report.passed) process.exitCode = 1;
