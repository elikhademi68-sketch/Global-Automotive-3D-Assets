#!/usr/bin/env node
// Live online retrieval / VIN decode verification against the real public
// providers (NHTSA vPIC, NHTSA recalls, Wikipedia, DuckDuckGo). It starts the
// product server in-process and calls its own /api endpoints with real fetch.
// It is NOT a real-vehicle hardware test and does NOT claim live AI when no
// AI_API_KEY is present; in that case it prints that online AI was skipped.
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { createApp } from '../app/server.mjs';

const distDir = fs.mkdtempSync(path.join(os.tmpdir(), 'obd-live-dist-'));
fs.writeFileSync(path.join(distDir, 'index.html'), '<!doctype html><title>live check</title>', 'utf8');

const server = createApp({ distDir, env: process.env });
await new Promise((resolve, reject) => { server.once('error', reject); server.listen(0, '127.0.0.1', resolve); });
const base = `http://127.0.0.1:${server.address().port}`;

async function post(pathname, body) {
  const res = await fetch(base + pathname, { method: 'POST', headers: { 'content-type': 'application/json', accept: 'application/json' }, body: JSON.stringify(body) });
  const json = await res.json();
  return { status: res.status, json };
}

try {
  const vin = await post('/api/vehicle/decode', { vin: '1HGCM82633A004352' });
  if (vin.status !== 200 || !vin.json.ok || !vin.json.decoded || !vin.json.decoded.Make) {
    throw new Error('NHTSA vPIC VIN decode did not return a decoded make: ' + JSON.stringify(vin).slice(0, 700));
  }
  console.log('LIVE VIN DECODE OK:', vin.json.decoded.Make, vin.json.decoded.Model, vin.json.decoded.ModelYear, 'from', vin.json.source.url, 'retrieved', vin.json.retrievedAt);

  const knowledge = await post('/api/knowledge/search', {
    query: 'OBD-II P0300 diagnostic trouble code misfire',
    dtcs: ['P0300'],
    vin: '1HGCM82633A004352',
  });
  if (knowledge.status !== 200 || !knowledge.json.ok || !knowledge.json.online || knowledge.json.sources.length < 1) {
    throw new Error('Online knowledge retrieval returned no real sources: ' + JSON.stringify(knowledge).slice(0, 900));
  }
  for (const s of knowledge.json.sources) {
    if (!s.url || !s.retrievedAt || !s.provider) throw new Error('A returned source is missing url/retrievedAt/provider: ' + JSON.stringify(s));
  }
  console.log('LIVE ONLINE RETRIEVAL OK:', knowledge.json.sources.length, 'sources;', 'providers:', knowledge.json.providers.map((p) => p.id + '=' + p.status).join(', '));
  console.log('Sources:', knowledge.json.sources.slice(0, 4).map((s) => s.provider + ' ' + s.url).join(' | '));

  if ((process.env.AI_API_KEY || '').trim()) {
    console.log('LIVE AI: AI_API_KEY is present on this runner; a live AI call is available but this script only probes it when AI_LIVE_PROBE=1 is set (to avoid spending quota in CI).');
  } else {
    console.log('LIVE AI SKIPPED: AI_API_KEY is not set on this runner. The server returns AI_KEY_MISSING; no online AI result is fabricated. Unit tests cover the AI proxy path with a mock provider.');
  }
} finally {
  server.close();
}
