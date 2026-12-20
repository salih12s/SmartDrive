// Run against a fresh simulation DB.
import { chromium } from 'playwright';
import assert from 'node:assert/strict';
import fs from 'node:fs';
const base = 'http://127.0.0.1:' + (process.argv[2] || 3014);
const state = async () => (await fetch(base + '/api/production')).json();
assert.equal((await state()).tick, 0);
const dir = '../../build/v65/';
fs.mkdirSync(dir, { recursive: true });
const browser = await chromium.launch({ channel: process.env.CHROME_CHANNEL || 'msedge', headless: true });
try {
  const page = await browser.newPage({ viewport: { width: 1440, height: 1050 } });
  const errors = [];
  page.on('pageerror', (e) => errors.push(e.message));
  page.setDefaultTimeout(8000);
  await page.goto(base + '/production');
  await page.click('#switch');
  await page.locator('#machines button').first().waitFor();
  const click = async (sel) => {
    const response = page.waitForResponse(
      (r) => r.url() === base + '/api/production' && r.request().method() === 'POST',
    );
    await page.click(sel);
    const res = await response;
    assert.ok(res.ok());
    const data = await res.json();
    await page.waitForFunction((t) => state.tick >= t, data.tick);
    return data;
  };
  await click('#demand');
  assert.equal((await click('#eco')).eco, false);
  await click('#eco');
  await click('#predictive');
  await click('#predictive');
  const s1 = await click('#advance');
  assert.equal(s1.tick, 450);
  assert.ok(s1.insights.forecast && s1.insights.mae === null);
  const s2 = await click('#advance');
  assert.equal(s2.tick, 900);
  assert.ok(s2.insights.mae !== null && s2.insights.energy_wh > 0);
  await page.reload();
  await page.locator('#chart circle').first().waitFor();
  await page.screenshot({ path: dir + 'analysis.png', fullPage: true });
  await page.setViewportSize({ width: 375, height: 812 });
  assert.ok(await page.evaluate(() => document.body.scrollWidth <= innerWidth));
  await page.screenshot({ path: dir + 'mobile.png', fullPage: true });
  const service = await click('[data-machine=X]');
  assert.equal(service.insights.machines.X.stop, 'service');
  await click('#run');
  assert.ok(await page.isDisabled('#advance'));
  await page.waitForFunction(() => !document.querySelector('[data-machine=X]').disabled);
  await click('#run');
  await page.click('#switch');
  assert.ok(await page.locator('#floor').isVisible());
  assert.deepEqual(errors, []);
  console.log('PASS demand, energy, service, fast-forward, responsive layout');
} finally {
  await browser.close();
}
