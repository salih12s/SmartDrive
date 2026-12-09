import fs from 'node:fs';
import crypto from 'node:crypto';
import { HubConnectionBuilder } from '@microsoft/signalr';

const env = Object.fromEntries(fs.readFileSync('../.env', 'utf8').split(/\r?\n/)
  .filter(line => line && !line.startsWith('#')).map(line => line.split(/=(.*)/s).slice(0, 2)));
const report = { category: 'SignalR + PostgreSQL/API integration', checks: {}, error: null, passed: false };
const base = 'http://127.0.0.1:3000';
let hub;
try {
  hub = new HubConnectionBuilder().withUrl(base + '/hubs/state', {
    accessTokenFactory: () => env.MISSION_OPERATOR_KEY
  }).withAutomaticReconnect().build();
  let resolveChanged;
  const changed = new Promise(resolve => { resolveChanged = resolve; });
  hub.on('changed', () => resolveChanged());
  await hub.start();
  report.checks.authenticated_connection = true;
  const response = await fetch(base + '/api/missions', {
    method: 'POST', headers: { 'X-Api-Key': env.MISSION_OPERATOR_KEY,
      'Idempotency-Key': crypto.randomUUID(), 'Content-Type': 'application/json' },
    body: JSON.stringify({ pickupStationId: 'pickup-west', dropoffStationId: 'dropoff-east', priority: 1 })
  });
  report.checks.api_write = response.ok;
  if (!response.ok) throw new Error('API returned ' + response.status);
  await Promise.race([changed, new Promise((_, reject) => setTimeout(() => reject(new Error('SignalR timeout')), 7000))]);
  report.checks.live_change_event = true;
} catch (error) {
  report.error = `${error.name}: ${error.message}`;
} finally {
  if (hub) await hub.stop().catch(() => {});
  report.passed = report.error === null && Object.keys(report.checks).length === 3 &&
    Object.values(report.checks).every(Boolean);
  fs.mkdirSync('../../build/mission-control', { recursive: true });
  fs.writeFileSync('../../build/mission-control/signalr-flow.json', JSON.stringify(report, null, 2));
  console.log(JSON.stringify(report));
}
if (!report.passed) process.exitCode = 1;
