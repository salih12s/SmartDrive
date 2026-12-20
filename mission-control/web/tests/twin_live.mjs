import { chromium } from 'playwright';
import assert from 'node:assert/strict';
import fs from 'node:fs';
const url = 'http://127.0.0.1:' + (process.argv[2] || 3009);
const browser = await chromium.launch({ channel: process.env.CHROME_CHANNEL || 'msedge', headless: true });
const errors = [];
try {
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  page.on('pageerror', (e) => errors.push(e.message));
  await page.goto(url);
  await page.getByText('Dijital ikiz', { exact: true }).click();
  const wait = (id, text) =>
    page.waitForFunction(([id, text]) => document.querySelector(id).textContent === text, [id, text], {
      timeout: 12000,
    });
  await wait('#connect', 'Kayıt');
  await page.click('#play');
  await wait('#phase', 'Yaklaşma');
  await page.locator('#seek').evaluate((e) => {
    e.value = 500;
    e.dispatchEvent(new Event('input'));
  });
  await wait('#phase', 'Taşıma');
  assert.equal(await page.locator('#readings h3').count(), 3);
  const dir = '../../build/v5/';
  fs.mkdirSync(dir, { recursive: true });
  await page.screenshot({ path: dir + 'twin.png', fullPage: true });
  if (process.argv[3] === 'transfer') {
    await page.click('#live');
    await wait('#connect', 'Canlı');
    await page.waitForFunction(() => document.querySelector('#readings').textContent.includes('AMR-03'));
    await page.click('#live');
    await wait('#connect', 'Kayıt');
  }
  for (const profile of ['gazebo', 'stm32-pty']) {
    await page.selectOption('#source', profile);
    await wait('#connect', 'Kayıt');
    await page.locator('#seek').evaluate((e) => {
      e.value = 220;
      e.dispatchEvent(new Event('input'));
    });
    assert.ok(
      (await page.locator('#readings').textContent()).includes(profile === 'gazebo' ? 'LiDAR' : 'PWM'),
    );
    await page.click('#live');
    if (profile === process.argv[3]) {
      await wait('#connect', 'Canlı');
      await page.waitForFunction(
        () =>
          document.querySelector('#readings').textContent.includes('PWM') ||
          document.querySelector('#readings').textContent.includes('LiDAR'),
      );
      await page.screenshot({ path: dir + 'live.png', fullPage: true });
    } else if (!process.argv[3]) {
      await wait('#connect', 'Veri yok');
    }
    await page.click('#live');
    await wait('#connect', 'Kayıt');
  }
  await page.setViewportSize({ width: 375, height: 790 });
  assert.ok(await page.evaluate(() => document.body.scrollWidth <= innerWidth));
  assert.deepEqual(errors, []);
  console.log('Twin OK', process.argv[3] || 'offline');
} finally {
  await browser.close();
}
