import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { createApp, validateAiObject } from '../../OBD_DIAGNOSTICS_PREP/app/server.mjs';
import {
  classifyDtcCode, assessDtcSeverity, evidenceConfidence, correlateDtcCodes,
  interpretFreezeFrames, sensorPlausibilityChecks, buildDecisionTree,
} from '../../OBD_DIAGNOSTICS_PREP/app/core/diagnostics.mjs';
import { KEYED_PROVIDERS, providerPriority, providerRegistry, providerKeyFor } from '../../OBD_DIAGNOSTICS_PREP/app/core/providers.mjs';

const distDir = fs.mkdtempSync(path.join(os.tmpdir(), 'obd-phase4-dist-'));
fs.writeFileSync(path.join(distDir, 'index.html'), '<!doctype html><title>OBD Phase 4 test</title>', 'utf8');

function jsonResponse(obj, status = 200, headers = {}) {
  return {
    ok: status >= 200 && status < 300, status,
    headers: { get: (name) => headers[String(name).toLowerCase()] ?? headers[name] ?? null },
    json: async () => obj, text: async () => JSON.stringify(obj),
  };
}
async function start(fetchImpl, env = {}) {
  const s = createApp({ distDir, env, fetchImpl });
  await new Promise((resolve, reject) => { s.once('error', reject); s.listen(0, '127.0.0.1', resolve); });
  return { server: s, base: `http://127.0.0.1:${s.address().port}`, port: s.address().port };
}
async function call(baseUrl, pathname, { method = 'GET', headers = {}, body = null } = {}) {
  const res = await fetch(baseUrl + pathname, { method, headers, body: body == null ? undefined : (typeof body === 'string' ? body : JSON.stringify(body)) });
  const text = await res.text();
  let json = null;
  try { json = JSON.parse(text); } catch (err) { /* non-JSON */ }
  return { status: res.status, headers: res.headers, text, json };
}
const evidence = {
  sessionId: 'PHASE4-TEST', createdAt: new Date().toISOString(), now: new Date().toISOString(),
  transport: { kind: 'simulator', label: 'Simulator evidence (not a vehicle)', isSimulator: true },
  connection: { status: 'connected', voltage: 12.6, protocol: { name: 'ISO 15765-4 CAN' }, protocolRaw: 'A6', initSteps: [] },
  vehicle: { vin: 'S1MULAT0R00000017', vinSource: 'labelled simulator', vinDecoded: { Make: 'Honda', Model: 'Accord', ModelYear: '2003', EngineCylinders: '4', DisplacementL: '2.4', FuelTypePrimary: 'Gasoline' }, calid: null, cvn: null, ecuName: 'SIM-ECU' },
  supportedPids: ['05', '0C', '0D', '42'], dtcs: { readAt: new Date().toISOString(), stored: { mode: '03', status: 'OK', supported: true, codes: ['P0300'], raw: null }, pending: { mode: '07', status: 'OK', supported: true, codes: [], raw: null }, permanent: { mode: '0A', status: 'NO DATA', supported: null, codes: [], raw: null } },
  freezeFrames: { frames: [{ requestedFor: 'P0300', dtc: 'P0300', ok: true, readings: [{ pid: '0C', name: 'Engine speed', value: 860, unit: 'rpm', ok: true }, { pid: '05', name: 'Engine coolant temperature', value: 88, unit: '°C', ok: true }] }] },
  live: { '05': { pid: '05', samples: [{ value: 120, at: new Date().toISOString() }] }, '0C': { pid: '0C', samples: [{ value: 850, at: new Date().toISOString() }] } },
  knowledgeSources: [], confirmations: [], actions: [], rechecks: [],
  limitations: ['phase 4 fixture; simulator evidence; not a vehicle'],
};

test('diagnostic engine classifies generic vs manufacturer-specific codes and keeps severity triage separate', () => {
  const generic = classifyDtcCode('P0300');
  assert.equal(generic.valid, true);
  assert.equal(generic.generic, true);
  assert.equal(generic.identification, 'generic_range');
  assert.equal(generic.system, 'P');
  const manufacturer = classifyDtcCode('P1ABC');
  assert.equal(manufacturer.generic, false);
  assert.equal(manufacturer.identification, 'manufacturer_specific_range');
  assert.match(manufacturer.basis, /manufacturer-specific/i);
  assert.equal(classifyDtcCode('P4000').valid, false);
  const severity = assessDtcSeverity('C0035', { multipleCodes: false });
  assert.equal(severity.severity, 'caution');
  assert.equal(severity.professionalInspectionRecommended, true);
  assert.ok(severity.safetyWarnings.length > 0);
  assert.equal(severity.model, 'triage-severity-v1');
  assert.match(severity.note, /not an OEM severity rating/i);
  const confirmed = evidenceConfidence({ classification: 'CONFIRMED', confirmed: true, supportingEvidence: ['ev-confirmation'] });
  assert.equal(confirmed.score, 0.95);
  const unconfirmed = evidenceConfidence({ classification: 'STRONGLY_SUPPORTED', supportingEvidence: ['ev-freeze-P0300', 'ev-live-0C', 'ev-live-05'] });
  assert.ok(unconfirmed.score > 0.75 && unconfirmed.score <= 0.85);
  const low = evidenceConfidence({ classification: 'INSUFFICIENT_EVIDENCE' });
  assert.ok(low.score < 0.5);
  assert.equal(low.model, 'evidence-weighted-v1');
});

test('diagnostic engine correlates codes, interprets freeze frames and adds labelled plausibility checks', () => {
  const knowledge = { byCode: new Map([
    ['P0300', { code: 'P0300', description: 'Random misfire', subsystem: 'ignition', related_components: [{ name: 'Ignition coil' }], obdex: { related_codes: ['P0301'] } }],
    ['P0301', { code: 'P0301', description: 'Cylinder 1 misfire', subsystem: 'ignition', related_components: [{ name: 'Ignition coil' }], obdex: { related_codes: ['P0300'] } }],
  ]) };
  const correlation = correlateDtcCodes(['P0300', 'P0301'], knowledge);
  assert.equal(correlation.codes.length, 2);
  assert.ok(correlation.clusters.some((c) => c.relationship === 'same_system'));
  assert.ok(correlation.clusters.some((c) => c.relationship === 'shared_generic_component' && c.confirmed === false));
  assert.ok(correlation.relatedPairs.some((p) => p.relationship === 'obdex_related_code'));
  assert.ok(correlation.clusters.every((c) => c.confirmed === false));
  const freeze = interpretFreezeFrames(evidence.freezeFrames.frames, evidence.live, { dtcs: ['P0300'] });
  assert.equal(freeze.summary.frames, 1);
  assert.equal(freeze.summary.observedReadings, 2);
  assert.equal(freeze.frames[0].readings[0].observed, true);
  assert.match(freeze.note, /does not infer a cause/i);
  const plausibility = sensorPlausibilityChecks({ '05': { samples: [{ value: 120 }] }, '0C': { samples: [{ value: 6500 }] }, '0D': { samples: [{ value: 0 }] } }, { anomalies: [] });
  assert.ok(plausibility.checks.some((c) => c.id === 'plaus-coolant-range'));
  assert.ok(plausibility.checks.some((c) => c.id === 'plaus-high-rpm-stationary'));
  assert.ok(plausibility.checks.every((c) => c.evidenceIds.every((id) => id.startsWith('ev-live-'))));
  const empty = sensorPlausibilityChecks({}, {});
  assert.deepEqual(empty.checks, []);
  assert.match(empty.note, /No live numeric samples/i);
  const tree = buildDecisionTree({ title: 'P0300 possible misfire', dtcCode: 'P0300', classification: 'POSSIBLE', confirmingTest: 'Record misfire counters', safetyWarnings: ['Generic caution'] });
  assert.equal(tree.confirmed, false);
  assert.equal(tree.steps.find((s) => s.id === 'confirming-test').requiresUserRecordedTest, true);
});

test('provider catalogue defines keyed protocols and reads only configured keys without exposing them', () => {
  assert.ok(KEYED_PROVIDERS.openai && KEYED_PROVIDERS.gemini && KEYED_PROVIDERS.anthropic && KEYED_PROVIDERS.groq && KEYED_PROVIDERS.openrouter && KEYED_PROVIDERS.custom);
  assert.equal(providerPriority({ AI_PROVIDER_PRIORITY: 'gemini,openai,groq' }).join(','), 'gemini,openai,groq');
  const registry = providerRegistry({ GEMINI_API_KEY: 'test-gemini-key-value' });
  const gemini = registry.find((p) => p.id === 'gemini');
  assert.equal(gemini.configured, true);
  assert.equal(gemini.keyEnv, 'GEMINI_API_KEY');
  assert.equal(JSON.stringify(registry).includes('test-gemini-key-value'), false, 'registry never contains a key value');
  assert.equal(providerKeyFor(KEYED_PROVIDERS.gemini, { GEMINI_API_KEY: 'g' }, 'header-key'), 'header-key');
  assert.equal(providerKeyFor(KEYED_PROVIDERS.openai, { AI_API_KEY: 'legacy' }), 'legacy');
});

test('API access-token auth protects API routes, leaves health public and accepts x-obd-token or Bearer', async () => {
  const ctx = await start(async () => jsonResponse({}), { API_ACCESS_TOKEN: 'test-api-token-value' });
  try {
    const health = await call(ctx.base, '/api/health');
    assert.equal(health.status, 200);
    assert.equal(health.json.apiAuthConfigured, true);
    const noToken = await call(ctx.base, '/api/knowledge/search', { method: 'POST', headers: { 'content-type': 'application/json' }, body: { query: 'P0300' } });
    assert.equal(noToken.status, 401);
    assert.equal(noToken.json.error.code, 'API_AUTH_REQUIRED');
    const wrong = await call(ctx.base, '/api/knowledge/search', { method: 'POST', headers: { 'content-type': 'application/json', 'x-obd-token': 'wrong' }, body: { query: 'P0300' } });
    assert.equal(wrong.status, 401);
    const badJson = await call(ctx.base, '/api/vehicle/decode', { method: 'POST', headers: { 'content-type': 'application/json' }, body: { vin: '1HGCM82633A004352' } });
    assert.equal(badJson.status, 401);
    const preflight = await call(ctx.base, '/api/ai/analyze', { method: 'OPTIONS', headers: { Origin: ctx.base } });
    assert.equal(preflight.status, 204);
    assert.equal(preflight.headers.get('access-control-allow-origin'), ctx.base);
    assert.match(preflight.headers.get('access-control-allow-headers'), /x-obd-token/);
    const token = await call(ctx.base, '/api/knowledge/search', { method: 'POST', headers: { 'content-type': 'application/json', 'x-obd-token': 'test-api-token-value' }, body: { query: 'P0300' } });
    assert.equal(token.status, 200);
    const bearer = await call(ctx.base, '/api/knowledge/search', { method: 'POST', headers: { 'content-type': 'application/json', Authorization: 'Bearer test-api-token-value' }, body: { query: 'P0300' } });
    assert.equal(bearer.status, 200);
    assert.equal(token.text.includes('test-api-token-value'), false);
  } finally { ctx.server.close(); }
});

test('Gemini and Anthropic protocol adapters return real structured provider responses without echoing keys', async () => {
  const calls = [];
  const analysis = { summary: 'Adapter fixture response', hypotheses: [{ title: 'Possible cause', dtcCode: 'P0300', cause: 'Possible ignition issue', severity: 'caution', classification: 'POSSIBLE', supportingEvidence: ['ev-dtc-stored-P0300'], contradictingEvidence: [], confirmed: false, professionalInspectionRequired: false, safetyWarnings: ['Generic caution'], relatedComponents: ['Ignition coil'] }], abnormalities: [], nextTests: [], repairPlan: [], knowledgeGaps: [], sourcesUsed: [], limitations: ['fixture'], safetyWarnings: [], relatedComponents: [], professionalInspectionRequired: false };
  const fetchImpl = async (url, opts = {}) => {
    calls.push({ url: String(url), opts, body: opts.body ? JSON.parse(opts.body) : null });
    if (String(url).includes('generativelanguage.googleapis.com')) {
      return jsonResponse({ candidates: [{ content: { parts: [{ text: JSON.stringify(analysis) }] } }], usageMetadata: { promptTokenCount: 20, candidatesTokenCount: 30, totalTokenCount: 50 } });
    }
    if (String(url).includes('api.anthropic.com')) {
      return jsonResponse({ content: [{ type: 'text', text: JSON.stringify(analysis) }], usage: { input_tokens: 25, output_tokens: 35 } });
    }
    return jsonResponse({});
  };
  const ctx = await start(fetchImpl, {});
  try {
    const gem = await call(ctx.base, '/api/ai/analyze', { method: 'POST', headers: { 'content-type': 'application/json', 'x-ai-provider': 'gemini', 'x-ai-key': 'test-gemini-secret', 'x-ai-model': 'gemini-test-model' }, body: evidence });
    assert.equal(gem.status, 200);
    assert.equal(gem.json.source, 'online_ai');
    assert.equal(gem.json.provider.mode, 'keyed-gemini');
    assert.equal(gem.json.provider.host, 'generativelanguage.googleapis.com');
    assert.equal(gem.json.provider.model, 'gemini-test-model');
    assert.equal(gem.json.analysis.summary, 'Adapter fixture response');
    assert.equal(gem.text.includes('test-gemini-secret'), false);
    const gemCall = calls.find((c) => c.url.includes('generativelanguage.googleapis.com'));
    assert.ok(gemCall.url.includes('/models/gemini-test-model:generateContent'));
    assert.equal(gemCall.opts.headers['x-goog-api-key'], 'test-gemini-secret');
    assert.ok(gemCall.body.systemInstruction && gemCall.body.contents[0].parts[0].text.includes('PHASE4-TEST'));
    assert.equal(gemCall.body.generationConfig.responseMimeType, 'application/json');

    const ant = await call(ctx.base, '/api/ai/analyze', { method: 'POST', headers: { 'content-type': 'application/json', 'x-ai-provider': 'anthropic', 'x-ai-key': 'test-anthropic-secret', 'x-ai-model': 'claude-test-model' }, body: evidence });
    assert.equal(ant.status, 200);
    assert.equal(ant.json.provider.mode, 'keyed-anthropic');
    assert.equal(ant.json.provider.host, 'api.anthropic.com');
    assert.equal(ant.text.includes('test-anthropic-secret'), false);
    const antCall = calls.find((c) => c.url.includes('api.anthropic.com'));
    assert.equal(antCall.opts.headers['x-api-key'], 'test-anthropic-secret');
    assert.equal(antCall.opts.headers['anthropic-version'], '2023-06-01');
    assert.ok(/Do not invent|must not invent/i.test(antCall.body.system) && antCall.body.messages[0].content.includes('PHASE4-TEST'));
  } finally { ctx.server.close(); }
});

test('keyed failover skips a provider whose circuit is open and records usage/circuit state', async () => {
  const calls = [];
  const analysis = { summary: 'Failover provider response', hypotheses: [] };
  const fetchImpl = async (url, opts = {}) => {
    calls.push({ url: String(url), headers: opts.headers || {} });
    if (String(url).includes('api.openai.com')) return jsonResponse({ error: { message: 'upstream failure' } }, 500);
    if (String(url).includes('generativelanguage.googleapis.com')) return jsonResponse({ candidates: [{ content: { parts: [{ text: JSON.stringify(analysis) }] } }], usageMetadata: { promptTokenCount: 10, candidatesTokenCount: 20, totalTokenCount: 30 } });
    return jsonResponse({});
  };
  const ctx = await start(fetchImpl, { OPENAI_API_KEY: 'test-openai-key', GEMINI_API_KEY: 'test-gemini-key', AI_PROVIDER_PRIORITY: 'openai,gemini', AI_CIRCUIT_THRESHOLD: '1', AI_CIRCUIT_COOLDOWN_MS: '60000' });
  try {
    const first = await call(ctx.base, '/api/ai/analyze', { method: 'POST', headers: { 'content-type': 'application/json', 'x-ai-provider': 'auto' }, body: evidence });
    assert.equal(first.status, 200);
    assert.equal(first.json.provider.mode, 'keyed-gemini');
    assert.equal(first.json.analysis.summary, 'Failover provider response');
    assert.equal(calls.filter((c) => c.url.includes('api.openai.com')).length, 1);
    const health = await call(ctx.base, '/api/health');
    assert.equal(health.status, 200);
    const openaiCircuit = health.json.providerRuntime.circuits.find((c) => c.id === 'openai');
    assert.equal(openaiCircuit.state, 'open');
    assert.ok(openaiCircuit.openUntil);
    const openaiUsage = health.json.providerRuntime.usage.find((u) => u.id === 'openai');
    assert.equal(openaiUsage.failures, 1);
    assert.equal(openaiUsage.requests, 1);
    const geminiUsage = health.json.providerRuntime.usage.find((u) => u.id === 'gemini');
    assert.equal(geminiUsage.successes, 1);
    assert.ok(geminiUsage.totalTokens > 0);
    const second = await call(ctx.base, '/api/ai/analyze', { method: 'POST', headers: { 'content-type': 'application/json', 'x-ai-provider': 'auto' }, body: evidence });
    assert.equal(second.status, 200);
    assert.equal(second.json.provider.mode, 'keyed-gemini');
    assert.equal(calls.filter((c) => c.url.includes('api.openai.com')).length, 1, 'open circuit skips the failing provider');
    const health2 = await call(ctx.base, '/api/health');
    assert.equal(health2.json.providerRuntime.circuits.find((c) => c.id === 'openai').state, 'open');
    assert.equal(health2.json.providerRuntime.usage.find((u) => u.id === 'gemini').successes, 2);
    assert.equal(health2.text.includes('test-openai-key'), false);
    assert.equal(health2.text.includes('test-gemini-key'), false);
  } finally { ctx.server.close(); }
});

test('provider health lists configured keyed providers as configured_not_probed and probes only when requested', async () => {
  const calls = [];
  const fetchImpl = async (url, opts = {}) => {
    const u = String(url);
    calls.push({ url: u, method: opts.method || 'GET' });
    if (u.includes('generativelanguage.googleapis.com')) return jsonResponse({ candidates: [{ content: { parts: [{ text: '{"ok":true}' }] } }] });
    return jsonResponse({ ok: true });
  };
  const ctx = await start(fetchImpl, { GEMINI_API_KEY: 'test-gemini-key' });
  try {
    const notProbed = await call(ctx.base, '/api/health/providers');
    assert.equal(notProbed.status, 200);
    const gemini = notProbed.json.keyed.find((p) => p.id === 'gemini');
    assert.equal(gemini.status, 'configured_not_probed');
    assert.equal(notProbed.json.summary.keyed.probed, false);
    assert.equal(notProbed.json.summary.keyed.configuredNotProbed, 1);
    assert.equal(calls.some((c) => c.url.includes('generativelanguage.googleapis.com')), false);
    assert.equal(notProbed.text.includes('test-gemini-key'), false);

    const probed = await call(ctx.base, '/api/health/providers?probe=keyed');
    assert.equal(probed.status, 200);
    const probedGemini = probed.json.keyed.find((p) => p.id === 'gemini');
    assert.equal(probedGemini.status, 'ok');
    assert.equal(probedGemini.ok, true);
    assert.equal(probedGemini.code, 'AI_PROVIDER_OK');
    assert.equal(probed.json.summary.keyed.probed, true);
    assert.equal(probed.json.summary.keyed.ok, 1);
    assert.ok(calls.some((c) => c.url.includes('generativelanguage.googleapis.com') && c.method === 'POST'));
    assert.equal(probed.text.includes('test-gemini-key'), false);
    const openai = probed.json.keyed.find((p) => p.id === 'openai');
    assert.equal(openai.status, 'not_configured');
  } finally { ctx.server.close(); }
});

test('AI validation shape accepts Phase 4 structured fields and rejects invalid severity/types', () => {
  const base = { summary: 'Evidence summary', hypotheses: [{ title: 'Possible cause', dtcCode: 'P0300', cause: 'Possible ignition issue', classification: 'POSSIBLE', supportingEvidence: ['ev-dtc-stored-P0300'], contradictingEvidence: [], confirmingTest: 'Record test', evidenceGaps: [], confirmed: false, severity: 'caution', professionalInspectionRequired: false, safetyWarnings: ['Generic caution'], relatedComponents: ['Ignition coil'], repairRecommendations: [{ title: 'Check the evidence', requiresVerification: true }] }], safetyWarnings: [], relatedComponents: [], repairRecommendations: [], confirmedFacts: [], professionalInspectionRequired: false, severity: 'caution' };
  assert.equal(validateAiObject(base).ok, true);
  assert.equal(validateAiObject({ ...base, severity: 'critical' }).ok, false);
  assert.equal(validateAiObject({ ...base, professionalInspectionRequired: 'yes' }).ok, false);
  assert.equal(validateAiObject({ ...base, hypotheses: [{ ...base.hypotheses[0], severity: 'urgent' }] }).ok, false);
  assert.equal(validateAiObject({ ...base, hypotheses: [{ ...base.hypotheses[0], safetyWarnings: 'one' }] }).ok, false);
});
