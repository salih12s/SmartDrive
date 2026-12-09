import fs from 'node:fs';
import { chromium } from 'playwright';

const env = Object.fromEntries(fs.readFileSync('../.env', 'utf8').split(/\r?\n/)
  .filter(line => line && !line.startsWith('#')).map(line => line.split(/=(.*)/s).slice(0, 2)));
const output = '../../docs/learning/figures/v1-release';
const reportPath = '../../build/v1-release/browser-capture.json';
const report = { category: 'Edge browser, real Gazebo Mission Control final demo',
  checks: {}, error: null, passed: false };
fs.mkdirSync(output, { recursive: true });
let browser;
try {
  browser = await chromium.launch({ channel: 'msedge', headless: true, args: ['--disable-gpu'] });
  const page = await browser.newPage({ viewport: { width: 1440, height: 960 } });
  await page.goto('http://127.0.0.1:3000/', { waitUntil: 'domcontentloaded' });
  await page.locator('input[type="password"]').fill(env.MISSION_OPERATOR_KEY);
  await page.getByRole('button', { name: /Panele bağlan/ }).click();
  await page.getByRole('heading', { name: 'Canlı Operasyon' }).waitFor({ timeout: 15000 });
  await page.getByRole('tab', { name: '2D harita' }).click();
  await page.waitForFunction(async () => {
    const key = sessionStorage.getItem('smartdrive-operator-key');
    const response = await fetch('/api/state', { headers: { 'X-Api-Key': key ?? '' } });
    if (!response.ok) return false;
    const state = await response.json();
    const active = state.missions.some(m => m.state === 'NAVIGATING_TO_PICKUP' || m.state === 'NAVIGATING_TO_DROPOFF');
    const route = state.robot.routeJson ? JSON.parse(state.robot.routeJson) : [];
    return active && state.robot.backend === 'gazebo' && state.robot.x !== null && route.length > 1 && state.mapAvailable;
  }, undefined, { timeout: 90000, polling: 500 });
  await page.locator('.active-task').waitFor();
  await page.screenshot({ path: `${output}/mission-active.png`, fullPage: true });
  report.checks.active_mission = true;
  report.checks.real_map_pose_route = true;
  report.checks.gazebo_backend = (await page.locator('.backend-badge strong').innerText()) === 'GAZEBO';
} catch (error) {
  report.error = `${error.name}: ${error.message}`;
} finally {
  if (browser) await browser.close();
  report.passed = report.error === null && Object.keys(report.checks).length === 3 && Object.values(report.checks).every(Boolean);
  fs.mkdirSync('../../build/v1-release', { recursive: true });
  fs.writeFileSync(reportPath, JSON.stringify(report, null, 2));
  console.log(JSON.stringify(report));
}
if (!report.passed) process.exitCode = 1;
