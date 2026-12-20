// One more verified delivery on an idle V3 session, including the C -> A return.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { chromium } from 'playwright';

const profile = process.argv[2] || 'gazebo-v3';
assert.ok(['gazebo-v3','isaac-v3'].includes(profile));
const env = fs.readFileSync('../../build/acceptance/profiles/' + profile + '/.env', 'utf8');
const key = env.match(/^MISSION_OPERATOR_KEY=(.+)$/m)[1];
const url = 'http://127.0.0.1:' + (profile === 'gazebo-v3' ? '3007' : '3008');
async function state() {
  const res = await fetch(url+'/api/state',{headers:{'X-Api-Key':key}});
  assert.ok(res.ok);
  return res.json();
}
const initial = await state();
assert.equal(initial.backend, profile);
assert.equal(initial.robot.status, 'IDLE');
assert.equal(initial.robot.armed, false);
assert.equal(initial.pendingMissions, false);
const browser = await chromium.launch({channel:process.env.CHROME_CHANNEL || 'msedge',headless:true});
const errors = [];
try {
  const page = await browser.newPage({viewport:{width:1440,height:900}});
  page.on('pageerror',e=>errors.push(e.message));
  await page.goto(url);
  await page.locator('input[type=password]').fill(key);
  const click = name => page.getByRole('button',{name}).click();
  await click(/Panele bağlan/);
  await page.getByText('SignalR canlı').waitFor();
  const source = page.locator('.mission-form select').first();
  assert.equal(await source.inputValue(),initial.nextSource);
  const target = await page.locator('.mission-form select').last().inputValue();
  assert.notEqual(target, initial.nextSource);
  const response = page.waitForResponse(r=>r.url()===url+'/api/missions' && r.request().method()==='POST');
  await click('Görev oluştur');
  const created = await response;
  assert.ok(created.ok());
  const id = (await created.json()).id;
  await click('Robotu etkinleştir');
  await page.getByRole('button',{name:'Devre dışı bırak'}).waitFor();
  const deadline = Date.now()+420000;
  let captured = false;
  for (;;) {
    assert.ok(Date.now()<deadline);
    const data = await state();
    const job = data.missions.find(m=>m.id===id);
    assert.notEqual(job.state,'FAILED',job.failureReason);
    if (!captured && job.state==='NAVIGATING_TO_DROPOFF' && data.robot.linearSpeedMps>.12) {
      await page.screenshot({path:'../../build/v3/'+profile+'-live.png'});
      captured = true;
    }
    if (job.state==='COMPLETED') {
      assert.equal(data.nextSource,target);
      await click('Devre dışı bırak');
      await page.screenshot({path:'../../build/v3/'+profile+'-done.png'});
      console.log(job.pickupStationId,job.dropoffStationId,job.state);
      assert.deepEqual(errors,[]);
      break;
    }
    await page.waitForTimeout(500);
  }
} finally {
  await browser.close();
}
