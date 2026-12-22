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

async function post(pathname, body, extraHeaders = {}) {
  const res = await fetch(base + pathname, { method: 'POST', headers: { 'content-type': 'application/json', accept: 'application/json', ...extraHeaders }, body: JSON.stringify(body) });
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

  const now = new Date().toISOString();
  const aiEvidence = {
    sessionId: 'LIVE-PROVIDER-CHECK',
    createdAt: now,
    now,
    transport: { kind: 'simulator', label: 'Simulator evidence for the real AI provider check (not a vehicle)', isSimulator: true, adapterIdentity: 'simulated evidence; no adapter read' },
    connection: { status: 'connected', voltage: null, protocol: { id: null, name: 'not read — provider verification only' }, protocolRaw: null, initSteps: [] },
    vehicle: {
      vin: 'S1MULAT0R00000017', vinSource: 'labelled simulator — not a real vehicle', vinDecoded: null,
      calid: null, cvn: null, ecuName: 'simulated ECU evidence for the AI provider check',
    },
    supportedPids: ['0C', '0D', '05', '42'],
    dtcs: {
      readAt: now,
      stored: { mode: '03', status: 'OK', supported: true, codes: ['P0300'], raw: null, at: now, note: 'From the labelled simulator, not a real vehicle.' },
      pending: { mode: '07', status: 'OK', supported: true, codes: [], raw: null, at: now },
      permanent: { mode: '0A', status: 'OK', supported: true, codes: ['P0300'], raw: null, at: now },
    },
    freezeFrames: { frames: [{ requestedFor: 'P0300', dtc: 'P0300', ok: true, at: now, readings: [{ pid: '0C', name: 'Engine speed', unit: 'rpm', value: 860, ok: true }, { pid: '05', name: 'Engine coolant temperature', unit: '°C', value: 88, ok: true }] }] },
    live: {
      '0C': { pid: '0C', name: 'Engine speed', unit: 'rpm', value: 860, latest: 860, min: 860, max: 860, samples: 1, stale: false, at: now, supported: true },
      '05': { pid: '05', name: 'Engine coolant temperature', unit: '°C', value: 88, latest: 88, min: 88, max: 88, samples: 1, stale: false, at: now, supported: true },
    },
    knowledgeSources: knowledge.json.sources.map((s) => ({ id: s.id, title: s.title, url: s.url, provider: s.provider, retrievedAt: s.retrievedAt })),
    confirmations: [],
    limitations: [
      'PROVIDER VERIFICATION ONLY: ECU identity, P0300 and live RPM/coolant values above come from the built-in labelled simulator, not from a real adapter or vehicle read.',
      'The real online sources in knowledgeSources were retrieved by the product server in this live check. No vehicle-specific compatibility is claimed.',
    ],
  };
  let ai = await post('/api/ai/analyze', aiEvidence, { 'x-ai-provider': 'keyless' });
  if (ai.status === 429) {
    const waitSeconds = Math.max(1, Math.min(60, Number(ai.json.error && ai.json.error.detail && ai.json.error.detail.retryAfterSeconds) || 45));
    console.log('LIVE AI RATE-LIMITED (real provider response), waiting', waitSeconds, 's once...');
    await new Promise((resolve) => setTimeout(resolve, waitSeconds * 1000));
    ai = await post('/api/ai/analyze', aiEvidence, { 'x-ai-provider': 'keyless' });
  }
  if (ai.status === 200 && ai.json.ok) {
    if (!ai.json.analysis || typeof ai.json.analysis.summary !== 'string' || !Array.isArray(ai.json.analysis.hypotheses)) {
      throw new Error('Live keyless AI returned an invalid analysis shape: ' + JSON.stringify(ai).slice(0, 900));
    }
    if (ai.json.source !== 'online_ai_keyless' || !String(ai.json.provider.mode || '').startsWith('keyless-')) {
      throw new Error('Live keyless AI response was not labelled with its provider: ' + JSON.stringify(ai).slice(0, 700));
    }
    console.log('LIVE AI OK:', ai.json.provider.mode, ai.json.provider.model, 'generated', ai.json.generatedAt, '| summary:', String(ai.json.analysis.summary).slice(0, 240), '| hypotheses:', ai.json.analysis.hypotheses.length);
    console.log('LIVE AI evidence label: the ECU/DTC/live inputs were labelled simulator data; the provider reply is a real online AI response, not a real-vehicle diagnosis and not a hardware validation.');
  } else if (ai.status === 429 || (ai.json.error && ['AI_UPSTREAM_ERROR', 'AI_PROVIDER_BLOCKED'].includes(ai.json.error.code))) {
    console.log('LIVE AI BLOCKED: the real keyless provider returned a real upstream failure:', JSON.stringify(ai.json.error).slice(0, 900));
    console.log('LIVE AI STATUS: BLOCKED (not claimed as a successful online AI response; no AI result is fabricated).');
  } else {
    throw new Error('Live keyless AI failed: ' + JSON.stringify(ai).slice(0, 900));
  }

  const providerRes = await fetch(base + '/api/health/providers', { headers: { accept: 'application/json' } });
  const providerJson = await providerRes.json();
  if (providerRes.status !== 200 || !providerJson.ok) {
    console.log('LIVE PROVIDER HEALTH CHECK: not available (HTTP ' + providerRes.status + '); no provider status is invented.');
  } else {
    console.log('LIVE PROVIDER HEALTH CHECK:', providerJson.ai.map((p) => p.id + '=' + p.status + (p.httpStatus ? ' HTTP ' + p.httpStatus : '')).join(', '), '| knowledge:', providerJson.knowledge.map((p) => p.id + '=' + p.status).join(', '));
    console.log('LIVE PROVIDER HEALTH STATUS: real tiny provider requests were sent; a rate-limited/blocked provider is reported as such and is not claimed as a successful AI analysis.');
  }
} finally {
  server.close();
}
