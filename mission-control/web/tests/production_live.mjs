// Use an isolated, fresh database and --interval .12 for the interactive test.
import { chromium } from 'playwright';
import assert from 'node:assert/strict';
import fs from 'node:fs';
const url = 'http://127.0.0.1:' + Number(process.argv[2] || 3012);
const state = async () => (await fetch(url + '/api/production')).json();
const initial = await state();
assert.equal(initial.tick, 0);
assert.equal(initial.orders.length, 3);
const dir = '../../build/v6/';
fs.mkdirSync(dir, { recursive: true });
const browser = await chromium.launch({ channel: process.env.CHROME_CHANNEL || 'msedge', headless: true });
const errors = [];
try {
  const page = await browser.newPage({ viewport: { width: 1440, height: 1024 } });
  page.on('pageerror', (e) => errors.push(e.message));
  await page.goto(url);
  await page.getByText('Üretim', { exact: true }).click();
  await page.locator('#amr0').waitFor();
  const click = async (q) => {
    const response = page.waitForResponse(
      (r) => r.url() === url + '/api/production' && r.request().method() === 'POST',
    );
    await page.click(q);
    const res = await response;
    assert.ok(res.ok());
    return res.json();
  };
  await page.selectOption('[name=line]', 'Y');
  await page.fill('[name=qty]', '3');
  await page.check('[name=defect]');
  assert.equal((await click('#order button')).orders.length, 4);
  await click('#automatic');
  await click('#lineZ [data-action=fault]');
  await click('#run');
  await page.waitForFunction(() => document.querySelector('#lineX .progress div').style.width !== '0%');
  const frozen = await click('#run');
  assert.ok(frozen.lines.Z.downtime > 0);
  assert.equal(frozen.lines.Z.stock, 8);
  await page.waitForTimeout(400);
  assert.equal((await state()).tick, frozen.tick);
  await click('#lineZ [data-action=repair]');
  await click('#run');
  await page.waitForFunction(() => document.querySelector('#shift').textContent.includes('Gece'));
  await page.waitForFunction(() => document.querySelector('#events').textContent.includes('reddedildi'));
  await page.waitForFunction(() => document.querySelector('#floor [visibility=visible]'));
  await page.screenshot({ path: dir + 'production.png', fullPage: true });
  await click('#automatic');
  await page.setViewportSize({ width: 375, height: 812 });
  assert.ok(await page.evaluate(() => document.body.scrollWidth <= innerWidth));
  await page.screenshot({ path: dir + 'mobile.png', fullPage: true });
  await page.waitForFunction(
    () =>
      document.querySelectorAll('#orders tr').length === document.querySelectorAll('#orders td.good').length,
  );
  const final = await click('#run');
  assert.equal(final.lines.Y.scrap, 1);
  assert.ok(final.orders.every((o) => o.qty === o.done));
  assert.equal((await (await fetch(url + '/api/state')).json()).tick, 0);
  assert.deepEqual(errors, []);
  console.log('PASS', final.orders.length, 'orders', final.tick, 'ticks');
} finally {
  await browser.close();
}
