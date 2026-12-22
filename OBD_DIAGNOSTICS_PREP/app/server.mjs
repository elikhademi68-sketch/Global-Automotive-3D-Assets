#!/usr/bin/env node
// OBD-II Online AI Diagnostics product server.
//
// It serves the static app from dist/ (built by `npm run build`) and exposes
// small server-side endpoints so an API key never has to live in a static file:
//   GET  /api/health
//   POST /api/vehicle/decode        { vin }
//   POST /api/knowledge/search       { query, vin?, vehicle?, dtcs? }
//   POST /api/ai/analyze             evidence JSON (AI key in x-ai-key or env)
//
// External AI is real: the default keyless mode calls Pollinations Classic
// (free, no key, rate-limited, best effort), while an OpenAI-compatible provider
// key may be entered in Settings or set as AI_API_KEY on the server. If a keyed
// provider has no key the endpoint says AI_KEY_MISSING; it never invents a
// result. Knowledge retrieval uses real public APIs (NHTSA vPIC, NHTSA recalls,
// Wikipedia, DuckDuckGo) and optional Tavily/Brave when keys are present.
// Missing answers and provider failures stay explicit.

import http from 'node:http';
import fs from 'node:fs';
import fsp from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const REPO_ROOT = path.resolve(__dirname, '..', '..');
const MAX_BODY_BYTES = 262144;
const DEFAULT_AI_BASE = 'https://api.openai.com/v1';
const DEFAULT_AI_MODEL = 'gpt-4o-mini';
const AI_ALLOWED_HOSTS = new Set([
  'api.openai.com', 'openrouter.ai', 'api.groq.com', 'api.together.xyz',
  'api.deepseek.com', 'api.mistral.ai', 'api.perplexity.ai',
]);

const KEYLESS_AI_BASE = 'https://text.pollinations.ai/openai';
const KEYLESS_AI_MODEL = 'openai-fast';
const KEYLESS_MAX_PROMPT_CHARS = 15500;
const DEFAULT_KEYLESS_PROVIDERS = [
  {
    id: 'pollinations-classic', name: 'Pollinations Classic', url: KEYLESS_AI_BASE, model: KEYLESS_AI_MODEL,
    note: 'Free and keyless: one request at a time, about 45 s apart, up to 100 replies a day per IP, best effort; no API key is sent. Its live model list currently names openai-fast.',
  },
  {
    id: 'llm7', name: 'LLM7.io', url: 'https://api.llm7.io/v1/chat/completions', model: 'gpt-oss:20b',
    note: 'Free anonymous allowance (may report quota_exceeded with a retry time); no API key is required for the free allowance. It is a separate community provider.',
  },
];

function selectKeylessProviders(env = process.env) {
  const requested = String(env.AI_KEYLESS_PROVIDERS || '').split(',').map((s) => s.trim()).filter(Boolean);
  let list = DEFAULT_KEYLESS_PROVIDERS;
  if (requested.length) {
    const chosen = requested.map((id) => DEFAULT_KEYLESS_PROVIDERS.find((p) => p.id === id)).filter(Boolean);
    if (chosen.length) list = chosen;
  }
  const disabled = new Set(String(env.AI_KEYLESS_DISABLE || '').split(',').map((s) => s.trim()).filter(Boolean));
  return list.filter((p) => !disabled.has(p.id));
}

const AI_SYSTEM_PROMPT = `You are the online reasoning stage of an OBD-II vehicle diagnostics product. You receive ONLY the evidence JSON supplied by the user's browser: observations read from a connected ECU (DTC modes 03/07/0A, Mode 02 freeze frames, Mode 01 live PIDs, Mode 09 identity), local rule-based triage, and online sources retrieved by the server. You do not have a stored vehicle database and must not invent a vehicle, an ECU, a measurement, a service limit, a source or a confirmation.

Return ONLY a valid JSON object (no markdown fences, no commentary) with this shape:
{
  "summary": "short evidence-based summary",
  "abnormalities": [{"id":"...","title":"...","detail":"...","attention":"info|caution|high","evidenceIds":["ev-..."],"threshold":"..."}],
  "hypotheses": [{"rank":1,"title":"...","dtcCode":"P0300 or null","system":"...","component":"...","cause":"...","likelihood":"possible|likely|unlikely","classification":"CONFIRMED|STRONGLY_SUPPORTED|POSSIBLE|INSUFFICIENT_EVIDENCE","supportingEvidence":["ev-..."],"contradictingEvidence":["ev-... or empty"],"confirmingTest":"...","evidenceGaps":["..."],"confirmed":false}],
  "nextTests": [{"id":"...","title":"...","how":"...","obdRequest":"...","expected":"...","safety":"...","requiresConfirmation":false,"dtcCode":"P0300 or null"}],
  "repairPlan": [{"forHypothesis":[1],"title":"...","component":"...","evidence":["ev-..."],"confirmingTest":"...","toolsSkills":["..."],"repairMethod":"...","steps":["..."],"drivingRisk":"low|medium|high|unknown","drivingRiskReason":"...","expectedResult":"...","requiresConfirmation":true}],
  "knowledgeGaps": ["..."],
  "sourcesUsed": [{"id":"source id from supplied sources","url":"https://..."}],
  "limitations": ["..."]
}

Rules:
1. Use only evidence IDs that appear in the supplied evidenceIndex. Never cite a PID, DTC, freeze frame, VIN or source that is not in the evidence.
2. A stored/pending/permanent DTC is an ECU status, not a confirmed component failure. A missing answer (NO DATA / unsupported) is not zero.
3. Every hypothesis starts confirmed:false. Set confirmed:true ONLY if a user-recorded confirmation test is present in evidence.confirmations with a measured value and a service limit. Clearing a DTC is never proof of a repair. Do not use a numerical confidence percentage; use the evidence classification (CONFIRMED, STRONGLY_SUPPORTED, POSSIBLE, INSUFFICIENT_EVIDENCE), supportingEvidence and contradictingEvidence. The browser derives the final classification from evidence IDs and user confirmation.
4. Possible causes are possibilities. Rank them with evidence and an evidence classification, and name the next test that could confirm or reject each one. Do not give dangerous repair instructions without a confirming test and safety note.
5. Only cite sources supplied in knowledgeSources, with their source id or URL. If no online sources were supplied, say so and list it in knowledgeGaps; do not make up a source.
6. Respect the simulator label: if transport.isSimulator is true, the data are from a simulator, not a real vehicle. Do not call it hardware validation.
7. Only recommend OBD commands that the evidence says are supported (protocol, supported PIDs, mode read status, adapter). Mode 04 clear requires explicit user confirmation and voltage >= 12.0 V.
8. If the evidence is insufficient, say what is missing instead of guessing.`;

// Pollinations Classic has a free text API with a 16,000-character prompt
// limit. Keep the evidence compact (summary fields, no large raw streams) so a
// real online analysis still fits when the free keyless provider is selected.
const KEYLESS_SYSTEM_PROMPT = `You are the online reasoning stage of an OBD-II diagnostics product. Use ONLY the supplied evidence JSON and knowledgeSources. Never invent a vehicle, measurement, DTC, service limit, URL or confirmation. A stored/pending/permanent DTC is an ECU status, not a confirmed fault. Every hypothesis starts confirmed:false and only a user-recorded measured value with a service limit in evidence.confirmations can confirm one. Clearing is not a repair. Rank possible causes with supportingEvidence, contradictingEvidence, an evidence classification (CONFIRMED|STRONGLY_SUPPORTED|POSSIBLE|INSUFFICIENT_EVIDENCE), a confirming test and gaps; do not use a numerical confidence percentage. Respect transport.isSimulator and never call it hardware validation. Recommend only supported read/OBD commands; Mode 04 needs explicit user confirmation and voltage >=12.0 V. If evidence is insufficient, state what is missing. Return ONLY JSON with: summary, abnormalities, hypotheses, nextTests, repairPlan, knowledgeGaps, sourcesUsed, limitations.`;

class HttpError extends Error {
  constructor(status, code, message, detail) {
    super(message);
    this.status = status;
    this.code = code;
    this.detail = detail || null;
  }
}

function securityHeaders(isHtml) {
  const base = {
    'X-Content-Type-Options': 'nosniff',
    'Referrer-Policy': 'no-referrer',
  };
  if (isHtml) {
    base['Content-Security-Policy'] = [
      "default-src 'self'",
      "script-src 'self' https://unpkg.com https://ajax.googleapis.com",
      "style-src 'self' 'unsafe-inline'",
      "img-src 'self' data: blob: https://raw.githubusercontent.com https://github.com https://objects.githubusercontent.com",
      "connect-src 'self' https://raw.githubusercontent.com https://github.com https://objects.githubusercontent.com https://unpkg.com https://cdn.jsdelivr.net https://www.gstatic.com",
      "worker-src 'self' blob:",
      "child-src 'self' blob:",
      "frame-src 'self' blob:",
      "base-uri 'self'",
      "form-action 'self'",
    ].join('; ');
  }
  return base;
}

function sendJson(res, status, body, extraHeaders = {}) {
  const text = JSON.stringify(body, null, 2) + '\n';
  res.writeHead(status, {
    'Content-Type': 'application/json; charset=utf-8',
    'Content-Length': Buffer.byteLength(text),
    'Cache-Control': 'no-store',
    ...securityHeaders(false),
    ...extraHeaders,
  });
  res.end(text);
}

function sendError(res, err) {
  if (err instanceof HttpError) {
    sendJson(res, err.status, { ok: false, error: { code: err.code, message: err.message, ...(err.detail ? { detail: err.detail } : {}) } });
    return;
  }
  console.error('request failed:', err && err.message ? err.message : err);
  sendJson(res, 500, { ok: false, error: { code: 'INTERNAL_ERROR', message: 'The server could not complete this request.' } });
}

async function readJsonBody(req) {
  const ctype = String(req.headers['content-type'] || '');
  if (ctype && !ctype.toLowerCase().includes('application/json')) {
    throw new HttpError(415, 'UNSUPPORTED_MEDIA_TYPE', 'Send JSON with Content-Type: application/json.');
  }
  const chunks = [];
  let total = 0;
  for await (const chunk of req) {
    total += chunk.length;
    if (total > MAX_BODY_BYTES) throw new HttpError(413, 'BODY_TOO_LARGE', 'Request body is larger than ' + MAX_BODY_BYTES + ' bytes.');
    chunks.push(chunk);
  }
  const text = Buffer.concat(chunks).toString('utf8');
  if (!text.trim()) throw new HttpError(400, 'EMPTY_BODY', 'The request body is empty.');
  try { return JSON.parse(text); } catch (err) { throw new HttpError(400, 'INVALID_JSON', 'The request body is not valid JSON.'); }
}

function createRateLimiter() {
  const buckets = new Map();
  return function limit(key, limitCount, windowMs) {
    const now = Date.now();
    let b = buckets.get(key);
    if (!b || b.resetAt <= now) { b = { count: 0, resetAt: now + windowMs }; buckets.set(key, b); }
    b.count += 1;
    if (b.count > limitCount) {
      const retry = Math.max(1, Math.ceil((b.resetAt - now) / 1000));
      throw new HttpError(429, 'RATE_LIMITED', 'Too many requests. Retry in about ' + retry + ' s.', { retryAfterSeconds: retry });
    }
  };
}

function clientKey(req) {
  const xff = String(req.headers['x-forwarded-for'] || '').split(',')[0].trim();
  return xff || req.socket.remoteAddress || 'unknown';
}

async function fetchWithTimeout(fetchImpl, url, options = {}, timeoutMs = 12000) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    return await fetchImpl(url, { ...options, signal: controller.signal });
  } finally {
    clearTimeout(timer);
  }
}

function cleanText(value, max = 500) {
  return String(value == null ? '' : value).replace(/[\u0000-\u0008\u000b\u000c\u000e-\u001f]/g, ' ').replace(/\s+/g, ' ').trim().slice(0, max);
}

function validVin(vin) {
  return /^[A-HJ-NPR-Z0-9]{17}$/i.test(String(vin || '').trim());
}

function validYear(year) {
  if (year == null || year === '') return null;
  const n = Number(year);
  return Number.isInteger(n) && n >= 1980 && n <= 2100 ? String(n) : null;
}

export function configuredAiBase(env = process.env, headerBase = '') {
  const envBase = String(env.AI_BASE_URL || '').trim();
  const allowCustom = String(env.ALLOW_CUSTOM_AI_BASE || '') === '1';
  const allowed = new Set([...AI_ALLOWED_HOSTS, ...String(env.AI_ALLOWED_HOSTS || '').split(',').map((s) => s.trim()).filter(Boolean)]);
  let base = headerBase || envBase || DEFAULT_AI_BASE;
  let url;
  try { url = new URL(base); } catch (err) { throw new HttpError(400, 'AI_BASE_INVALID', 'The AI base URL is not a valid URL.'); }
  if (url.protocol !== 'https:') throw new HttpError(400, 'AI_BASE_NOT_HTTPS', 'The AI base URL must use https://.');
  if (url.username || url.password) throw new HttpError(400, 'AI_BASE_CREDENTIALS', 'Do not put credentials in the AI base URL.');
  const hostOk = allowed.has(url.hostname) || (envBase && base.replace(/\/$/, '') === envBase.replace(/\/$/, '')) || allowCustom;
  if (!hostOk) throw new HttpError(400, 'AI_BASE_NOT_ALLOWED', 'The AI base URL host is not in the server allowlist.');
  return base.replace(/\/$/, '');
}

function validateEvidenceShape(body) {
  if (!body || typeof body !== 'object' || Array.isArray(body)) throw new HttpError(400, 'INVALID_EVIDENCE', 'Send the evidence object as the JSON body.');
  if (typeof body.sessionId !== 'string' || !body.sessionId.trim()) throw new HttpError(400, 'INVALID_EVIDENCE', 'Evidence must contain sessionId.');
  if (!body.connection || typeof body.connection !== 'object') throw new HttpError(400, 'INVALID_EVIDENCE', 'Evidence must contain connection.');
  if (!body.transport || typeof body.transport !== 'object') throw new HttpError(400, 'INVALID_EVIDENCE', 'Evidence must contain transport.');
  if (!Array.isArray(body.limitations)) throw new HttpError(400, 'INVALID_EVIDENCE', 'Evidence must contain a limitations array.');
  return body;
}

function validateAiObject(obj) {
  if (!obj || typeof obj !== 'object' || Array.isArray(obj)) return { ok: false, error: 'AI response must be a JSON object.' };
  if (typeof obj.summary !== 'string' || !obj.summary.trim()) return { ok: false, error: 'AI response has no summary string.' };
  if (!Array.isArray(obj.hypotheses)) return { ok: false, error: 'AI response has no hypotheses array.' };
  for (const key of ['abnormalities', 'nextTests', 'repairPlan', 'knowledgeGaps', 'sourcesUsed', 'limitations']) {
    if (obj[key] != null && !Array.isArray(obj[key])) return { ok: false, error: 'AI response field ' + key + ' must be an array.' };
  }
  return { ok: true };
}

function parseJsonFromModel(text) {
  const raw = String(text || '').trim();
  if (!raw) throw new Error('empty content');
  const fenced = /^```(?:json)?\s*([\s\S]*?)\s*```$/i.exec(raw);
  const candidate = fenced ? fenced[1] : raw;
  return JSON.parse(candidate);
}

async function callAi({ evidence, apiKey, baseUrl, model, fetchImpl, env, timeoutMs = 50000 }) {
  if (!apiKey) throw new HttpError(503, 'AI_KEY_MISSING', 'Online AI is not configured. Enter an AI API key in Settings or set AI_API_KEY on the server.');
  const url = baseUrl + '/chat/completions';
  const messages = [
    { role: 'system', content: AI_SYSTEM_PROMPT },
    { role: 'user', content: 'EVIDENCE_JSON:\n' + JSON.stringify(evidence) },
  ];
  const requestBody = { model, messages, temperature: 0.2, response_format: { type: 'json_object' } };
  let res;
  const call = async (body) => fetchWithTimeout(fetchImpl, url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Authorization: 'Bearer ' + apiKey, Accept: 'application/json' },
    body: JSON.stringify(body),
  }, timeoutMs);
  try {
    res = await call(requestBody);
    if (!res.ok && (res.status === 400 || res.status === 422)) {
      const text = await res.text().catch(() => '');
      if (/response_format/i.test(text)) {
        const retryBody = { model, messages, temperature: 0.2 };
        res = await call(retryBody);
      } else {
        throw new HttpError(502, 'AI_UPSTREAM_ERROR', 'The AI provider returned HTTP ' + res.status + '.', { status: res.status, message: cleanText(text, 400) });
      }
    }
  } catch (err) {
    if (err instanceof HttpError) throw err;
    if (err && err.name === 'AbortError') throw new HttpError(504, 'AI_TIMEOUT', 'The AI provider did not answer within ' + Math.round(timeoutMs / 1000) + ' s.');
    throw new HttpError(502, 'AI_UPSTREAM_ERROR', 'Could not reach the AI provider.', { message: cleanText(err && err.message ? err.message : String(err), 300) });
  }
  if (!res.ok) {
    const text = await res.text().catch(() => '');
    throw new HttpError(502, 'AI_UPSTREAM_ERROR', 'The AI provider returned HTTP ' + res.status + '.', { status: res.status, message: cleanText(text, 400) });
  }
  let payload;
  try { payload = await res.json(); } catch (err) { throw new HttpError(502, 'AI_INVALID_RESPONSE', 'The AI provider response was not JSON.'); }
  const content = payload && payload.choices && payload.choices[0] && payload.choices[0].message ? payload.choices[0].message.content : null;
  let analysis;
  try { analysis = parseJsonFromModel(content); } catch (err) {
    throw new HttpError(502, 'AI_INVALID_RESPONSE', 'The AI provider did not return a valid JSON object.', { message: cleanText(err && err.message ? err.message : String(err), 200) });
  }
  const shape = validateAiObject(analysis);
  if (!shape.ok) throw new HttpError(502, 'AI_INVALID_RESPONSE', shape.error);
  return {
    ok: true,
    source: 'online_ai',
    provider: { mode: 'openai-compatible', host: new URL(baseUrl).hostname, model },
    model,
    generatedAt: new Date().toISOString(),
    analysis,
    usage: payload.usage || null,
    note: 'Model output is a hypothesis aid. The browser enforces that confirmed=true requires a user-recorded measured test and service limit.',
  };
}

function compactKeylessEvidence(evidence) {
  const live = {};
  for (const [pid, s] of Object.entries(evidence.live || {}).slice(0, 12)) {
    live[pid] = {
      name: cleanText(s && s.name, 70), unit: cleanText(s && s.unit, 12), latest: s ? s.latest : null,
      min: s ? s.min : null, max: s ? s.max : null, samples: s ? s.samples : 0, stale: Boolean(s && s.stale), at: s ? s.at : null,
    };
  }
  const frames = ((evidence.freezeFrames && evidence.freezeFrames.frames) || []).slice(0, 2).map((f) => ({
    dtc: cleanText(f && (f.requestedFor || f.dtc), 10), ok: Boolean(f && f.ok),
    readings: ((f && f.readings) || []).slice(0, 6).map((r) => ({ pid: r.pid, name: cleanText(r.name, 80), value: r.value, unit: cleanText(r.unit, 12), ok: Boolean(r.ok) })),
  }));
  const dtcMode = (m) => m ? { status: m.status || null, supported: m.supported, at: m.at || null, codes: Array.isArray(m.codes) ? m.codes.slice(0, 40) : [] } : null;
  const local = evidence.localTriage ? {
    label: evidence.localTriage.label || 'local rule-based triage',
    summary: evidence.localTriage.summary || null,
    abnormalities: (evidence.localTriage.abnormalities || []).slice(0, 6).map((a) => ({ id: a.id, title: cleanText(a.title, 120), attention: a.attention, detail: cleanText(a.detail, 240), evidenceIds: (a.evidenceIds || []).slice(0, 4) })),
    hypotheses: (evidence.localTriage.hypotheses || []).slice(0, 6).map((h) => ({ rank: h.rank, title: cleanText(h.title, 120), dtcCode: h.dtcCode || null, system: h.system || null, component: cleanText(h.component, 100), cause: cleanText(h.cause, 200), likelihood: h.likelihood, classification: h.classification || null, supportingEvidence: (h.supportingEvidence || h.evidence || []).slice(0, 6), contradictingEvidence: (h.contradictingEvidence || []).slice(0, 4), confirmingTest: cleanText(h.confirmingTest, 200), evidenceGaps: (h.evidenceGaps || []).slice(0, 3), confirmed: Boolean(h.confirmed) })),
    nextTests: (evidence.localTriage.nextTests || []).slice(0, 4).map((t) => ({ title: cleanText(t.title, 120), how: cleanText(t.how, 220), obdRequest: cleanText(t.obdRequest, 120), expected: cleanText(t.expected, 180), requiresConfirmation: Boolean(t.requiresConfirmation) })),
    knowledgeGaps: (evidence.localTriage.knowledgeGaps || []).slice(0, 6).map((g) => cleanText(g, 180)),
  } : null;
  const compact = {
    sessionId: cleanText(evidence.sessionId, 60),
    transport: evidence.transport ? {
      kind: cleanText(evidence.transport.kind, 30), label: cleanText(evidence.transport.label, 80),
      isSimulator: Boolean(evidence.transport.isSimulator), adapterIdentity: cleanText(evidence.transport.adapterIdentity, 120),
    } : null,
    connection: {
      status: evidence.connection && evidence.connection.status ? evidence.connection.status : null,
      voltage: evidence.connection ? evidence.connection.voltage : null,
      protocol: evidence.connection && evidence.connection.protocol ? cleanText(evidence.connection.protocol.name, 80) : null,
    },
    vehicle: evidence.vehicle ? {
      vin: evidence.vehicle.vin || null, vinSource: evidence.vehicle.vinSource || null,
      calid: evidence.vehicle.calid || null, cvn: evidence.vehicle.cvn || null, ecuName: evidence.vehicle.ecuName || null,
      vinDecoded: evidence.vehicle.vinDecoded ? { Make: evidence.vehicle.vinDecoded.Make, Model: evidence.vehicle.vinDecoded.Model, ModelYear: evidence.vehicle.vinDecoded.ModelYear } : null,
    } : null,
    supportedPids: (evidence.supportedPids || []).slice(0, 40),
    dtcs: evidence.dtcs ? { readAt: evidence.dtcs.readAt, stored: dtcMode(evidence.dtcs.stored), pending: dtcMode(evidence.dtcs.pending), permanent: dtcMode(evidence.dtcs.permanent) } : null,
    freezeFrames: { frames },
    live,
    confirmations: (evidence.confirmations || []).slice(0, 4).map((c) => ({ testTitle: cleanText(c.testTitle, 120), value: c.value, unit: c.unit, serviceLimit: c.serviceLimit, confirmsFault: Boolean(c.confirmsFault), dtcCode: c.dtcCode || null, at: c.at })),
    knowledgeSources: (evidence.knowledgeSources || []).slice(0, 8).map((s) => ({ id: cleanText(s.id, 80), title: cleanText(s.title, 140), url: cleanText(s.url, 240), provider: cleanText(s.provider, 60), retrievedAt: s.retrievedAt || null })),
    localTriage: local,
    limitations: (evidence.limitations || []).slice(0, 10).map((l) => cleanText(l, 220)),
  };
  const index = [{ id: 'ev-connection', type: 'connection', summary: 'Adapter, protocol and voltage session record', at: evidence.now || null }];
  if (compact.vehicle && compact.vehicle.vin) index.push({ id: 'ev-vehicle', type: 'vehicle', summary: 'VIN/CALID/CVN/ECU identity record from the supplied evidence', at: evidence.vehicle.readAt || null });
  for (const pid of Object.keys(compact.live)) {
    const s = compact.live[pid];
    if (s.samples > 0) index.push({ id: 'ev-live-' + pid, type: 'live', summary: 'PID 0x' + pid + ' ' + (s.name || '') + ': latest ' + s.latest + (s.unit ? ' ' + s.unit : '') + ', ' + s.samples + ' sample(s)', at: s.at });
  }
  for (const [mode, label] of [['stored', 'stored'], ['pending', 'pending'], ['permanent', 'permanent']]) {
    const m = compact.dtcs && compact.dtcs[mode];
    if (m && Array.isArray(m.codes)) for (const code of m.codes) index.push({ id: 'ev-dtc-' + mode + '-' + code, type: 'dtc', summary: label + ' DTC ' + code + ' reported by the supplied evidence', at: compact.dtcs.readAt || null });
  }
  for (const f of compact.freezeFrames.frames) {
    if (f.ok) index.push({ id: 'ev-freeze-' + (f.dtc || 'frame'), type: 'freeze', summary: 'Freeze frame for ' + (f.dtc || 'code') + ' with ' + f.readings.length + ' reading(s)', at: evidence.freezeFrames.at || null });
  }
  if (compact.confirmations.length) index.push({ id: 'ev-confirmation', type: 'confirmation', summary: compact.confirmations.length + ' user-recorded measured test(s)', at: compact.confirmations[compact.confirmations.length - 1].at });
  compact.evidenceIndex = index.slice(0, 48);
  return compact;
}

async function callKeylessAi({ evidence, fetchImpl, timeoutMs = 50000, queue = null, env = process.env }) {
  const messages = [
    { role: 'system', content: KEYLESS_SYSTEM_PROMPT },
    { role: 'user', content: 'EVIDENCE_JSON:\n' + JSON.stringify(compactKeylessEvidence(evidence)) },
  ];
  const promptChars = messages.reduce((n, m) => n + m.content.length, 0);
  if (promptChars > KEYLESS_MAX_PROMPT_CHARS) {
    throw new HttpError(413, 'AI_PROMPT_TOO_LARGE', 'The session evidence is too large for the free keyless providers (16,000-character prompt limit). Trim the evidence or choose a keyed provider.', { promptChars, limit: 16000 });
  }
  const providers = selectKeylessProviders(env);
  if (!providers.length) throw new HttpError(503, 'AI_KEYLESS_DISABLED', 'No keyless AI provider is enabled. Select one in Settings or configure AI_KEYLESS_PROVIDERS.');
  const maxRetries = Math.max(0, Math.min(2, Number(env.AI_MAX_RETRIES ?? 1)));
  const retryDelayMs = Math.max(0, Math.min(2000, Number(env.AI_RETRY_DELAY_MS ?? 250)));
  const delay = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
  const execute = async () => {
    const failures = [];
    let rateLimited = null;
    for (const provider of providers) {
      let done = false;
      for (let attempt = 0; attempt <= maxRetries && !done; attempt += 1) {
        const startedAt = Date.now();
        try {
          const res = await fetchWithTimeout(fetchImpl, provider.url, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
            body: JSON.stringify({ model: provider.model, messages, temperature: 0.2, response_format: { type: 'json_object' } }),
          }, timeoutMs);
          const text = await res.text().catch(() => '');
          if (!res.ok) {
            const parsedError = (() => { try { return JSON.parse(text); } catch (err) { return null; } })();
            const retryHeader = res.headers && typeof res.headers.get === 'function' ? res.headers.get('retry-after') : (res.headers ? res.headers['retry-after'] : null);
            const retryBody = parsedError && parsedError.error ? (parsedError.error.retry_after ?? parsedError.error.retryAfter) : null;
            const retryAfterSeconds = Number(retryHeader ?? retryBody) || null;
            const failure = { provider: provider.id, model: provider.model, status: res.status, retryAfterSeconds, message: cleanText(text, 300), attempts: attempt + 1, durationMs: Date.now() - startedAt };
            if (res.status === 402 || res.status === 429) {
              failures.push({ ...failure, kind: 'rate_limited', code: 'AI_RATE_LIMITED' });
              if (!rateLimited) rateLimited = failure;
              done = true;
              continue;
            }
            if (res.status >= 500 && attempt < maxRetries) {
              failures.push({ ...failure, kind: 'retry', code: 'AI_UPSTREAM_ERROR' });
              await delay(retryDelayMs);
              continue;
            }
            failures.push({ ...failure, kind: res.status === 413 ? 'prompt_too_large' : 'provider_error', code: res.status === 413 ? 'AI_PROMPT_TOO_LARGE' : 'AI_UPSTREAM_ERROR' });
            done = true;
            continue;
          }
          let payload;
          try { payload = JSON.parse(text); } catch (err) {
            failures.push({ provider: provider.id, model: provider.model, status: 200, kind: 'invalid_json', code: 'AI_INVALID_RESPONSE', message: 'The provider response was not JSON.', attempts: attempt + 1, durationMs: Date.now() - startedAt });
            done = true;
            continue;
          }
          const content = payload && payload.choices && payload.choices[0] && payload.choices[0].message ? payload.choices[0].message.content : null;
          let analysis;
          try { analysis = parseJsonFromModel(content); } catch (err) {
            failures.push({ provider: provider.id, model: provider.model, status: 200, kind: 'invalid_content', code: 'AI_INVALID_RESPONSE', message: 'The provider did not return a valid JSON object.', attempts: attempt + 1, durationMs: Date.now() - startedAt });
            done = true;
            continue;
          }
          const shape = validateAiObject(analysis);
          if (!shape.ok) {
            failures.push({ provider: provider.id, model: provider.model, status: 200, kind: 'invalid_shape', code: 'AI_INVALID_RESPONSE', message: shape.error, attempts: attempt + 1, durationMs: Date.now() - startedAt });
            done = true;
            continue;
          }
          let host = '';
          try { host = new URL(provider.url).hostname; } catch (err) { host = ''; }
          return {
            ok: true,
            source: 'online_ai_keyless',
            provider: { mode: 'keyless-' + provider.id, id: provider.id, host, model: provider.model, note: provider.note },
            model: provider.model,
            generatedAt: new Date().toISOString(),
            analysis,
            usage: payload.usage || null,
            promptChars,
            providerAttempts: [...failures, { provider: provider.id, model: provider.model, status: 200, kind: 'ok', attempts: attempt + 1, durationMs: Date.now() - startedAt }],
            note: 'Real online AI provider response. Model output is a hypothesis aid; the browser enforces that confirmed=true requires a user-recorded measured test and service limit.',
          };
        } catch (err) {
          const timedOut = err && err.name === 'AbortError';
          const failure = { provider: provider.id, model: provider.model, status: timedOut ? 'TIMEOUT' : 'NETWORK_ERROR', kind: timedOut ? 'timeout' : 'network_error', code: timedOut ? 'AI_TIMEOUT' : 'AI_UPSTREAM_ERROR', message: cleanText(err && err.message ? err.message : String(err), 300), attempts: attempt + 1, durationMs: Date.now() - startedAt };
          if (!timedOut && attempt < maxRetries) {
            failures.push({ ...failure, kind: 'retry' });
            await delay(retryDelayMs);
            continue;
          }
          failures.push(failure);
          done = true;
        }
      }
    }
    if (rateLimited && failures.some((f) => f.kind === 'rate_limited')) {
      throw new HttpError(429, 'AI_RATE_LIMITED', 'All configured keyless AI providers are currently rate-limited. Wait for the next free slot or enter a provider key in Settings.', { providers: failures.filter((f) => f.kind === 'rate_limited'), retryAfterSeconds: rateLimited.retryAfterSeconds });
    }
    if (failures.some((f) => f.code === 'AI_PROMPT_TOO_LARGE')) {
      throw new HttpError(413, 'AI_PROMPT_TOO_LARGE', 'A keyless provider refused the prompt as too large.', { providers: failures });
    }
    if (failures.some((f) => f.kind === 'timeout')) throw new HttpError(504, 'AI_TIMEOUT', 'The keyless AI providers did not answer in time.', { providers: failures });
    throw new HttpError(502, 'AI_UPSTREAM_ERROR', 'No configured keyless AI provider returned a valid analysis.', { providers: failures });
  };
  return queue ? queue(execute) : execute();
}

function vpicUrl(vin) {
  return 'https://vpic.nhtsa.dot.gov/api/vehicles/DecodeVinValuesExtended/' + encodeURIComponent(vin) + '?format=json';
}

async function decodeVinOnline(vin, fetchImpl) {
  const url = vpicUrl(vin);
  let res;
  try { res = await fetchWithTimeout(fetchImpl, url, { headers: { Accept: 'application/json', 'User-Agent': 'obd-ai-diagnostics/2.0' } }, 12000); }
  catch (err) { throw new HttpError(502, 'VPIC_UNAVAILABLE', 'NHTSA vPIC could not be reached.', { message: cleanText(err && err.name === 'AbortError' ? 'timeout' : (err && err.message ? err.message : String(err)), 200) }); }
  if (!res.ok) throw new HttpError(502, 'VPIC_UNAVAILABLE', 'NHTSA vPIC returned HTTP ' + res.status + '.');
  let data;
  try { data = await res.json(); } catch (err) { throw new HttpError(502, 'VPIC_INVALID_RESPONSE', 'NHTSA vPIC returned a non-JSON response.'); }
  const row = data && Array.isArray(data.Results) ? data.Results[0] : null;
  const keys = ['Make', 'Model', 'ModelYear', 'Series', 'Trim', 'BodyClass', 'VehicleType', 'EngineCylinders', 'DisplacementL', 'EngineHP', 'FuelTypePrimary', 'PlantCountry', 'ErrorCode', 'ErrorText'];
  const decoded = {};
  if (row) for (const key of keys) decoded[key] = cleanText(row[key], 120) || null;
  const errorCode = decoded.ErrorCode || '0';
  const source = {
    id: 'nhtsa-vpic',
    title: 'NHTSA vPIC VIN decode',
    url,
    provider: 'NHTSA vPIC',
    retrievedAt: new Date().toISOString(),
    licence: 'US Government public data (NHTSA vPIC API)',
    note: 'Decoded from the VIN by NHTSA vPIC. It is not an ECU confirmation or a compatibility claim.',
  };
  if (!row || errorCode !== '0') {
    return { ok: true, decoded: errorCode === '0' ? decoded : null, source, retrievedAt: source.retrievedAt, note: 'NHTSA vPIC did not fully decode this VIN' + (decoded.ErrorText ? ': ' + decoded.ErrorText : '.') + ' No vehicle data is invented.' };
  }
  return { ok: true, decoded, source, retrievedAt: source.retrievedAt, note: null };
}

function cleanResultSnippet(text, max = 360) {
  return cleanText(String(text || '').replace(/<[^>]+>/g, ' '), max);
}

function queryFromPayload(payload) {
  const parts = [];
  if (payload.query) parts.push(cleanText(payload.query, 220));
  const vehicle = payload.vehicle && typeof payload.vehicle === 'object' ? payload.vehicle : null;
  if (vehicle) {
    const v = [vehicle.make, vehicle.model, vehicle.modelYear || vehicle.year].map((x) => cleanText(x, 40)).filter(Boolean).join(' ');
    if (v) parts.push(v);
  }
  const dtcs = Array.isArray(payload.dtcs) ? payload.dtcs.map((c) => cleanText(c, 8).toUpperCase()).filter((c) => /^[PCBU][0-9A-F]{4}$/.test(c)).slice(0, 6) : [];
  if (dtcs.length) parts.push('OBD-II ' + dtcs.join(' '));
  return cleanText(parts.join(' · '), 260);
}

export function classifyKnowledgeQuery(payload) {
  const dtcs = Array.isArray(payload && payload.dtcs) ? payload.dtcs.map((c) => cleanText(c, 8).toUpperCase()).filter((c) => /^[PCBU][0-9A-F]{4}$/.test(c)).slice(0, 8) : [];
  const vin = payload && payload.vin ? String(payload.vin).trim().toUpperCase() : null;
  const vehicle = payload && payload.vehicle && typeof payload.vehicle === 'object' ? payload.vehicle : null;
  const q = cleanText(payload && payload.query, 220);
  const hasVehicle = Boolean(vehicle && (cleanText(vehicle.make, 40) || cleanText(vehicle.model, 40) || validYear(vehicle.modelYear ?? vehicle.year)));
  if (vin) return { type: 'vin_decode', labels: ['VIN decode', 'vehicle information'], dtcs, hasVin: true, hasVehicle, hasQuery: Boolean(q), note: 'VIN decode is vehicle information, not proof of complete compatibility.' };
  if (dtcs.length) return { type: 'dtc_diagnostic', labels: ['DTC definition', 'diagnostic procedure', 'sensor evidence'], dtcs, hasVin: false, hasVehicle, hasQuery: Boolean(q), note: 'Stored/pending/permanent codes are ECU statuses, not confirmed faults.' };
  if (hasVehicle) return { type: 'vehicle_information', labels: ['vehicle information', 'recalls', 'technical documentation'], dtcs, hasVin: false, hasVehicle: true, hasQuery: Boolean(q) };
  if (q && /(rough|idle|misfire|stall|noise|knock|smoke|overheat|coolant|oil pressure|brake|shudder|vibrat|hesitat|warning|code|sensor|dtc|obd|uds)/i.test(q)) {
    return { type: 'symptom_diagnostic', labels: ['symptom', 'DTC', 'sensor evidence', 'diagnostic test'], dtcs, hasVin: false, hasVehicle, hasQuery: true };
  }
  if (q) return { type: 'technical_query', labels: ['technical documentation', 'vehicle information'], dtcs, hasVin: false, hasVehicle, hasQuery: true };
  return { type: 'general', labels: [], dtcs, hasVin: false, hasVehicle, hasQuery: false };
}

function providerReliability(provider) {
  const p = String(provider || '').toLowerCase();
  if (p.includes('nhtsa') || p.includes('vpic') || p.includes('recall')) return { level: 'high', basis: 'Official US government NHTSA public API.' };
  if (p.includes('wikipedia')) return { level: 'medium', basis: 'Tertiary encyclopedia with citations; not an OEM document.' };
  if (p.includes('duckduckgo')) return { level: 'medium', basis: 'Public instant-answer/search snippet; verify the cited page.' };
  if (p.includes('tavily') || p.includes('brave')) return { level: 'unrated', basis: 'Third-party search provider; source page must be checked.' };
  return { level: 'unrated', basis: 'Provider reliability is not classified.' };
}

function lexicalRelevance(query, source) {
  const text = [source.title, source.snippet].filter(Boolean).join(' ').toLowerCase();
  const terms = String(query || '').toLowerCase().split(/[^a-z0-9]+/).filter((t) => t.length >= 3);
  if (!terms.length) return { level: 'unrated', basis: 'No query text was supplied.' };
  const unique = [...new Set(terms)];
  const hits = unique.filter((t) => text.includes(t)).length;
  if (hits >= 2) return { level: 'high', basis: hits + ' query terms matched the returned title/snippet.' };
  if (hits === 1) return { level: 'medium', basis: 'One query term matched the returned title/snippet.' };
  return { level: 'low', basis: 'No query term matched the returned title/snippet.' };
}

export function validateSource(source) {
  const reasons = [];
  if (!source || typeof source !== 'object') return { valid: false, reasons: ['Source is not an object.'] };
  if (!source.title || !String(source.title).trim()) reasons.push('Title is missing.');
  if (!source.url) reasons.push('URL is missing.');
  else {
    let url = null;
    try { url = new URL(source.url); } catch (err) { url = null; }
    if (!url) reasons.push('URL is not valid.');
    else if (url.protocol !== 'https:') reasons.push('URL is not HTTPS.');
    else if (['localhost', '127.0.0.1', '::1'].includes(url.hostname)) reasons.push('URL is local, not online.');
  }
  if (!source.provider || !String(source.provider).trim()) reasons.push('Provider is missing.');
  if (!source.retrievedAt || Number.isNaN(new Date(source.retrievedAt).getTime())) reasons.push('A valid retrieval timestamp is missing.');
  return { valid: reasons.length === 0, reasons };
}

export function detectSourceConflicts(sources) {
  const byUnit = new Map();
  for (const s of sources || []) {
    const text = [s.title, s.snippet].filter(Boolean).join(' ');
    const pattern = /(-?\d+(?:\.\d+)?)\s*(°C|kPa|rpm|km\/h|MPa|bar|psi|\bV\b)/gi;
    let m;
    while ((m = pattern.exec(text))) {
      const unit = m[2].replace(/\s+/g, '').replace('°C', '°C').toUpperCase();
      const key = unit.toLowerCase();
      if (!byUnit.has(key)) byUnit.set(key, []);
      byUnit.get(key).push({ id: s.id || s.url, title: s.title, url: s.url, value: Number(m[1]), unit: m[2], snippet: cleanResultSnippet(s.snippet || s.title || '', 180) });
    }
  }
  const conflicts = [];
  for (const [unit, items] of byUnit) {
    const distinct = [...new Set(items.map((i) => i.value))];
    if (distinct.length < 2) continue;
    let overlaps = false;
    for (let i = 0; i < items.length && !overlaps; i += 1) {
      for (let j = i + 1; j < items.length; j += 1) {
        const a = String(items[i].snippet || '').toLowerCase().split(/\W+/).filter((w) => w.length >= 4);
        const b = String(items[j].snippet || '').toLowerCase().split(/\W+/).filter((w) => w.length >= 4);
        const shared = a.filter((w) => b.includes(w)).length;
        if (shared >= 2 && items[i].value !== items[j].value) overlaps = true;
      }
    }
    if (overlaps) {
      const displayUnit = items[0] && items[0].unit ? items[0].unit : unit;
      conflicts.push({ unit: displayUnit, values: distinct, sources: items.slice(0, 6), note: 'The returned snippets state different ' + displayUnit + ' values in a similar context. Treat this as a potential conflict to verify in the cited pages, not a resolved fact.' });
    }
  }
  return conflicts;
}

export function rankAndAnnotateSources(sources, query, warnings = []) {
  const annotated = [];
  for (const s of sources) {
    const validation = validateSource(s);
    if (!validation.valid) {
      warnings.push('A returned source failed validation (' + validation.reasons.join(' ') + ') and is marked invalid.');
    }
    annotated.push({
      ...s,
      validation,
      reliability: providerReliability(s.provider),
      relevance: lexicalRelevance(query, s),
      evidence: { excerpt: cleanResultSnippet(s.snippet || s.title || '', 280), retrieval: s.retrievedAt || null, provider: s.provider || null, sourceUrl: s.url || null },
    });
  }
  const order = { high: 3, medium: 2, low: 1, unrated: 0 };
  annotated.sort((a, b) => (order[b.reliability.level] - order[a.reliability.level]) || (order[b.relevance.level] - order[a.relevance.level]));
  const conflicts = detectSourceConflicts(annotated);
  return { sources: annotated, conflicts };
}

async function retrieveKnowledge(payload, { fetchImpl, env }) {
  const vin = payload.vin ? String(payload.vin).trim().toUpperCase() : null;
  if (vin && !validVin(vin)) throw new HttpError(400, 'INVALID_VIN', 'VIN must be 17 characters using VIN letters/digits (no I, O or Q).');
  const vehicle = payload.vehicle && typeof payload.vehicle === 'object' ? payload.vehicle : null;
  const make = vehicle ? cleanText(vehicle.make, 64) : '';
  const modelName = vehicle ? cleanText(vehicle.model, 64) : '';
  const year = vehicle ? validYear(vehicle.modelYear ?? vehicle.year) : null;
  const query = queryFromPayload({ ...payload, vin: undefined });
  if (!query && !vin && !(make && modelName && year)) throw new HttpError(400, 'QUERY_REQUIRED', 'Provide a search query, a VIN, or a vehicle make/model/year to retrieve online sources.');
  const providers = [];
  const sources = [];
  const warnings = [];
  const tasks = [];

  if (vin) {
    tasks.push((async () => {
      try {
        const decoded = await decodeVinOnline(vin, fetchImpl);
        providers.push({ id: 'nhtsa-vpic', status: 'ok', note: decoded.note || 'VIN decoded by NHTSA vPIC.' });
        if (decoded.source) sources.push(decoded.source);
        if (decoded.decoded) {
          const d = decoded.decoded;
          const summary = ['Make: ' + (d.Make || '—'), 'Model: ' + (d.Model || '—'), 'Year: ' + (d.ModelYear || '—'), 'Body: ' + (d.BodyClass || '—'), 'Engine: ' + [d.EngineHP, d.DisplacementL ? d.DisplacementL + ' L' : null, d.EngineCylinders ? d.EngineCylinders + ' cyl' : null].filter(Boolean).join(', ')].join(' · ');
          sources.push({ id: 'vpic-decoded-' + vin, title: 'NHTSA vPIC decoded values for this VIN', url: vpicUrl(vin), provider: 'NHTSA vPIC', retrievedAt: decoded.retrievedAt, snippet: summary, licence: 'US Government public data (NHTSA vPIC API)' });
          if (d.Make && d.Model && d.ModelYear) {
            const recallUrl = 'https://api.nhtsa.gov/recalls/recallsByVehicle?make=' + encodeURIComponent(d.Make) + '&model=' + encodeURIComponent(d.Model) + '&modelYear=' + encodeURIComponent(d.ModelYear);
            try {
              const rr = await fetchWithTimeout(fetchImpl, recallUrl, { headers: { Accept: 'application/json', 'User-Agent': 'obd-ai-diagnostics/2.0' } }, 12000);
              if (!rr.ok) throw new Error('HTTP ' + rr.status);
              const rdata = await rr.json();
              const recalls = Array.isArray(rdata.results) ? rdata.results.slice(0, 5) : [];
              providers.push({ id: 'nhtsa-recalls', status: recalls.length ? 'ok' : 'ok', note: recalls.length ? recalls.length + ' recall records returned.' : 'No recall records were returned for this decoded vehicle.' });
              for (const rec of recalls) {
                sources.push({
                  id: 'nhtsa-recall-' + cleanText(rec.NHTSACampaignNumber || rec.NHTSACampaignNumber || rec.NHTSACampaignNumber || 'record', 30),
                  title: cleanText(rec.Component || 'NHTSA recall', 120),
                  url: recallUrl,
                  provider: 'NHTSA recalls',
                  retrievedAt: new Date().toISOString(),
                  snippet: cleanResultSnippet([rec.Summary, rec.Remedy ? 'Remedy: ' + rec.Remedy : ''].filter(Boolean).join(' '), 420),
                  licence: 'US Government public data (NHTSA recalls API)',
                });
              }
            } catch (err) {
              providers.push({ id: 'nhtsa-recalls', status: 'error', note: cleanText(err && err.name === 'AbortError' ? 'timeout' : (err && err.message ? err.message : String(err)), 160) });
              warnings.push('NHTSA recalls could not be retrieved; no recall evidence was added.');
            }
          }
        } else {
          warnings.push(decoded.note || 'NHTSA vPIC did not fully decode the VIN.');
        }
      } catch (err) {
        providers.push({ id: 'nhtsa-vpic', status: 'error', note: cleanText(err && err.name === 'AbortError' ? 'timeout' : (err && err.message ? err.message : String(err)), 160) });
        warnings.push('NHTSA vPIC VIN decode failed; no decoded vehicle values were added.');
      }
    })());
  } else if (make && modelName && year) {
    tasks.push((async () => {
      const recallUrl = 'https://api.nhtsa.gov/recalls/recallsByVehicle?make=' + encodeURIComponent(make) + '&model=' + encodeURIComponent(modelName) + '&modelYear=' + encodeURIComponent(year);
      try {
        const rr = await fetchWithTimeout(fetchImpl, recallUrl, { headers: { Accept: 'application/json', 'User-Agent': 'obd-ai-diagnostics/2.0' } }, 12000);
        if (!rr.ok) throw new Error('HTTP ' + rr.status);
        const rdata = await rr.json();
        const recalls = Array.isArray(rdata.results) ? rdata.results.slice(0, 5) : [];
        providers.push({ id: 'nhtsa-recalls', status: 'ok', note: recalls.length ? recalls.length + ' recall records returned.' : 'No recall records were returned.' });
        for (const rec of recalls) sources.push({
          id: 'nhtsa-recall-' + cleanText(rec.NHTSACampaignNumber || 'record', 30),
          title: cleanText(rec.Component || 'NHTSA recall', 120),
          url: recallUrl,
          provider: 'NHTSA recalls',
          retrievedAt: new Date().toISOString(),
          snippet: cleanResultSnippet([rec.Summary, rec.Remedy ? 'Remedy: ' + rec.Remedy : ''].filter(Boolean).join(' '), 420),
          licence: 'US Government public data (NHTSA recalls API)',
        });
      } catch (err) {
        providers.push({ id: 'nhtsa-recalls', status: 'error', note: cleanText(err && err.name === 'AbortError' ? 'timeout' : (err && err.message ? err.message : String(err)), 160) });
        warnings.push('NHTSA recalls could not be retrieved.');
      }
    })());
  } else {
    providers.push({ id: 'nhtsa-recalls', status: 'skipped', note: 'No verified make/model/year (or VIN) was supplied.' });
  }

  if (query) {
    tasks.push((async () => {
      const wikiUrl = 'https://en.wikipedia.org/w/api.php?action=query&list=search&srsearch=' + encodeURIComponent(query) + '&srlimit=5&format=json&origin=*';
      try {
        const wr = await fetchWithTimeout(fetchImpl, wikiUrl, { headers: { Accept: 'application/json', 'User-Agent': 'obd-ai-diagnostics/2.0' } }, 12000);
        if (!wr.ok) throw new Error('HTTP ' + wr.status);
        const wdata = await wr.json();
        const hits = wdata && wdata.query && Array.isArray(wdata.query.search) ? wdata.query.search : [];
        providers.push({ id: 'wikipedia', status: 'ok', note: hits.length ? hits.length + ' Wikipedia search results.' : 'No Wikipedia search results.' });
        for (const hit of hits.slice(0, 5)) {
          const title = cleanText(hit.title, 140);
          sources.push({
            id: 'wikipedia-' + cleanText(hit.pageid || title, 30),
            title: 'Wikipedia — ' + title,
            url: 'https://en.wikipedia.org/wiki/' + encodeURIComponent(title.replace(/ /g, '_')),
            provider: 'Wikipedia',
            retrievedAt: new Date().toISOString(),
            snippet: cleanResultSnippet(hit.snippet, 360),
            licence: 'Wikipedia text CC BY-SA 4.0 (facts used with attribution to the article URL)',
          });
        }
      } catch (err) {
        providers.push({ id: 'wikipedia', status: 'error', note: cleanText(err && err.name === 'AbortError' ? 'timeout' : (err && err.message ? err.message : String(err)), 160) });
        warnings.push('Wikipedia search failed; no Wikipedia sources were added.');
      }
    })());
    tasks.push((async () => {
      const ddgUrl = 'https://api.duckduckgo.com/?q=' + encodeURIComponent(query) + '&format=json&no_html=1&skip_disambig=1';
      try {
        const dr = await fetchWithTimeout(fetchImpl, ddgUrl, { headers: { Accept: 'application/json', 'User-Agent': 'obd-ai-diagnostics/2.0' } }, 12000);
        if (!dr.ok) throw new Error('HTTP ' + dr.status);
        const ddata = await dr.json();
        const found = [];
        if (ddata && ddata.AbstractText && ddata.AbstractURL) found.push({ title: ddata.Heading || 'DuckDuckGo abstract', url: ddata.AbstractURL, snippet: ddata.AbstractText });
        for (const topic of Array.isArray(ddata.RelatedTopics) ? ddata.RelatedTopics.slice(0, 5) : []) {
          if (topic && topic.FirstURL && topic.Text) found.push({ title: topic.Text.slice(0, 140), url: topic.FirstURL, snippet: topic.Text });
          else if (topic && Array.isArray(topic.Topics)) for (const sub of topic.Topics.slice(0, 2)) if (sub.FirstURL && sub.Text) found.push({ title: sub.Text.slice(0, 140), url: sub.FirstURL, snippet: sub.Text });
        }
        providers.push({ id: 'duckduckgo', status: 'ok', note: found.length ? found.length + ' DuckDuckGo instant answers.' : 'No DuckDuckGo instant answers.' });
        for (const hit of found.slice(0, 5)) sources.push({
          id: 'duckduckgo-' + cleanText(hit.url, 50),
          title: cleanText(hit.title, 140),
          url: hit.url,
          provider: 'DuckDuckGo Instant Answer API',
          retrievedAt: new Date().toISOString(),
          snippet: cleanResultSnippet(hit.snippet, 360),
          licence: 'See the cited page; DuckDuckGo API supplies the link and snippet.',
        });
      } catch (err) {
        providers.push({ id: 'duckduckgo', status: 'error', note: cleanText(err && err.name === 'AbortError' ? 'timeout' : (err && err.message ? err.message : String(err)), 160) });
        warnings.push('DuckDuckGo instant answers failed; no DuckDuckGo sources were added.');
      }
    })());
    if (env.TAVILY_API_KEY) {
      tasks.push((async () => {
        try {
          const tr = await fetchWithTimeout(fetchImpl, 'https://api.tavily.com/search', {
            method: 'POST', headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
            body: JSON.stringify({ api_key: env.TAVILY_API_KEY, query, max_results: 5, search_depth: 'basic' }),
          }, 15000);
          if (!tr.ok) throw new Error('HTTP ' + tr.status);
          const tdata = await tr.json();
          const results = Array.isArray(tdata.results) ? tdata.results.slice(0, 5) : [];
          providers.push({ id: 'tavily', status: 'ok', note: results.length + ' Tavily results.' });
          for (const r of results) sources.push({
            id: 'tavily-' + cleanText(r.url, 60), title: cleanText(r.title, 140), url: r.url, provider: 'Tavily search',
            retrievedAt: new Date().toISOString(), snippet: cleanResultSnippet(r.content, 420), licence: 'See the cited page.',
          });
        } catch (err) {
          providers.push({ id: 'tavily', status: 'error', note: cleanText(err && err.name === 'AbortError' ? 'timeout' : (err && err.message ? err.message : String(err)), 160) });
          warnings.push('Tavily search failed; no Tavily sources were added.');
        }
      })());
    } else providers.push({ id: 'tavily', status: 'skipped', note: 'TAVILY_API_KEY is not configured on the server.' });
    if (env.BRAVE_SEARCH_API_KEY) {
      tasks.push((async () => {
        try {
          const br = await fetchWithTimeout(fetchImpl, 'https://api.search.brave.com/res/v1/web/search?q=' + encodeURIComponent(query) + '&count=5', {
            headers: { Accept: 'application/json', 'X-Subscription-Token': env.BRAVE_SEARCH_API_KEY },
          }, 15000);
          if (!br.ok) throw new Error('HTTP ' + br.status);
          const bdata = await br.json();
          const results = bdata && bdata.web && Array.isArray(bdata.web.results) ? bdata.web.results.slice(0, 5) : [];
          providers.push({ id: 'brave', status: 'ok', note: results.length + ' Brave results.' });
          for (const r of results) sources.push({
            id: 'brave-' + cleanText(r.url, 60), title: cleanText(r.title, 140), url: r.url, provider: 'Brave Search',
            retrievedAt: new Date().toISOString(), snippet: cleanResultSnippet(r.description, 420), licence: 'See the cited page.',
          });
        } catch (err) {
          providers.push({ id: 'brave', status: 'error', note: cleanText(err && err.name === 'AbortError' ? 'timeout' : (err && err.message ? err.message : String(err)), 160) });
          warnings.push('Brave Search failed; no Brave sources were added.');
        }
      })());
    } else providers.push({ id: 'brave', status: 'skipped', note: 'BRAVE_SEARCH_API_KEY is not configured on the server.' });
  } else {
    providers.push({ id: 'wikipedia', status: 'skipped', note: 'No query text was supplied.' });
    providers.push({ id: 'duckduckgo', status: 'skipped', note: 'No query text was supplied.' });
  }

  await Promise.all(tasks);
  const seen = new Set();
  const unique = [];
  for (const s of sources) {
    const key = s.url || s.id;
    if (!key || seen.has(key)) continue;
    seen.add(key);
    unique.push(s);
  }
  const classification = classifyKnowledgeQuery(payload);
  const ranked = rankAndAnnotateSources(unique, query, warnings);
  const annotated = ranked.sources;
  const conflicts = ranked.conflicts;
  const okProviders = providers.filter((p) => p.status === 'ok' && p.id !== 'skipped');
  const errors = providers.filter((p) => p.status === 'error');
  if (!annotated.length && errors.length) warnings.push('No online source could be retrieved. The product says so instead of inventing one.');
  if (conflicts.length) warnings.push('Potential conflict detected across ' + conflicts.length + ' unit value(s); it requires citation checks and is not resolved automatically.');
  const reliabilityCounts = {};
  for (const s of annotated) reliabilityCounts[s.reliability.level] = (reliabilityCounts[s.reliability.level] || 0) + 1;
  return {
    ok: true,
    online: annotated.length > 0,
    classification,
    query: query || null,
    vin: vin || null,
    vehicle: make && modelName && year ? { make, model: modelName, modelYear: year } : null,
    retrievedAt: new Date().toISOString(),
    providers,
    sources: annotated,
    sourceQuality: { countsByReliability: reliabilityCounts, validated: annotated.filter((s) => s.validation.valid).length, invalid: annotated.filter((s) => !s.validation.valid).length, conflicts: conflicts.length },
    conflicts,
    warnings,
    note: annotated.length ? 'Retrieved sources are ranked by provider reliability and lexical relevance, with URL, retrieval timestamp, validation, excerpt and any potential conflict. Verify each cited page before relying on it.' : 'No online sources were retrieved in this request; the UI must show that state.',
  };
}

function contentTypeFor(file) {
  const ext = path.extname(file).toLowerCase();
  return {
    '.html': 'text/html; charset=utf-8', '.htm': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.mjs': 'text/javascript; charset=utf-8',
    '.css': 'text/css; charset=utf-8', '.json': 'application/json; charset=utf-8', '.svg': 'image/svg+xml', '.png': 'image/png', '.jpg': 'image/jpeg',
    '.jpeg': 'image/jpeg', '.webp': 'image/webp', '.ico': 'image/x-icon', '.wasm': 'application/wasm', '.txt': 'text/plain; charset=utf-8', '.md': 'text/markdown; charset=utf-8',
  }[ext] || 'application/octet-stream';
}

async function serveStatic(staticRoot, req, res, pathname) {
  let decoded;
  try { decoded = decodeURIComponent(pathname); } catch (err) { throw new HttpError(400, 'BAD_PATH', 'The URL path could not be decoded.'); }
  if (decoded.includes('\u0000')) throw new HttpError(400, 'BAD_PATH', 'The URL path contains a null byte.');
  const rel = decoded.replace(/^\/+/, '');
  let file = path.resolve(staticRoot, rel);
  const rootResolved = path.resolve(staticRoot);
  if (file !== rootResolved && !file.startsWith(rootResolved + path.sep)) throw new HttpError(403, 'FORBIDDEN', 'The requested path is outside the published site.');
  let stat;
  try { stat = await fsp.stat(file); } catch (err) { stat = null; }
  if (stat && stat.isDirectory()) {
    file = path.join(file, 'index.html');
    try { stat = await fsp.stat(file); } catch (err) { stat = null; }
  }
  if (!stat || !stat.isFile()) {
    const notFound = 'Not found\n';
    res.writeHead(404, { 'Content-Type': 'text/plain; charset=utf-8', 'Content-Length': Buffer.byteLength(notFound), ...securityHeaders(false) });
    res.end(notFound);
    return;
  }
  const headers = {
    'Content-Type': contentTypeFor(file),
    'Content-Length': stat.size,
    'Cache-Control': 'no-cache',
    ...securityHeaders(path.extname(file).toLowerCase() === '.html'),
  };
  if (req.method === 'HEAD') { res.writeHead(200, headers); res.end(); return; }
  res.writeHead(200, headers);
  fs.createReadStream(file).pipe(res);
}

export function createApp(options = {}) {
  const env = options.env || process.env;
  const fetchImpl = options.fetchImpl || globalThis.fetch;
  const staticRoot = options.distDir || (fs.existsSync(path.join(REPO_ROOT, 'dist')) ? path.join(REPO_ROOT, 'dist') : REPO_ROOT);
  const rateLimit = createRateLimiter();
  const aiBaseDefault = env.AI_BASE_URL || DEFAULT_AI_BASE;
  const aiModelDefault = env.AI_MODEL || DEFAULT_AI_MODEL;
  const aiTimeoutMs = Math.max(10, Number(env.AI_TIMEOUT_MS) || 50000);
  const keylessProviders = selectKeylessProviders(env);
  let keylessQueue = Promise.resolve();
  const enqueueKeyless = (task) => {
    const p = keylessQueue.then(task, task);
    keylessQueue = p.catch(() => {});
    return p;
  };

  const server = http.createServer(async (req, res) => {
    try {
      const url = new URL(req.url || '/', 'http://localhost');
      const pathname = url.pathname;
      if (pathname === '/api/health' && req.method === 'GET') {
        const hasEnvKey = Boolean(env.AI_API_KEY);
        sendJson(res, 200, {
          ok: true,
          product: 'OBD-II Online AI Diagnostics',
          version: '2.0.0',
          time: new Date().toISOString(),
          ai: {
            configuredOnServer: hasEnvKey,
            mode: 'openai-compatible',
            defaultModel: aiModelDefault,
            baseHost: (() => { try { return new URL(aiBaseDefault).hostname; } catch (err) { return null; } })(),
            keyEntry: 'Default: keyless Pollinations Classic (no key). Enter a provider key in Settings or set AI_API_KEY on the server.',
            keylessAvailable: keylessProviders.length > 0,
            keyless: {
              provider: keylessProviders.map((p) => p.name).join(' / ') || 'none enabled',
              host: keylessProviders.map((p) => { try { return new URL(p.url).hostname; } catch (err) { return ''; } }).filter(Boolean).join(', ') || null,
              model: keylessProviders.map((p) => p.model).join(' / ') || null,
              providers: keylessProviders.map((p) => ({ id: p.id, name: p.name, model: p.model, host: (() => { try { return new URL(p.url).hostname; } catch (err) { return null; } })(), note: p.note })),
              mode: 'keyless',
              maxPromptChars: 16000,
              note: 'Free keyless providers are tried in order; provider failures fail over to the next one. Pollinations Classic is rate-limited and its current model name is openai-fast; LLM7.io has an anonymous free allowance that may itself report quota_exceeded. No key is sent.',
            },
            note: hasEnvKey ? 'The server has an AI key. A key typed in the tab overrides it for this request only.' : 'No keyed provider key is set on the server; the UI defaults to the real keyless provider. Choosing a keyed provider without a key returns AI_KEY_MISSING.',
          },
          knowledge: {
            providers: ['NHTSA vPIC', 'NHTSA recalls', 'Wikipedia', 'DuckDuckGo', 'Tavily (optional)', 'Brave Search (optional)'],
            tavilyConfigured: Boolean(env.TAVILY_API_KEY),
            braveConfigured: Boolean(env.BRAVE_SEARCH_API_KEY),
          },
          hardwareValidation: 'Client-side: a real adapter session is required to record hardware validation. The server cannot create one.',
          staticRoot: path.basename(staticRoot),
        });
        return;
      }
      if (pathname === '/api/vehicle/decode') {
        if (req.method !== 'POST') throw new HttpError(405, 'METHOD_NOT_ALLOWED', 'Use POST for /api/vehicle/decode.');
        rateLimit('decode:' + clientKey(req), 60, 60000);
        const body = await readJsonBody(req);
        const vin = String(body.vin || '').trim().toUpperCase();
        if (!validVin(vin)) throw new HttpError(400, 'INVALID_VIN', 'VIN must be 17 characters using VIN letters/digits (no I, O or Q).');
        const result = await decodeVinOnline(vin, fetchImpl);
        sendJson(res, 200, result);
        return;
      }
      if (pathname === '/api/knowledge/search') {
        if (req.method !== 'POST') throw new HttpError(405, 'METHOD_NOT_ALLOWED', 'Use POST for /api/knowledge/search.');
        rateLimit('knowledge:' + clientKey(req), 60, 60000);
        const body = await readJsonBody(req);
        const result = await retrieveKnowledge(body, { fetchImpl, env });
        sendJson(res, 200, result);
        return;
      }
      if (pathname === '/api/ai/analyze') {
        if (req.method !== 'POST') throw new HttpError(405, 'METHOD_NOT_ALLOWED', 'Use POST for /api/ai/analyze.');
        rateLimit('ai:' + clientKey(req), 30, 60000);
        const evidence = validateEvidenceShape(await readJsonBody(req));
        const provider = cleanText(String(req.headers['x-ai-provider'] || '').trim().toLowerCase(), 24);
        if (provider === 'keyless') {
          const result = await callKeylessAi({ evidence, fetchImpl, timeoutMs: aiTimeoutMs, queue: enqueueKeyless, env });
          sendJson(res, 200, result);
          return;
        }
        const headerKey = String(req.headers['x-ai-key'] || '').trim();
        const apiKey = headerKey || String(env.AI_API_KEY || '').trim();
        const headerBase = String(req.headers['x-ai-base-url'] || '').trim();
        const baseUrl = configuredAiBase(env, headerBase);
        const model = cleanText(String(req.headers['x-ai-model'] || '').trim() || aiModelDefault, 80) || aiModelDefault;
        if (!apiKey) throw new HttpError(503, 'AI_KEY_MISSING', 'Online AI is not configured for the keyed provider. Enter an AI API key in Settings, set AI_API_KEY on the server, or choose the keyless provider.');
        const result = await callAi({ evidence, apiKey, baseUrl, model, fetchImpl, env, timeoutMs: aiTimeoutMs });
        sendJson(res, 200, result);
        return;
      }
      if (pathname.startsWith('/api/')) {
        sendJson(res, 404, { ok: false, error: { code: 'NOT_FOUND', message: 'Unknown API path.' } });
        return;
      }
      if (req.method !== 'GET' && req.method !== 'HEAD') {
        throw new HttpError(405, 'METHOD_NOT_ALLOWED', 'Static files support GET and HEAD.');
      }
      await serveStatic(staticRoot, req, res, pathname);
    } catch (err) {
      if (res.headersSent) { res.end(); return; }
      sendError(res, err || new Error('Unknown error'));
    }
  });
  server.requestTimeout = 90000;
  return server;
}

export async function start() {
  const port = Number(process.env.PORT || 8080);
  const host = process.env.HOST || '0.0.0.0';
  const server = createApp({});
  await new Promise((resolve, reject) => {
    server.once('error', reject);
    server.listen(port, host, resolve);
  });
  console.log('OBD-II diagnostics server listening on http://' + host + ':' + port);
  console.log('AI configured on server: ' + (process.env.AI_API_KEY ? 'yes' : 'no') + '; online knowledge retrieval is enabled.');
  const shutdown = () => server.close(() => process.exit(0));
  process.on('SIGTERM', shutdown);
  process.on('SIGINT', shutdown);
  return server;
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  start().catch((err) => { console.error(err); process.exit(1); });
}

export { validVin, queryFromPayload, validateAiObject };
