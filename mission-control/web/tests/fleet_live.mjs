// Run against a new dedicated V4 database. Writes six orders plus one cancelled order.
import { chromium } from 'playwright';
import assert from 'node:assert/strict';
import fs from 'node:fs';
const port = Number(process.argv[2] || 3009);
const url = 'http://127.0.0.1:' + port;
const path = '../../build/v4/';
fs.mkdirSync(path, { recursive: true });
const state = async () => (await fetch(url + '/api/state')).json();
assert.equal((await state()).jobs.length, 0);
const browser = await chromium.launch({ channel: process.env.CHROME_CHANNEL || 'msedge', headless: true });
const errors = [];
try {
  const page = await browser.newPage({ viewport: { width: 1480, height: 1024 } });
  page.on('pageerror', (e) => errors.push(e.message));
  await page.goto(url);
  await page.getByText('Bağlı', { exact: true }).waitFor();
  const click = async (selector) => {
    const result = page.waitForResponse((r) => r.url() === url + '/api/command');
    await page.locator(selector).first().click();
    assert.ok((await result).ok());
  };
  await click('#lane');
  assert.equal((await state()).closed.length, 1);
  await click('#lane');
  await click('#form button');
  await click('.cancel');
  for (const [source, target, sample] of [
    ['A', 'Z'],
    ['C', 'X'],
    ['B', 'Y'],
    ['B', 'X'],
    ['C', 'Y', 'defect'],
    ['A', 'Z'],
  ]) {
    await page.selectOption('[name=source]', source);
    await page.selectOption('[name=target]', target);
    await page.selectOption('[name=sample]', sample || 'normal');
    await click('#form button');
  }
  await click('#run');
  await page.waitForFunction(
    () => document.querySelectorAll('#plant rect[visibility=visible]').length > 0,
    null,
    { timeout: 60000 },
  );
  await page.screenshot({ path: path + 'fleet.png' });
  await click('#run');
  const paused = await state();
  assert.equal(paused.running, false);
  await page.waitForTimeout(900);
  assert.equal((await state()).tick, paused.tick);
  await page.setViewportSize({ width: 390, height: 844 });
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
  await page.screenshot({ path: path + 'fleet-mobile.png', fullPage: true });
  await click('#run');
  await page.waitForFunction(() => document.getElementById('status').textContent === 'BEKLEMEDE', null, {
    timeout: 100000,
  });
  const s = await state();
  assert.deepEqual([s.metrics.completed, s.metrics.rejected, s.jobs[0].state], [5, 1, 'cancelled']);
  await page.locator('[data-tab=stats]').click();
  assert.equal(await page.locator('tbody tr').count(), 3);
  const download = page.waitForEvent('download');
  await page.locator('a[download]').click();
  assert.equal(
    fs
      .readFileSync(await (await download).path(), 'utf8')
      .trim()
      .split('\n').length,
    8,
  );
  assert.deepEqual(errors, []);
  console.log('PASS', s.metrics);
} finally {
  await browser.close();
}
