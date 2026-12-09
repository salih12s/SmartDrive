import fs from 'node:fs';
import { chromium } from 'playwright';

const env = Object.fromEntries(fs.readFileSync('../.env', 'utf8').split(/\r?\n/)
  .filter(line => line && !line.startsWith('#')).map(line => line.split(/=(.*)/s).slice(0, 2)));
const output = '../../docs/learning/figures/v1-release';
const resultPath = '../../build/visual-polish/live-browser-report.json';
const report = { category: 'Real Gazebo + Mission Control 3D browser observation', checks: {}, error: null, passed: false };
fs.mkdirSync(output, { recursive: true });
let browser;
async function login(page) {
  await page.goto('http://127.0.0.1:3000/', { waitUntil: 'domcontentloaded' });
  await page.locator('input[type="password"]').fill(env.MISSION_OPERATOR_KEY);
  await page.getByRole('button', { name: /Panele bağlan/ }).click();
  await page.getByRole('heading', { name: 'Canlı Operasyon' }).waitFor({ timeout: 20000 });
}
try {
  browser = await chromium.launch({ channel: 'msedge', headless: true, args: ['--use-angle=swiftshader'] });
  const desktop = await browser.newPage({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
  const errors = [];
  desktop.on('pageerror', error => errors.push(error.message));
  await login(desktop);
  await desktop.locator('[data-testid="factory-3d"] canvas').waitFor({ timeout: 30000 });
  let live;
  const deadline = Date.now() + 120000;
  while (Date.now() < deadline) {
    const sample = await desktop.evaluate(async () => {
      const key = sessionStorage.getItem('smartdrive-operator-key');
      const response = await fetch('/api/state', { headers: { 'X-Api-Key': key ?? '' } });
      if (!response.ok) return null;
      const state = await response.json();
      const active = state.missions.find(m => ['NAVIGATING_TO_PICKUP', 'NAVIGATING_TO_DROPOFF'].includes(m.state));
      const scene = document.querySelector('[data-testid="factory-3d"]');
      if (!(active && scene && state.robot.backend === 'gazebo' && state.mapAvailable &&
        Number(scene.getAttribute('data-route-count')) > 20 && scene.getAttribute('data-map-available') === 'true')) return null;
      return { state, active, scene: Object.fromEntries(['robot-x', 'robot-y', 'robot-yaw', 'target-id', 'route-count', 'station-count', 'map-available']
        .map(name => [name, scene.getAttribute(`data-${name}`)])) };
    });
    if (sample) {
      const poseError = Math.hypot(Number(sample.scene['robot-x']) - sample.state.robot.x,
        Number(sample.scene['robot-y']) - sample.state.robot.y);
      const headingError = Math.atan2(Math.sin(Number(sample.scene['robot-yaw']) - sample.state.robot.yaw),
        Math.cos(Number(sample.scene['robot-yaw']) - sample.state.robot.yaw));
      if (poseError < 0.15 && Math.abs(headingError) < 0.25) { live = sample; break; }
    }
    await desktop.waitForTimeout(350);
  }
  if (!live) throw new Error('Timed out waiting for an active Gazebo mission with synchronized 3D pose and route');
  const xyError = Math.hypot(Number(live.scene['robot-x']) - live.state.robot.x,
    Number(live.scene['robot-y']) - live.state.robot.y);
  const yawError = Math.atan2(Math.sin(Number(live.scene['robot-yaw']) - live.state.robot.yaw),
    Math.cos(Number(live.scene['robot-yaw']) - live.state.robot.yaw));
  const expectedTarget = live.active.state === 'NAVIGATING_TO_PICKUP'
    ? live.active.pickupStationId : live.active.dropoffStationId;
  report.observation = { missionId: live.active.id, missionState: live.active.state,
    robotX: live.state.robot.x, robotY: live.state.robot.y, robotYaw: live.state.robot.yaw,
    sceneX: Number(live.scene['robot-x']), sceneY: Number(live.scene['robot-y']),
    sceneYaw: Number(live.scene['robot-yaw']), xyErrorM: xyError, yawErrorRad: yawError,
    routePoints: Number(live.scene['route-count']), stations: Number(live.scene['station-count']) };
  report.checks.live_pose = xyError < 0.15;
  report.checks.live_heading = Math.abs(yawError) < 0.25;
  report.checks.nav2_route = Number(live.scene['route-count']) > 20;
  report.checks.active_target = live.scene['target-id'] === expectedTarget;
  report.checks.station_locations_from_api = Number(live.scene['station-count']) === live.state.stations.length &&
    live.state.stations.length >= 4;
  report.checks.map_and_gazebo = live.scene['map-available'] === 'true' && live.state.robot.backend === 'gazebo';
  report.checks.task_state = Boolean(await desktop.locator('.active-task').count());
  await desktop.screenshot({ path: `${output}/mission-3d-desktop.png`, fullPage: true });
  await desktop.getByRole('tab', { name: '2D harita' }).click();
  await desktop.locator('.map-canvas').waitFor({ timeout: 10000 });
  await desktop.screenshot({ path: `${output}/mission-2d-desktop.png`, fullPage: true });
  report.checks.two_dimensional_map = true;
  const mobile = await browser.newPage({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 1, isMobile: true });
  await login(mobile);
  await mobile.locator('.map-canvas').waitFor({ timeout: 15000 });
  await mobile.screenshot({ path: `${output}/mission-mobile.png`, fullPage: true });
  report.checks.mobile_responsive = await mobile.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 2);
  report.checks.no_browser_error = errors.length === 0;
  if (errors.length) report.pageErrors = errors;
} catch (error) {
  report.error = `${error.name}: ${error.message}`;
} finally {
  if (browser) await browser.close();
  report.passed = report.error === null && Object.keys(report.checks).length === 10 && Object.values(report.checks).every(Boolean);
  fs.writeFileSync(resultPath, JSON.stringify(report, null, 2) + '\n');
  console.log(JSON.stringify(report));
}
if (!report.passed) process.exitCode = 1;
