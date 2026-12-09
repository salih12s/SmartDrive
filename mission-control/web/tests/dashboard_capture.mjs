import fs from 'node:fs';
import { chromium } from 'playwright';

const env = Object.fromEntries(fs.readFileSync('../.env', 'utf8').split(/\r?\n/)
  .filter(line => line && !line.startsWith('#')).map(line => line.split(/=(.*)/s).slice(0, 2)));
const report = { category: 'Real Edge browser + live Mission Control API/ROS telemetry',
  checks: {}, error: null, passed: false };
const output = '../../docs/learning/figures/mission-control';
fs.mkdirSync(output, { recursive: true });
let browser;
try {
  browser = await chromium.launch({
    channel: 'msedge',
    headless: true, args: ['--disable-gpu']
  });
  const page = await browser.newPage({ viewport: { width: 1440, height: 960 }, deviceScaleFactor: 1 });
  await page.goto('http://127.0.0.1:3000/', { waitUntil: 'domcontentloaded' });
  await page.locator('input[type="password"]').fill(env.MISSION_OPERATOR_KEY);
  await page.getByRole('button', { name: /Panele bağlan/ }).click();
  await page.getByRole('heading', { name: 'Canlı Operasyon' }).waitFor({ timeout: 15000 });
  await page.getByRole('tab', { name: '2D harita' }).click();
  await page.locator('.map-canvas').waitFor({ timeout: 15000 });
  report.checks.authenticated_dashboard = true;
  report.checks.live_ros_map = await page.locator('.map-canvas').count() === 1;
  report.checks.real_backend_label = (await page.locator('.backend-badge strong').innerText()) === 'GAZEBO';
  await page.screenshot({ path: `${output}/dashboard-desktop.png`, fullPage: true });
  await page.setViewportSize({ width: 390, height: 844 });
  await page.screenshot({ path: `${output}/dashboard-mobile.png`, fullPage: true });
  report.checks.responsive_capture = true;
} catch (error) {
  report.error = `${error.name}: ${error.message}`;
} finally {
  if (browser) await browser.close();
  report.passed = report.error === null && Object.keys(report.checks).length === 4 &&
    Object.values(report.checks).every(Boolean);
  fs.mkdirSync('../../build/mission-control', { recursive: true });
  fs.writeFileSync('../../build/mission-control/dashboard-browser.json', JSON.stringify(report, null, 2));
  console.log(JSON.stringify(report));
}
if (!report.passed) process.exitCode = 1;
