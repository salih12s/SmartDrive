// Start a fresh hall on port 3028 with --interval .28.
import { chromium } from 'playwright';
import assert from 'node:assert/strict';
const url = 'http://127.0.0.1:' + Number(process.argv[2] || 3028);
const state = async () => (await fetch(url + '/api/hall')).json();
assert.equal((await state()).tick, 0);
const browser = await chromium.launch({
  channel: process.env.CHROME_CHANNEL || 'msedge',
  headless: true,
  args: ['--enable-unsafe-swiftshader'],
});
const errors = [];
try {
  const page = await browser.newPage({ viewport: { width: 1480, height: 920 } });
  page.on('pageerror', (e) => errors.push(e.message));
  page.on('console', (m) => {
    if (m.type() === 'error') errors.push(m.text());
  });
  const snap = async (name) => page.screenshot({ path: '../../build/v8/' + name + '.png' });
  const click = async (q) => {
    const done = page.waitForResponse(
      (r) => r.url() === url + '/api/hall' && r.request().method() === 'POST',
    );
    await page.click(q);
    const res = await done;
    assert.ok(res.ok());
    return res.json();
  };
  await page.goto(url + '/hall');
  await page.waitForSelector('[data-key=Y]');
  await page.click('[data-key=Y]');
  assert.equal(await page.getAttribute('#Y', 'aria-pressed'), 'true');
  await page.fill('#qty', '2');
  await page.selectOption('#priority', '2');
  const receipt = (await click('#order button')).manual;
  assert.deepEqual([receipt.id, receipt.line, receipt.qty, receipt.priority], [4, 'Y', 2, 2]);
  assert.equal((await click('#automatic')).automatic, false);
  assert.equal((await click('#fault')).lines.Y.fault, true);
  await click('#run');
  await page.waitForFunction(() => document.getElementById('clock').textContent > '19:56:12');
  const frozen = await click('#run');
  assert.ok(frozen.lines.Y.downtime > 0);
  assert.equal(frozen.lines.Y.stock, 8);
  await page.waitForTimeout(500);
  assert.equal((await state()).tick, frozen.tick);
  await click('#fault');
  await click('#run');
  await page.waitForFunction(() => document.getElementById('fleet').textContent.includes('Taşıyor'));
  await snap('console');
  await page.click('#AMR-03');
  for (const mode of ['store', 'belt', 'follow', 'driver', 'detail']) {
    await page.selectOption('#camera', mode);
    await page.waitForTimeout(330);
    await snap(mode);
  }
  await page.click('#home');
  await page.waitForFunction(
    () => document.getElementById('receipt').textContent.includes('tamamlandı'),
    null,
    { timeout: 55000 },
  );
  assert.equal((await click('#run')).manual.done, 2);
  await page.setViewportSize({ width: 390, height: 844 });
  await page.waitForTimeout(400);
  await snap('mobile');
  assert.ok(await page.evaluate(() => document.body.scrollWidth <= innerWidth));
  await page.click('[data-key=B]');
  await page.reload();
  await page.waitForSelector('#AMR-01');
  assert.match(await page.textContent('#receipt'), /2\/2/);
  assert.deepEqual(errors, []);
  console.log('3D dispatch, outage, 6 cameras, completed order, mobile and reload passed.');
} finally {
  await browser.close();
}
