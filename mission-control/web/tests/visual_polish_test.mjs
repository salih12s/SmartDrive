import fs from 'node:fs';
import { chromium } from 'playwright';

const env = Object.fromEntries(fs.readFileSync('../.env', 'utf8').split(/\r?\n/)
  .filter(line => line && !line.startsWith('#')).map(line => line.split(/=(.*)/s).slice(0, 2)));
const report = { category: 'Real Edge browser UI / 3D / 2D / mobile / WebGL fallback', checks: {}, error: null, passed: false };
const dir = '../../build/visual-polish';
fs.mkdirSync(dir, { recursive: true });
let browser;
let fallbackBrowser;
async function login(page) {
  await page.goto('http://127.0.0.1:3000/', { waitUntil: 'domcontentloaded' });
  await page.locator('input[type="password"]').fill(env.MISSION_OPERATOR_KEY);
  await page.getByRole('button', { name: /Panele bağlan/ }).click();
  await page.getByRole('heading', { name: 'Canlı Operasyon' }).waitFor({ timeout: 20000 });
}
try {
  browser = await chromium.launch({ channel: 'msedge', headless: true, args: ['--use-angle=swiftshader'] });
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  await login(page);
  await page.locator('[data-testid="factory-3d"] canvas').waitFor({ timeout: 30000 });
  await page.waitForFunction(() => Number(document.querySelector('[data-testid="factory-3d"]')?.getAttribute('data-station-count')) >= 4,
    undefined, { timeout: 15000 });
  report.checks.desktop_3d_default = await page.getByRole('tab', { name: '3D sahne' }).getAttribute('aria-selected') === 'true';
  report.checks.scene_has_stations = Number(await page.locator('[data-testid="factory-3d"]').getAttribute('data-station-count')) >= 4;
  report.checks.camera_controls = await page.getByRole('button', { name: 'Üstten' }).isEnabled() &&
    await page.getByRole('button', { name: 'Robot takibi' }).count() === 1;
  await page.getByRole('button', { name: 'Üstten' }).click();
  const qualityBefore = await page.locator('.quality-button').innerText();
  await page.locator('.quality-button').click();
  report.checks.low_quality_mode = (await page.locator('.quality-button').innerText()) !== qualityBefore;
  await page.getByRole('tab', { name: '2D harita' }).click();
  await page.locator('.map-wrap').waitFor();
  report.checks.two_dimensional_toggle = await page.getByRole('tab', { name: '2D harita' }).getAttribute('aria-selected') === 'true';
  await page.getByRole('tab', { name: '3D sahne' }).click();
  await page.locator('[data-testid="factory-3d"] canvas').waitFor({ timeout: 30000 });
  report.checks.return_to_3d = true;
  report.checks.no_runtime_error = errors.length === 0;
  if (errors.length) report.pageErrors = errors;
  await page.screenshot({ path: `${dir}/desktop-probe.png`, fullPage: true });

  const mobile = await browser.newPage({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 1, isMobile: true });
  await login(mobile);
  await mobile.locator('.map-wrap').waitFor();
  report.checks.mobile_defaults_2d = await mobile.getByRole('tab', { name: '2D harita' }).getAttribute('aria-selected') === 'true';
  report.checks.mobile_no_horizontal_overflow = await mobile.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 2);
  await mobile.screenshot({ path: `${dir}/mobile-probe.png`, fullPage: true });

  fallbackBrowser = await chromium.launch({ channel: 'msedge', headless: true, args: ['--disable-webgl'] });
  const noWebgl = await fallbackBrowser.newPage({ viewport: { width: 1440, height: 900 } });
  await login(noWebgl);
  await noWebgl.getByRole('tab', { name: '2D harita' }).waitFor();
  await noWebgl.getByRole('status').waitFor({ timeout: 15000 });
  report.checks.webgl_fallback = await noWebgl.getByRole('tab', { name: '2D harita' }).getAttribute('aria-selected') === 'true' &&
    (await noWebgl.getByRole('status').innerText()).includes('WebGL2');
} catch (error) {
  report.error = `${error.name}: ${error.message}`;
} finally {
  if (browser) await browser.close();
  if (fallbackBrowser) await fallbackBrowser.close();
  report.passed = report.error === null && Object.keys(report.checks).length === 10 && Object.values(report.checks).every(Boolean);
  fs.writeFileSync(`${dir}/browser-report.json`, JSON.stringify(report, null, 2));
  console.log(JSON.stringify(report));
}
if (!report.passed) process.exitCode = 1;
