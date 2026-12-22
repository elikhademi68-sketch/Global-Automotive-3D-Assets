import { test, before, after } from 'node:test';
import assert from 'node:assert/strict';
import http from 'node:http';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { createApp } from '../../OBD_DIAGNOSTICS_PREP/app/server.mjs';

const distDir = fs.mkdtempSync(path.join(os.tmpdir(), 'obd-dist-'));
fs.writeFileSync(path.join(distDir, 'index.html'), '<!doctype html><title>OBD test</title><h1>OBD product</h1>', 'utf8');
fs.writeFileSync(path.join(distDir, 'app.js'), 'export const ok = true;\n', 'utf8');

function jsonResponse(obj, status = 200, headers = {}) {
  return { ok: status >= 200 && status < 300, status, headers: { get: (name) => headers[String(name).toLowerCase()] ?? headers[name] ?? null }, json: async () => obj, text: async () => JSON.stringify(obj) };
}

const evidence = {
  sessionId: 'TEST-SESSION',
  createdAt: new Date().toISOString(),
  now: new Date().toISOString(),
  transport: { kind: 'webserial', label: 'USB adapter', isSimulator: false, adapterIdentity: 'ELM327 v1.5' },
  connection: { status: 'connected', voltage: 13.8, protocol: { id: '6', name: 'ISO 15765-4 CAN' }, protocolRaw: 'A6', initSteps: [] },
  vehicle: null,
  supportedPids: ['0C'],
  dtcs: null,
  freezeFrames: { frames: [] },
  live: {},
  knowledgeSources: [],
  confirmations: [],
  actions: [],
  rechecks: [],
  limitations: ['evidence test fixture'],
};

let server;
let base;
let port;

async function start(fetchImpl, env = {}) {
  const s = createApp({ distDir, env, fetchImpl });
  await new Promise((resolve, reject) => { s.once('error', reject); s.listen(0, '127.0.0.1', resolve); });
  return { server: s, base: `http://127.0.0.1:${s.address().port}`, port: s.address().port };
}

function rawGet(p, pathname) {
  return new Promise((resolve, reject) => {
    const req = http.request({ host: '127.0.0.1', port: p, path: pathname, method: 'GET' }, (res) => {
      const chunks = [];
      res.on('data', (c) => chunks.push(c));
      res.on('end', () => resolve({ status: res.statusCode, headers: res.headers, body: Buffer.concat(chunks).toString('utf8') }));
    });
    req.on('error', reject);
    req.end();
  });
}

async function call(baseUrl, pathname, { method = 'GET', headers = {}, body = null } = {}) {
  const res = await fetch(baseUrl + pathname, { method, headers, body: body == null ? undefined : (typeof body === 'string' ? body : JSON.stringify(body)) });
  const text = await res.text();
  let json = null;
  try { json = JSON.parse(text); } catch (e) { /* non-JSON */ }
  return { status: res.status, headers: res.headers, text, json };
}

test('health reports real server capability state without exposing a key', async () => {
  const ctx = await start(async () => jsonResponse({}), {});
  try {
    const r = await call(ctx.base, '/api/health');
    assert.equal(r.status, 200);
    assert.equal(r.json.ok, true);
    assert.equal(r.json.ai.configuredOnServer, false);
    assert.equal(r.json.ai.keylessAvailable, true);
    assert.match(r.json.ai.keyless.host, /text\.pollinations\.ai/);
    assert.match(r.json.ai.keyless.host, /api\.llm7\.io/);
    assert.equal(r.json.ai.keyless.providers.length, 2);
    assert.equal(r.json.ai.keyless.providers[0].model, 'openai-fast');
    assert.match(r.json.ai.keyEntry, /Settings|AI_API_KEY/);
    assert.ok(r.json.knowledge.providers.includes('NHTSA vPIC'));
    assert.equal(JSON.stringify(r.json).includes('sk-'), false);
  } finally { ctx.server.close(); }
});

test('static files, security headers and path traversal are handled', async () => {
  const ctx = await start(async () => jsonResponse({}), {});
  try {
    const index = await call(ctx.base, '/');
    assert.equal(index.status, 200);
    assert.match(index.headers.get('content-type'), /text\/html/);
    assert.equal(index.headers.get('x-content-type-options'), 'nosniff');
    assert.match(index.headers.get('content-security-policy'), /default-src 'self'/);
    const js = await call(ctx.base, '/app.js');
    assert.equal(js.status, 200);
    assert.match(js.headers.get('content-type'), /javascript/);
    const traversal = await rawGet(ctx.port, '/..%2fpackage.json');
    assert.equal(traversal.status, 403);
    assert.match(traversal.body, /FORBIDDEN|outside/i);
    const missing = await call(ctx.base, '/api/nope');
    assert.equal(missing.status, 404);
    assert.equal(missing.json.error.code, 'NOT_FOUND');
  } finally { ctx.server.close(); }
});

test('VIN decode calls NHTSA vPIC and validates the VIN', async () => {
  const calls = [];
  const fetchImpl = async (url) => {
    calls.push(String(url));
    if (String(url).includes('DecodeVinValuesExtended')) return jsonResponse({ Results: [{ Make: 'Honda', Model: 'Accord', ModelYear: '2003', BodyClass: 'Sedan', ErrorCode: '0', ErrorText: '0 - VIN decoded cleanly' }] });
    return jsonResponse({ results: [] });
  };
  const ctx = await start(fetchImpl, {});
  try {
    const bad = await call(ctx.base, '/api/vehicle/decode', { method: 'POST', headers: { 'content-type': 'application/json' }, body: { vin: 'ABC' } });
    assert.equal(bad.status, 400);
    assert.equal(bad.json.error.code, 'INVALID_VIN');
    const good = await call(ctx.base, '/api/vehicle/decode', { method: 'POST', headers: { 'content-type': 'application/json' }, body: { vin: '1HGCM82633A004352' } });
    assert.equal(good.status, 200);
    assert.equal(good.json.ok, true);
    assert.equal(good.json.decoded.Make, 'Honda');
    assert.ok(good.json.source.url.includes('vpic.nhtsa.dot.gov'));
    assert.ok(good.json.retrievedAt);
    assert.ok(calls.some((u) => u.includes('1HGCM82633A004352')));
  } finally { ctx.server.close(); }
});

test('online knowledge retrieval returns provider, URL and retrieval time, and reports failure honestly', async () => {
  const fetchImpl = async (url, opts) => {
    const u = String(url);
    if (u.includes('vpic.nhtsa.dot.gov')) return jsonResponse({ Results: [{ Make: 'Honda', Model: 'Accord', ModelYear: '2003', ErrorCode: '0' }] });
    if (u.includes('recallsByVehicle')) return jsonResponse({ results: [{ Component: 'Airbag', Summary: 'A recall summary', Remedy: 'A remedy', NHTSACampaignNumber: 'R-1' }] });
    if (u.includes('en.wikipedia.org')) return jsonResponse({ query: { search: [{ title: 'OBD-II', pageid: 7, snippet: 'A snippet' }] } });
    if (u.includes('duckduckgo.com')) return jsonResponse({ AbstractText: 'An abstract', AbstractURL: 'https://example.org/abstract', Heading: 'OBD', RelatedTopics: [] });
    return jsonResponse({});
  };
  const ctx = await start(fetchImpl, {});
  try {
    const r = await call(ctx.base, '/api/knowledge/search', {
      method: 'POST', headers: { 'content-type': 'application/json' },
      body: { query: 'OBD-II P0300 diagnostic', dtcs: ['P0300'], vin: '1HGCM82633A004352', vehicle: { make: 'Honda', model: 'Accord', modelYear: '2003' } },
    });
    assert.equal(r.status, 200);
    assert.equal(r.json.ok, true);
    assert.equal(r.json.online, true);
    assert.ok(r.json.retrievedAt);
    const providers = r.json.providers.map((p) => p.id);
    assert.ok(providers.includes('nhtsa-vpic'));
    assert.ok(providers.includes('nhtsa-recalls'));
    assert.ok(providers.includes('wikipedia'));
    assert.ok(providers.includes('duckduckgo'));
    assert.ok(r.json.sources.length >= 4);
    for (const s of r.json.sources) {
      assert.ok(s.url && s.retrievedAt && s.provider, 'each online source must carry URL, retrieval time and provider');
    }
    assert.ok(r.json.sources.some((s) => s.url.includes('recallsByVehicle')));
    assert.ok(r.json.sources.some((s) => s.url.includes('en.wikipedia.org')));
    const missing = await call(ctx.base, '/api/knowledge/search', { method: 'POST', headers: { 'content-type': 'application/json' }, body: {} });
    assert.equal(missing.status, 400);
    assert.equal(missing.json.error.code, 'QUERY_REQUIRED');
  } finally { ctx.server.close(); }

  const offline = await start(async () => { throw new Error('network offline'); }, {});
  try {
    const r = await call(offline.base, '/api/knowledge/search', {
      method: 'POST', headers: { 'content-type': 'application/json' },
      body: { query: 'OBD-II P0300', dtcs: ['P0300'], vin: '1HGCM82633A004352' },
    });
    assert.equal(r.status, 200);
    assert.equal(r.json.online, false);
    assert.deepEqual(r.json.sources, []);
    assert.ok(r.json.providers.some((p) => p.status === 'error'));
    assert.ok(r.json.warnings.length > 0);
  } finally { offline.server.close(); }
});

test('online AI uses the server key, never echoes it and enforces provider output shape', async () => {
  const upstreamCalls = [];
  const analysis = { summary: 'Evidence-based summary', hypotheses: [{ title: 'Possible coil issue', dtcCode: 'P0300', cause: 'Possible coil issue', confidence: 0.4, confirmed: false, evidence: ['ev-dtc-stored-P0300'] }], abnormalities: [], nextTests: [], repairPlan: [], knowledgeGaps: ['No measured test recorded'], sourcesUsed: [], limitations: ['Generic guidance only'] };
  const fetchImpl = async (url, opts) => {
    upstreamCalls.push({ url: String(url), opts });
    return jsonResponse({ choices: [{ message: { content: JSON.stringify(analysis) } }], usage: { total_tokens: 123 } });
  };
  const ctx = await start(fetchImpl, {});
  try {
    const noKey = await call(ctx.base, '/api/ai/analyze', { method: 'POST', headers: { 'content-type': 'application/json' }, body: evidence });
    assert.equal(noKey.status, 503);
    assert.equal(noKey.json.error.code, 'AI_KEY_MISSING');
    const badBase = await call(ctx.base, '/api/ai/analyze', { method: 'POST', headers: { 'content-type': 'application/json', 'x-ai-key': 'test-key', 'x-ai-base-url': 'https://evil.example/v1' }, body: evidence });
    assert.equal(badBase.status, 400);
    assert.equal(badBase.json.error.code, 'AI_BASE_NOT_ALLOWED');
    const r = await call(ctx.base, '/api/ai/analyze', { method: 'POST', headers: { 'content-type': 'application/json', 'x-ai-key': 'test-key', 'x-ai-base-url': 'https://api.openai.com/v1', 'x-ai-model': 'test-model' }, body: evidence });
    assert.equal(r.status, 200);
    assert.equal(r.json.ok, true);
    assert.equal(r.json.analysis.summary, 'Evidence-based summary');
    assert.equal(r.json.model, 'test-model');
    assert.equal(r.json.source, 'online_ai');
    assert.equal(r.json.provider.host, 'api.openai.com');
    assert.equal(r.text.includes('test-key'), false, 'the key must not be echoed to the browser');
    assert.equal(upstreamCalls.length, 1);
    assert.equal(upstreamCalls[0].opts.headers.Authorization, 'Bearer test-key');
    assert.match(upstreamCalls[0].url, /api\.openai\.com\/v1\/chat\/completions$/);
    const body = JSON.parse(upstreamCalls[0].opts.body);
    assert.equal(body.model, 'test-model');
    assert.match(body.messages[0].content, /Do not invent|must not invent/i);
    assert.match(body.messages[0].content, /confirmed:false/i);
    assert.match(body.messages[1].content, /TEST-SESSION/);
  } finally { ctx.server.close(); }
});

test('online AI reports invalid upstream JSON, upstream HTTP errors and oversized bodies', async () => {
  const badJson = await start(async () => jsonResponse({ choices: [{ message: { content: 'not json at all' } }] }), {});
  try {
    const r = await call(badJson.base, '/api/ai/analyze', { method: 'POST', headers: { 'content-type': 'application/json', 'x-ai-key': 'k' }, body: evidence });
    assert.equal(r.status, 502);
    assert.equal(r.json.error.code, 'AI_INVALID_RESPONSE');
  } finally { badJson.server.close(); }

  const upstreamDown = await start(async () => jsonResponse({ error: 'upstream failure' }, 500), {});
  try {
    const r = await call(upstreamDown.base, '/api/ai/analyze', { method: 'POST', headers: { 'content-type': 'application/json', 'x-ai-key': 'k' }, body: evidence });
    assert.equal(r.status, 502);
    assert.equal(r.json.error.code, 'AI_UPSTREAM_ERROR');
  } finally { upstreamDown.server.close(); }

  const big = await start(async () => jsonResponse({}), {});
  try {
    const huge = { ...evidence, padding: 'x'.repeat(270000) };
    const r = await call(big.base, '/api/ai/analyze', { method: 'POST', headers: { 'content-type': 'application/json', 'x-ai-key': 'k' }, body: huge });
    assert.equal(r.status, 413);
    assert.equal(r.json.error.code, 'BODY_TOO_LARGE');
  } finally { big.server.close(); }
});

test('keyless Pollinations Classic calls a real provider endpoint without any key', async () => {
  const calls = [];
  const analysis = { summary: 'Real keyless response over the supplied evidence', hypotheses: [{ rank: 1, title: 'P0300 possible misfire lead', dtcCode: 'P0300', cause: 'Possible misfire lead', confidence: 0.4, confirmed: false, evidence: ['ev-dtc-stored-P0300'], evidenceGaps: ['No measured test'] }], abnormalities: [], nextTests: [], repairPlan: [], knowledgeGaps: [], sourcesUsed: [], limitations: ['Generic guidance; not confirmed'] };
  const fetchImpl = async (url, opts) => {
    calls.push({ url: String(url), opts });
    return jsonResponse({ choices: [{ message: { content: JSON.stringify(analysis) } }], usage: { total_tokens: 99 } });
  };
  const ctx = await start(fetchImpl, {});
  try {
    const r = await call(ctx.base, '/api/ai/analyze', { method: 'POST', headers: { 'content-type': 'application/json', 'x-ai-provider': 'keyless' }, body: evidence });
    assert.equal(r.status, 200);
    assert.equal(r.json.ok, true);
    assert.equal(r.json.source, 'online_ai_keyless');
    assert.equal(r.json.provider.mode, 'keyless-pollinations-classic');
    assert.equal(r.json.provider.host, 'text.pollinations.ai');
    assert.equal(r.json.provider.model, 'openai-fast');
    assert.equal(r.json.analysis.summary, analysis.summary);
    assert.match(r.json.note, /Real online AI provider response/i);
    assert.equal(calls.length, 1);
    assert.equal(calls[0].url, 'https://text.pollinations.ai/openai');
    assert.equal(calls[0].opts.headers.Authorization, undefined);
    const body = JSON.parse(calls[0].opts.body);
    assert.equal(body.model, 'openai-fast');
    assert.match(body.messages[0].content, /Never invent a vehicle/i);
    assert.match(body.messages[0].content, /confirmed:false/);
    assert.match(body.messages[1].content, /TEST-SESSION/);
    assert.ok(r.json.promptChars < 16000);
  } finally { ctx.server.close(); }
});

test('keyless provider reports rate limits and keyed provider timeouts explicitly', async () => {
  const limited = await start(async () => jsonResponse({ error: { message: 'Rate limit reached' } }, 429, { 'retry-after': '45' }), {});
  try {
    const r = await call(limited.base, '/api/ai/analyze', { method: 'POST', headers: { 'content-type': 'application/json', 'x-ai-provider': 'keyless' }, body: evidence });
    assert.equal(r.status, 429);
    assert.equal(r.json.error.code, 'AI_RATE_LIMITED');
    assert.equal(r.json.error.detail.retryAfterSeconds, 45);
    assert.equal(r.json.error.detail.providers.length, 2);
    assert.ok(r.json.error.detail.providers.every((p) => p.kind === 'rate_limited' && p.retryAfterSeconds === 45));
  } finally { limited.server.close(); }

  const slowFetch = async (url, opts) => new Promise((resolve, reject) => {
    opts.signal.addEventListener('abort', () => reject(Object.assign(new Error('The operation was aborted'), { name: 'AbortError' })));
  });
  const timeout = await start(slowFetch, { AI_TIMEOUT_MS: '25' });
  try {
    const r = await call(timeout.base, '/api/ai/analyze', { method: 'POST', headers: { 'content-type': 'application/json', 'x-ai-key': 'test-key' }, body: evidence });
    assert.equal(r.status, 504);
    assert.equal(r.json.error.code, 'AI_TIMEOUT');
  } finally { timeout.server.close(); }
});

test('online knowledge classifies the query, validates/ranks sources and detects a potential conflict', async () => {
  const fetchImpl = async (url) => {
    const u = String(url);
    if (u.includes('en.wikipedia.org')) {
      return jsonResponse({ query: { search: [
        { title: 'P0300 coolant note', pageid: 1, snippet: 'P0300 misfire with coolant temperature 88 °C recorded on one source.' },
        { title: 'P0300 misfire note', pageid: 2, snippet: 'P0300 misfire with coolant temperature 105 °C recorded on another source.' },
      ] } });
    }
    if (u.includes('duckduckgo.com')) return jsonResponse({ RelatedTopics: [] });
    return jsonResponse({});
  };
  const ctx = await start(fetchImpl, {});
  try {
    const r = await call(ctx.base, '/api/knowledge/search', {
      method: 'POST', headers: { 'content-type': 'application/json' },
      body: { query: 'OBD-II P0300 misfire coolant temperature', dtcs: ['P0300'] },
    });
    assert.equal(r.status, 200);
    assert.equal(r.json.classification.type, 'dtc_diagnostic');
    assert.equal(r.json.sources.length, 2);
    for (const s of r.json.sources) {
      assert.equal(s.validation.valid, true);
      assert.equal(s.reliability.level, 'medium');
      assert.equal(s.relevance.level, 'high');
      assert.ok(s.evidence.excerpt.length > 0);
      assert.ok(s.retrievedAt);
    }
    assert.equal(r.json.sourceQuality.conflicts, 1);
    assert.equal(r.json.conflicts.length, 1);
    assert.equal(r.json.conflicts[0].unit, '°C');
    assert.deepEqual(r.json.conflicts[0].values, [88, 105]);
    assert.match(r.json.conflicts[0].note, /potential conflict/i);
    assert.ok(r.json.warnings.some((w) => /Potential conflict/i.test(w)));
  } finally { ctx.server.close(); }
});

test('server reads AI_API_KEY from the environment and reports it in health', async () => {
  const called = [];
  const ctx = await start(async (url, opts) => { called.push(opts.headers.Authorization); return jsonResponse({ choices: [{ message: { content: JSON.stringify({ summary: 'ok', hypotheses: [] }) } }] }); }, { AI_API_KEY: 'env-key-value' });
  try {
    const health = await call(ctx.base, '/api/health');
    assert.equal(health.json.ai.configuredOnServer, true);
    const r = await call(ctx.base, '/api/ai/analyze', { method: 'POST', headers: { 'content-type': 'application/json' }, body: evidence });
    assert.equal(r.status, 200);
    assert.equal(r.json.ok, true);
    assert.equal(called[0], 'Bearer env-key-value');
    assert.equal(r.text.includes('env-key-value'), false);
  } finally { ctx.server.close(); }
});
