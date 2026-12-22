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
import crypto from 'node:crypto';
import fs from 'node:fs';
import fsp from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import {
  KEYED_PROVIDERS, KEYED_PROVIDER_IDS, providerById, providerPriority,
  providerKeyFor, providerModelFor, providerConfigured, providerRegistry,
} from './core/providers.mjs';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const REPO_ROOT = path.resolve(__dirname, '..', '..');
const PRODUCT_VERSION = '4.0.0';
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
  "hypotheses": [{"rank":1,"title":"...","dtcCode":"P0300 or null","system":"...","component":"...","cause":"...","severity":"info|caution|high","likelihood":"possible|likely|unlikely","classification":"CONFIRMED|STRONGLY_SUPPORTED|POSSIBLE|INSUFFICIENT_EVIDENCE","supportingEvidence":["ev-..."],"contradictingEvidence":["ev-... or empty"],"confirmingTest":"...","evidenceGaps":["..."],"confirmed":false,"professionalInspectionRequired":false,"safetyWarnings":["..."],"relatedComponents":["..."],"repairRecommendations":[{"title":"...","component":"...","requiresVerification":true,"safetyWarning":"..."}]}],
  "nextTests": [{"id":"...","title":"...","how":"...","obdRequest":"...","expected":"...","safety":"...","requiresConfirmation":false,"dtcCode":"P0300 or null"}],
  "repairPlan": [{"forHypothesis":[1],"title":"...","component":"...","evidence":["ev-..."],"confirmingTest":"...","toolsSkills":["..."],"repairMethod":"...","steps":["..."],"drivingRisk":"low|medium|high|unknown","drivingRiskReason":"...","expectedResult":"...","requiresConfirmation":true}],
  "knowledgeGaps": ["..."],
  "sourcesUsed": [{"id":"source id from supplied sources","url":"https://..."}],
  "limitations": ["..."],
  "confirmedFacts": ["..."],
  "safetyWarnings": ["..."],
  "relatedComponents": ["..."],
  "professionalInspectionRequired": false
}

Rules:
1. Use only evidence IDs that appear in the supplied evidenceIndex. Never cite a PID, DTC, freeze frame, VIN or source that is not in the evidence.
2. A stored/pending/permanent DTC is an ECU status, not a confirmed component failure. A missing answer (NO DATA / unsupported) is not zero.
3. Every hypothesis starts confirmed:false. Set confirmed:true ONLY if a user-recorded confirmation test is present in evidence.confirmations with a measured value and a service limit. Clearing a DTC is never proof of a repair. Do not use a numerical confidence percentage; use the evidence classification (CONFIRMED, STRONGLY_SUPPORTED, POSSIBLE, INSUFFICIENT_EVIDENCE), supportingEvidence and contradictingEvidence. The browser derives the final classification from evidence IDs and user confirmation.
4. Possible causes are possibilities. Rank them with evidence and an evidence classification, and name the next test that could confirm or reject each one. Do not give dangerous repair instructions without a confirming test and safety note.
5. Only cite sources supplied in knowledgeSources, with their source id or URL. If no online sources were supplied, say so and list it in knowledgeGaps; do not make up a source.
6. Respect the simulator label: if transport.isSimulator is true, the data are from a simulator, not a real vehicle. Do not call it hardware validation.
7. Only recommend OBD commands that the evidence says are supported (protocol, supported PIDs, mode read status, adapter). Mode 04 clear requires explicit user confirmation and voltage >= 12.0 V.
8. Analyze only the actual supplied vehicle/ECU evidence: make, model, year, engine/VIN where present, DTC codes, freeze frames, live sensor values and operating conditions. Never invent a sensor reading, a vehicle, an engine, a VIN, a DTC, a service limit or a source. Distinguish confirmed facts (only from a user-recorded measured test with a service limit), probable causes and unverified hypotheses. A severity (info/caution/high), confidenceScore (0–1), relatedComponents, safetyWarnings, professionalInspectionRequired and repairRecommendations are triage/hypothesis aids; they do not confirm a failure. Recommend replacing an expensive part only after a confirming measured test. If the evidence is insufficient, say what is missing instead of guessing.`;

// Pollinations Classic has a free text API with a 16,000-character prompt
// limit. Keep the evidence compact (summary fields, no large raw streams) so a
// real online analysis still fits when the free keyless provider is selected.
const KEYLESS_SYSTEM_PROMPT = `You are the online reasoning stage of an OBD-II diagnostics product. Use ONLY the supplied evidence JSON and knowledgeSources. Never invent a vehicle, measurement, sensor reading, DTC, service limit, URL or confirmation. A stored/pending/permanent DTC is an ECU status, not a confirmed fault. Every hypothesis starts confirmed:false and only a user-recorded measured value with a service limit in evidence.confirmations can confirm one. Clearing is not a repair. Analyze actual supplied vehicle make/model/year/engine/VIN (where present), DTCs, freeze-frame data, live sensor values and operating conditions. Rank possible causes with supportingEvidence, contradictingEvidence, an evidence classification (CONFIRMED|STRONGLY_SUPPORTED|POSSIBLE|INSUFFICIENT_EVIDENCE), a confirming test and gaps. Add triage severity (info|caution|high), professionalInspectionRequired, safetyWarnings, relatedComponents and repairRecommendations (only recommend an expensive part after a confirming measured test), but do not use an AI numerical confidence percentage as a substitute for evidence: the browser derives a deterministic evidence-weighted confidenceScore. Respect transport.isSimulator and never call it hardware validation. Recommend only supported read/OBD commands; Mode 04 needs explicit user confirmation and voltage >=12.0 V. Distinguish confirmed facts, probable causes and unverified hypotheses; if evidence is insufficient, state what is missing. Return ONLY JSON with: summary, abnormalities, hypotheses, nextTests, repairPlan, knowledgeGaps, sourcesUsed, limitations, confirmedFacts, safetyWarnings, relatedComponents, professionalInspectionRequired.`;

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

function requestHost(req) {
  const xf = String(req.headers['x-forwarded-host'] || '').split(',')[0].trim();
  return (xf || String(req.headers.host || '')).toLowerCase();
}

function normalizedOrigin(value) {
  try {
    const url = new URL(String(value || '').trim());
    if (url.protocol !== 'http:' && url.protocol !== 'https:') return null;
    return url.origin.toLowerCase();
  } catch (err) {
    return null;
  }
}

function requestScheme(req) {
  const xf = String(req.headers['x-forwarded-proto'] || '').split(',')[0].trim().toLowerCase();
  if (xf === 'https' || xf === 'http') return xf;
  return req.socket && req.socket.encrypted ? 'https' : 'http';
}

function requestOrigin(req) {
  return normalizedOrigin(requestScheme(req) + '://' + requestHost(req));
}

function allowedCorsOrigins(env) {
  const raw = String(env.CORS_ORIGINS || '').split(',').map((s) => s.trim()).filter(Boolean);
  return { wildcard: raw.includes('*'), origins: raw.filter((s) => s !== '*').map(normalizedOrigin).filter(Boolean) };
}

export function isAllowedOrigin(req, env = process.env) {
  const origin = normalizedOrigin(req.headers.origin);
  if (!origin) return false;
  if (origin === requestOrigin(req)) return true;
  const allowed = allowedCorsOrigins(env);
  return allowed.wildcard || allowed.origins.includes(origin);
}

// Opt-in CORS for the product API. The default is same-origin only; a separate
// frontend origin must be named in CORS_ORIGINS. No wildcard credentials are
// used (the product has no cookies or auth sessions), and keys are still only
// sent in the documented request headers.
export function corsHeaders(req, env = process.env) {
  const raw = String(req.headers.origin || '').trim();
  if (!raw) return {};
  const origin = normalizedOrigin(raw);
  if (!origin) return { Vary: 'Origin' };
  const allowed = allowedCorsOrigins(env);
  const same = origin === requestOrigin(req);
  const allowedOrigin = (same || allowed.origins.includes(origin)) ? origin : (allowed.wildcard ? '*' : null);
  if (!allowedOrigin) return { Vary: 'Origin' };
  return {
    'Access-Control-Allow-Origin': allowedOrigin,
    'Access-Control-Allow-Methods': 'GET, POST, OPTIONS',
    'Access-Control-Allow-Headers': 'Content-Type, Accept, Authorization, x-obd-token, x-ai-key, x-ai-base-url, x-ai-model, x-ai-provider',
    'Access-Control-Max-Age': '600',
    Vary: 'Origin',
  };
}

function logServerError(req, err, requestId = null) {
  const status = err instanceof HttpError ? err.status : 500;
  if (status < 500) return;
  let pathname = 'unknown';
  try { pathname = new URL(req.url || '/', 'http://localhost').pathname; } catch (e) { /* ignore */ }
  const record = {
    at: new Date().toISOString(),
    level: 'error',
    requestId,
    method: req.method || 'GET',
    path: pathname,
    status,
    code: err && err.code ? err.code : 'INTERNAL_ERROR',
    message: cleanText(err && err.message ? err.message : String(err), 300),
  };
  // Only the generic failure fields are logged: never request bodies, headers,
  // adapter commands or API keys.
  console.error('[obd-product] ' + JSON.stringify(record));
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

function sendError(res, err, extraHeaders = {}) {
  if (err instanceof HttpError) {
    sendJson(res, err.status, { ok: false, error: { code: err.code, message: err.message, ...(err.detail ? { detail: err.detail } : {}) } }, extraHeaders);
    return;
  }
  sendJson(res, 500, { ok: false, error: { code: 'INTERNAL_ERROR', message: 'The server could not complete this request.' } }, extraHeaders);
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

function safeTokenEqual(a, b) {
  if (!a || !b) return false;
  const ha = crypto.createHash('sha256').update(String(a)).digest();
  const hb = crypto.createHash('sha256').update(String(b)).digest();
  try { return crypto.timingSafeEqual(ha, hb); } catch (err) { return false; }
}

function apiAuthToken(env = process.env) {
  return String(env.API_ACCESS_TOKEN || env.OBD_API_TOKEN || '').trim();
}

function requestApiToken(req) {
  const header = String(req.headers['x-obd-token'] || '').trim();
  if (header) return header;
  const auth = String(req.headers.authorization || '').trim();
  const m = /^Bearer\s+(.+)$/i.exec(auth);
  return m ? m[1].trim() : '';
}

function apiAuthorized(req, env = process.env) {
  const required = apiAuthToken(env);
  if (!required) return true;
  return safeTokenEqual(required, requestApiToken(req));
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
  for (const key of ['abnormalities', 'nextTests', 'repairPlan', 'knowledgeGaps', 'sourcesUsed', 'limitations', 'safetyWarnings', 'relatedComponents', 'repairRecommendations', 'confirmedFacts']) {
    if (obj[key] != null && !Array.isArray(obj[key])) return { ok: false, error: 'AI response field ' + key + ' must be an array.' };
  }
  if (obj.professionalInspectionRequired != null && typeof obj.professionalInspectionRequired !== 'boolean') return { ok: false, error: 'AI response field professionalInspectionRequired must be a boolean.' };
  if (obj.severity != null && !['info', 'caution', 'high'].includes(obj.severity)) return { ok: false, error: 'AI response severity must be info, caution or high.' };
  for (const h of obj.hypotheses) {
    if (!h || typeof h !== 'object' || Array.isArray(h)) return { ok: false, error: 'AI hypothesis must be a JSON object.' };
    if (h.severity != null && !['info', 'caution', 'high'].includes(h.severity)) return { ok: false, error: 'AI hypothesis severity must be info, caution or high.' };
    if (h.professionalInspectionRequired != null && typeof h.professionalInspectionRequired !== 'boolean') return { ok: false, error: 'AI hypothesis professionalInspectionRequired must be a boolean.' };
    for (const key of ['safetyWarnings', 'relatedComponents', 'repairRecommendations']) {
      if (h[key] != null && !Array.isArray(h[key])) return { ok: false, error: 'AI hypothesis field ' + key + ' must be an array.' };
    }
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

function createProviderRuntime(env = process.env) {
  const circuits = new Map();
  const usage = new Map();
  const threshold = Math.max(1, Math.min(10, Number(env.AI_CIRCUIT_THRESHOLD) || 2));
  const cooldownMs = Math.max(100, Math.min(3600000, Number(env.AI_CIRCUIT_COOLDOWN_MS) || 30000));
  function circuit(id) {
    if (!circuits.has(id)) circuits.set(id, { id, state: 'closed', failures: 0, openedAt: null, openUntil: null, lastError: null, lastStatus: null, lastLatencyMs: null, lastSuccessAt: null, lastCheckedAt: null });
    return circuits.get(id);
  }
  function usageFor(id) {
    if (!usage.has(id)) usage.set(id, { id, requests: 0, successes: 0, failures: 0, rateLimited: 0, blocked: 0, timeouts: 0, invalidResponses: 0, inputTokens: 0, outputTokens: 0, totalTokens: 0, lastStatus: null, lastDurationMs: null, lastAt: null });
    return usage.get(id);
  }
  function canTry(id) {
    const c = circuit(id);
    const now = Date.now();
    if (c.state === 'open') {
      if (c.openUntil && now >= c.openUntil) { c.state = 'half-open'; c.lastCheckedAt = new Date().toISOString(); return true; }
      return false;
    }
    return true;
  }
  function noteTokens(id, tokens) {
    if (!tokens || typeof tokens !== 'object') return;
    const u = usageFor(id);
    const inTok = Number(tokens.prompt_tokens ?? tokens.input_tokens ?? tokens.inputTokens ?? tokens.promptTokenCount ?? 0);
    const outTok = Number(tokens.completion_tokens ?? tokens.output_tokens ?? tokens.outputTokens ?? tokens.candidatesTokenCount ?? 0);
    const totalTok = Number(tokens.total_tokens ?? tokens.totalTokenCount ?? NaN);
    if (Number.isFinite(inTok)) u.inputTokens += inTok;
    if (Number.isFinite(outTok)) u.outputTokens += outTok;
    if (Number.isFinite(totalTok)) u.totalTokens += totalTok;
    else if (Number.isFinite(inTok) || Number.isFinite(outTok)) u.totalTokens += (inTok || 0) + (outTok || 0);
  }
  function recordSuccess(id, { latencyMs = null, tokens = null } = {}) {
    const c = circuit(id);
    const u = usageFor(id);
    const now = new Date().toISOString();
    c.state = 'closed'; c.failures = 0; c.openUntil = null; c.openedAt = null; c.lastError = null; c.lastStatus = 'ok'; c.lastLatencyMs = latencyMs; c.lastSuccessAt = now; c.lastCheckedAt = now;
    u.requests += 1; u.successes += 1; u.lastStatus = 'ok'; u.lastDurationMs = latencyMs; u.lastAt = now;
    noteTokens(id, tokens);
  }
  function recordFailure(id, { kind = 'provider_error', code = 'AI_UPSTREAM_ERROR', httpStatus = null, retryAfterSeconds = null, latencyMs = null, message = null } = {}) {
    const c = circuit(id);
    const u = usageFor(id);
    const now = new Date().toISOString();
    c.lastStatus = kind; c.lastLatencyMs = latencyMs; c.lastCheckedAt = now;
    c.lastError = { at: now, code, status: httpStatus, message: message ? cleanText(message, 220) : null };
    u.requests += 1; u.failures += 1; u.lastStatus = kind; u.lastDurationMs = latencyMs; u.lastAt = now;
    if (kind === 'rate_limited') u.rateLimited += 1;
    else if (kind === 'blocked') u.blocked += 1;
    else if (kind === 'timeout') u.timeouts += 1;
    else if (kind === 'invalid_response') u.invalidResponses += 1;
    if (kind === 'rate_limited' || kind === 'blocked') {
      c.state = 'open'; c.failures = threshold; c.openedAt = now;
      c.openUntil = Date.now() + Math.min(3600000, retryAfterSeconds ? retryAfterSeconds * 1000 : cooldownMs);
    } else if (kind === 'timeout' || kind === 'provider_error' || kind === 'auth_error' || kind === 'network_error') {
      c.failures += 1;
      if (c.failures >= threshold) { c.state = 'open'; c.openedAt = now; c.openUntil = Date.now() + cooldownMs; }
    }
  }
  function snapshot() {
    return {
      circuits: [...circuits.values()].map((c) => ({ ...c })),
      usage: [...usage.values()].map((u) => ({ ...u })),
      circuit: { threshold, cooldownMs },
      note: 'In-memory provider health/circuit/usage for this server process only; no vehicle or API-key data is stored.',
    };
  }
  return { circuit, usageFor, canTry, recordSuccess, recordFailure, snapshot };
}

function providerBaseFor(provider, env, headerBase) {
  if (provider.id === 'openai' || provider.id === 'custom') return configuredAiBase(env, headerBase);
  return provider.baseUrl;
}

function providerMode(provider) { return 'keyed-' + provider.id; }

function providerFailureKind(status) {
  if (status === 429 || status === 402) return 'rate_limited';
  if (status === 401 || status === 403) return 'auth_error';
  if (status >= 500) return 'provider_error';
  return 'provider_error';
}

function retryAfterFromProvider(res, text) {
  let header = null;
  try { header = res.headers && typeof res.headers.get === 'function' ? res.headers.get('retry-after') : (res.headers ? res.headers['retry-after'] : null); } catch (err) { header = null; }
  let body = null;
  try { const p = JSON.parse(text); body = p && p.error ? (p.error.retry_after ?? p.error.retryAfter) : null; } catch (err) { body = null; }
  return Number(header ?? body) || null;
}

function providerContentFromPayload(protocol, payload) {
  if (protocol === 'gemini') {
    const parts = payload && payload.candidates && payload.candidates[0] && payload.candidates[0].content && payload.candidates[0].content.parts;
    return Array.isArray(parts) ? parts.map((p) => (p && typeof p.text === 'string' ? p.text : '')).join('') : (typeof payload?.text === 'string' ? payload.text : null);
  }
  if (protocol === 'anthropic') {
    const content = payload && Array.isArray(payload.content) ? payload.content : null;
    if (content) return content.map((p) => (p && typeof p.text === 'string' ? p.text : '')).join('');
    return typeof payload?.completion === 'string' ? payload.completion : null;
  }
  return payload && payload.choices && payload.choices[0] && payload.choices[0].message ? payload.choices[0].message.content : null;
}

async function callGeminiOrAnthropic({ provider, evidence, apiKey, baseUrl, model, fetchImpl, timeoutMs, messages }) {
  const url = provider.protocol === 'gemini'
    ? baseUrl + '/models/' + encodeURIComponent(model) + ':generateContent'
    : baseUrl + '/messages';
  const body = provider.protocol === 'gemini'
    ? {
        systemInstruction: { parts: [{ text: AI_SYSTEM_PROMPT }] },
        contents: [{ role: 'user', parts: [{ text: 'EVIDENCE_JSON:\n' + JSON.stringify(evidence) }] }],
        generationConfig: { temperature: 0.2, responseMimeType: 'application/json' },
      }
    : {
        model, max_tokens: 2400, temperature: 0.2, system: AI_SYSTEM_PROMPT,
        messages: [{ role: 'user', content: 'EVIDENCE_JSON:\n' + JSON.stringify(evidence) }],
      };
  const headers = provider.protocol === 'gemini'
    ? { 'Content-Type': 'application/json', Accept: 'application/json', 'x-goog-api-key': apiKey }
    : { 'Content-Type': 'application/json', Accept: 'application/json', 'x-api-key': apiKey, 'anthropic-version': '2023-06-01' };
  let res;
  try {
    res = await fetchWithTimeout(fetchImpl, url, { method: 'POST', headers, body: JSON.stringify(body) }, timeoutMs);
  } catch (err) {
    if (err && err.name === 'AbortError') throw new HttpError(504, 'AI_TIMEOUT', 'The AI provider did not answer within ' + Math.round(timeoutMs / 1000) + ' s.');
    throw new HttpError(502, 'AI_UPSTREAM_ERROR', 'Could not reach the AI provider.', { message: cleanText(err && err.message ? err.message : String(err), 300) });
  }
  const text = await res.text().catch(() => '');
  if (!res.ok) {
    const retryAfterSeconds = retryAfterFromProvider(res, text);
    const kind = providerFailureKind(res.status);
    if (kind === 'rate_limited') throw new HttpError(429, 'AI_RATE_LIMITED', 'The AI provider is rate-limited. Retry after ' + (retryAfterSeconds || 'the provider window') + ' s or use another provider.', { provider: provider.id, status: res.status, retryAfterSeconds, message: cleanText(text, 300) });
    if (res.status === 401 || res.status === 403) throw new HttpError(502, 'AI_UPSTREAM_ERROR', 'The AI provider rejected the API key (HTTP ' + res.status + ').', { provider: provider.id, status: res.status, message: cleanText(text, 300) });
    throw new HttpError(502, 'AI_UPSTREAM_ERROR', 'The AI provider returned HTTP ' + res.status + '.', { provider: provider.id, status: res.status, message: cleanText(text, 300) });
  }
  let payload;
  try { payload = JSON.parse(text); } catch (err) { throw new HttpError(502, 'AI_INVALID_RESPONSE', 'The AI provider response was not JSON.', { provider: provider.id }); }
  const content = providerContentFromPayload(provider.protocol, payload);
  let analysis;
  try { analysis = parseJsonFromModel(content); } catch (err) {
    throw new HttpError(502, 'AI_INVALID_RESPONSE', 'The AI provider did not return a valid JSON object.', { provider: provider.id, message: cleanText(err && err.message ? err.message : String(err), 200) });
  }
  const shape = validateAiObject(analysis);
  if (!shape.ok) throw new HttpError(502, 'AI_INVALID_RESPONSE', shape.error, { provider: provider.id });
  return {
    ok: true, source: 'online_ai', analysis,
    provider: { mode: providerMode(provider), id: provider.id, host: new URL(baseUrl).hostname, model, note: provider.note },
    model, generatedAt: new Date().toISOString(), usage: payload.usage || payload.usageMetadata || null,
    note: 'Model output is a hypothesis aid. The browser enforces that confirmed=true requires a user-recorded measured test and service limit.',
  };
}

async function callKeyedProvider({ provider, evidence, headerKey, headerBase, headerModel, env, fetchImpl, timeoutMs, runtime }) {
  const baseUrl = providerBaseFor(provider, env, headerBase);
  const apiKey = providerKeyFor(provider, env, headerKey);
  const model = cleanText(headerModel || providerModelFor(provider, env), 80) || provider.defaultModel;
  if (!apiKey) throw new HttpError(503, 'AI_KEY_MISSING', 'Online AI is not configured for the ' + provider.name + ' provider. Enter an AI API key in Settings, set ' + provider.keyEnv + ' on the server, or choose the keyless provider.');
  if (!runtime.canTry(provider.id)) {
    const c = runtime.circuit(provider.id);
    throw new HttpError(503, 'AI_CIRCUIT_OPEN', 'The ' + provider.name + ' provider circuit is open after recent failures. Retry after ' + (c.openUntil ? new Date(c.openUntil).toISOString() : 'the cooldown') + ' or use another provider.', { provider: provider.id, openUntil: c.openUntil });
  }
  const startedAt = Date.now();
  try {
    let result;
    if (provider.protocol === 'openai') {
      result = await callAi({ evidence, apiKey, baseUrl, model, fetchImpl, env, timeoutMs, providerId: provider.id, providerNote: provider.note });
    } else {
      result = await callGeminiOrAnthropic({ provider, evidence, apiKey, baseUrl, model, fetchImpl, timeoutMs });
    }
    runtime.recordSuccess(provider.id, { latencyMs: Date.now() - startedAt, tokens: result.usage || null });
    return result;
  } catch (err) {
    const status = err instanceof HttpError ? err.status : 502;
    const code = err instanceof HttpError ? err.code : 'AI_UPSTREAM_ERROR';
    const detail = err instanceof HttpError ? err.detail : null;
    let kind = 'provider_error';
    if (code === 'AI_TIMEOUT') kind = 'timeout';
    else if (code === 'AI_RATE_LIMITED') kind = 'rate_limited';
    else if (code === 'AI_KEY_MISSING') kind = 'auth_error';
    else if (code === 'AI_INVALID_RESPONSE') kind = 'invalid_response';
    else if (code === 'AI_UPSTREAM_ERROR' && status === 502) kind = 'provider_error';
    const retryAfterSeconds = detail && detail.retryAfterSeconds ? Number(detail.retryAfterSeconds) || null : null;
    runtime.recordFailure(provider.id, { kind, code, httpStatus: detail && detail.status ? detail.status : null, retryAfterSeconds, latencyMs: Date.now() - startedAt, message: err && err.message ? err.message : String(err) });
    throw err;
  }
}

async function callAi({ evidence, apiKey, baseUrl, model, fetchImpl, env, timeoutMs = 50000, providerId = 'openai', providerNote = '' }) {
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
    provider: { mode: 'keyed-' + providerId, id: providerId, host: new URL(baseUrl).hostname, model, note: providerNote || 'OpenAI-compatible keyed provider.' },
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
      vinDecoded: evidence.vehicle.vinDecoded ? {
        Make: evidence.vehicle.vinDecoded.Make, Model: evidence.vehicle.vinDecoded.Model, ModelYear: evidence.vehicle.vinDecoded.ModelYear,
        Series: evidence.vehicle.vinDecoded.Series || null, Trim: evidence.vehicle.vinDecoded.Trim || null,
        BodyClass: evidence.vehicle.vinDecoded.BodyClass || null, EngineCylinders: evidence.vehicle.vinDecoded.EngineCylinders || null,
        DisplacementL: evidence.vehicle.vinDecoded.DisplacementL || null, EngineHP: evidence.vehicle.vinDecoded.EngineHP || null,
        FuelTypePrimary: evidence.vehicle.vinDecoded.FuelTypePrimary || null, PlantCountry: evidence.vehicle.vinDecoded.PlantCountry || null,
      } : null,
    } : null,
    operatingConditions: {
      connectionStatus: evidence.connection && evidence.connection.status ? evidence.connection.status : null,
      voltage: evidence.connection ? evidence.connection.voltage : null,
      protocol: evidence.connection && evidence.connection.protocol ? cleanText(evidence.connection.protocol.name, 80) : null,
      transportIsSimulator: Boolean(evidence.transport && evidence.transport.isSimulator),
      livePolling: Boolean(evidence.liveMeta && evidence.liveMeta.polling),
      liveSequence: evidence.liveMeta && Number.isFinite(Number(evidence.liveMeta.sequence)) ? Number(evidence.liveMeta.sequence) : null,
      note: 'Operating conditions are only the ECU/adapter evidence supplied in this session; simulator evidence is labelled and is not vehicle data.',
    },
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
            if (res.status === 403 && /turnstile/i.test(text)) {
              failures.push({ ...failure, kind: 'blocked', code: 'AI_TURNSTILE_REQUIRED', message: 'The anonymous provider requires a browser Turnstile token.' });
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
      const blockedCount = failures.filter((f) => f.kind === 'blocked').length;
      throw new HttpError(429, 'AI_RATE_LIMITED', 'No configured keyless AI provider returned a valid analysis; at least one is rate-limited' + (blockedCount ? ' and ' + blockedCount + ' is blocked by a Turnstile requirement' : '') + '. Wait for the next free slot, use the provider health check, or enter a provider key in Settings.', { providers: failures.filter((f) => f.kind === 'rate_limited' || f.kind === 'blocked'), retryAfterSeconds: rateLimited.retryAfterSeconds });
    }
    if (failures.some((f) => f.code === 'AI_PROMPT_TOO_LARGE')) {
      throw new HttpError(413, 'AI_PROMPT_TOO_LARGE', 'A keyless provider refused the prompt as too large.', { providers: failures });
    }
    if (failures.some((f) => f.kind === 'blocked') && !failures.some((f) => f.kind === 'timeout')) {
      throw new HttpError(503, 'AI_PROVIDER_BLOCKED', 'The configured keyless AI providers were reached but are blocked (for example a browser Turnstile requirement). No AI result is invented; enter a provider key in Settings or use the provider health check.', { providers: failures });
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

const KNOWLEDGE_HEALTH_PROBES = [
  { id: 'nhtsa-vpic', name: 'NHTSA vPIC', url: 'https://vpic.nhtsa.dot.gov/api/vehicles/GetMakesForVehicleType/car?format=json' },
  { id: 'nhtsa-recalls', name: 'NHTSA recalls', url: 'https://api.nhtsa.gov/recalls/recallsByVehicle?make=HONDA&model=Accord&modelYear=2003' },
  { id: 'wikipedia', name: 'Wikipedia', url: 'https://en.wikipedia.org/w/api.php?action=query&list=search&srsearch=OBD-II&format=json&srlimit=1' },
  { id: 'duckduckgo', name: 'DuckDuckGo Instant Answer', url: 'https://api.duckduckgo.com/?q=OBD-II&format=json&no_html=1' },
];

function providerHost(url) {
  try { return new URL(url).hostname; } catch (err) { return null; }
}

function retryAfterFrom(res, text) {
  let header = null;
  try { header = res.headers && typeof res.headers.get === 'function' ? res.headers.get('retry-after') : (res.headers ? res.headers['retry-after'] : null); } catch (err) { header = null; }
  let body = null;
  try {
    const parsed = JSON.parse(text);
    body = parsed && parsed.error ? (parsed.error.retry_after ?? parsed.error.retryAfter) : null;
  } catch (err) { body = null; }
  return Number(header ?? body) || null;
}

function parseProviderObject(text) {
  try {
    const payload = JSON.parse(text);
    const content = payload && payload.choices && payload.choices[0] && payload.choices[0].message ? payload.choices[0].message.content : null;
    if (typeof content !== 'string') return { ok: false, reason: 'The provider reply has no message content.' };
    try {
      const obj = parseJsonFromModel(content);
      return obj && typeof obj === 'object' && !Array.isArray(obj) ? { ok: true } : { ok: false, reason: 'The provider content was not a JSON object.' };
    } catch (err) {
      return { ok: false, reason: 'The provider content was not valid JSON.' };
    }
  } catch (err) {
    return { ok: false, reason: 'The provider response was not JSON.' };
  }
}

// Real provider probes for the Testing Dashboard. They send a tiny request
// without any API key and report the actual HTTP result; a 403 Turnstile
// requirement or 429 quota is reported as blocked/rate-limited, never as PASS.
export async function probeAiProviders({ fetchImpl = globalThis.fetch, env = process.env, timeoutMs = 8000 } = {}) {
  const providers = selectKeylessProviders(env);
  const results = [];
  for (const provider of providers) {
    const started = Date.now();
    const checkedAt = new Date().toISOString();
    const base = { id: provider.id, name: provider.name, model: provider.model, host: providerHost(provider.url), checkedAt };
    if (!providers.length) continue;
    try {
      const res = await fetchWithTimeout(fetchImpl, provider.url, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
        body: JSON.stringify({
          model: provider.model,
          messages: [
            { role: 'system', content: 'Return ONLY a JSON object: {"ok":true}. No commentary.' },
            { role: 'user', content: 'Health probe. Reply with JSON {"ok":true}.' },
          ],
          temperature: 0,
          max_tokens: 32,
        }),
      }, timeoutMs);
      const text = await res.text().catch(() => '');
      const retryAfterSeconds = retryAfterFrom(res, text);
      const common = { ...base, httpStatus: res.status, retryAfterSeconds, durationMs: Date.now() - started, message: cleanText(text, 220) };
      if (res.status === 402 || res.status === 429) {
        results.push({ ...common, ok: false, status: 'rate_limited', code: 'AI_RATE_LIMITED' });
        continue;
      }
      if (res.status === 403 && /turnstile/i.test(text)) {
        results.push({ ...common, ok: false, status: 'blocked', code: 'AI_TURNSTILE_REQUIRED', message: 'The anonymous text endpoint requires a browser Turnstile token. The provider was reached; no AI result is claimed.' });
        continue;
      }
      if (!res.ok) {
        results.push({ ...common, ok: false, status: 'error', code: 'AI_UPSTREAM_ERROR' });
        continue;
      }
      const shape = parseProviderObject(text);
      results.push({ ...common, ok: shape.ok, status: shape.ok ? 'ok' : 'degraded', code: shape.ok ? 'AI_PROVIDER_OK' : 'AI_INVALID_RESPONSE', message: shape.ok ? 'Provider returned a valid JSON object.' : shape.reason });
    } catch (err) {
      const timedOut = err && err.name === 'AbortError';
      results.push({ ...base, ok: false, status: timedOut ? 'timeout' : 'error', code: timedOut ? 'AI_TIMEOUT' : 'AI_UPSTREAM_ERROR', durationMs: Date.now() - started, message: cleanText(err && err.message ? err.message : String(err), 220) });
    }
  }
  const disabled = DEFAULT_KEYLESS_PROVIDERS.filter((p) => !providers.some((x) => x.id === p.id)).map((p) => ({ id: p.id, name: p.name, model: p.model, status: 'not_selected', ok: false, note: 'Disabled or not selected in this server configuration; it was not probed.' }));
  return [...results, ...disabled];
}

async function tinyProviderRequest(provider, { apiKey, model, baseUrl, fetchImpl, timeoutMs }) {
  const started = Date.now();
  const checkedAt = new Date().toISOString();
  const base = { id: provider.id, name: provider.name, model, host: providerHost(baseUrl), checkedAt };
  const url = provider.protocol === 'gemini' ? baseUrl + '/models/' + encodeURIComponent(model) + ':generateContent' : baseUrl + (provider.protocol === 'anthropic' ? '/messages' : '/chat/completions');
  const healthSystem = 'Return ONLY a JSON object: {"ok":true}. No commentary.';
  const body = provider.protocol === 'gemini'
    ? { systemInstruction: { parts: [{ text: healthSystem }] }, contents: [{ role: 'user', parts: [{ text: 'Health probe. Reply with JSON {"ok":true}.' }] }], generationConfig: { temperature: 0, maxOutputTokens: 32, responseMimeType: 'application/json' } }
    : provider.protocol === 'anthropic'
      ? { model, max_tokens: 32, temperature: 0, system: healthSystem, messages: [{ role: 'user', content: 'Health probe. Reply with JSON {"ok":true}.' }] }
      : { model, messages: [{ role: 'system', content: healthSystem }, { role: 'user', content: 'Health probe. Reply with JSON {"ok":true}.' }], temperature: 0, max_tokens: 32 };
  const headers = provider.protocol === 'gemini'
    ? { 'Content-Type': 'application/json', Accept: 'application/json', 'x-goog-api-key': apiKey }
    : provider.protocol === 'anthropic'
      ? { 'Content-Type': 'application/json', Accept: 'application/json', 'x-api-key': apiKey, 'anthropic-version': '2023-06-01' }
      : { 'Content-Type': 'application/json', Accept: 'application/json', Authorization: 'Bearer ' + apiKey };
  try {
    const res = await fetchWithTimeout(fetchImpl, url, { method: 'POST', headers, body: JSON.stringify(body) }, timeoutMs);
    const text = await res.text().catch(() => '');
    const retryAfterSeconds = retryAfterFromProvider(res, text);
    const common = { ...base, httpStatus: res.status, retryAfterSeconds, durationMs: Date.now() - started, message: cleanText(text, 220) };
    if (res.status === 402 || res.status === 429) return { ...common, ok: false, status: 'rate_limited', code: 'AI_RATE_LIMITED' };
    if (res.status === 401 || res.status === 403) return { ...common, ok: false, status: 'auth_error', code: 'AI_PROVIDER_AUTH_ERROR', message: 'The provider rejected the key (HTTP ' + res.status + ').' };
    if (!res.ok) return { ...common, ok: false, status: 'error', code: 'AI_UPSTREAM_ERROR' };
    let payload;
    try { payload = JSON.parse(text); payload = payload && typeof payload === 'object' ? payload : null; } catch (err) { payload = null; }
    if (!payload) return { ...common, ok: false, status: 'degraded', code: 'AI_INVALID_RESPONSE', message: 'The provider answered HTTP 200 but not a valid JSON object.' };
    const content = providerContentFromPayload(provider.protocol, payload);
    let parsed = null;
    try { parsed = parseJsonFromModel(content); } catch (err) { parsed = null; }
    return { ...common, ok: Boolean(parsed && typeof parsed === 'object'), status: parsed && typeof parsed === 'object' ? 'ok' : 'degraded', code: parsed && typeof parsed === 'object' ? 'AI_PROVIDER_OK' : 'AI_INVALID_RESPONSE', message: parsed && typeof parsed === 'object' ? 'Provider returned a valid JSON object.' : 'The provider content was not a valid JSON object.' };
  } catch (err) {
    const timedOut = err && err.name === 'AbortError';
    return { ...base, ok: false, status: timedOut ? 'timeout' : 'error', code: timedOut ? 'AI_TIMEOUT' : 'AI_UPSTREAM_ERROR', durationMs: Date.now() - started, message: cleanText(err && err.message ? err.message : String(err), 220) };
  }
}

// Keyed provider health is explicit: configured_not_probed entries do not spend
// a key. With probe=true, a tiny real request is sent and actual status is
// reported; a rate-limit/auth error is never hidden or called PASS.
export async function probeKeyedProviders({ fetchImpl = globalThis.fetch, env = process.env, timeoutMs = 8000, probe = false } = {}) {
  const results = [];
  for (const entry of providerRegistry(env)) {
    const provider = providerById(entry.id);
    if (!provider) continue;
    if (!entry.configured) {
      results.push({ ...entry, ok: false, status: 'not_configured', code: 'AI_PROVIDER_NOT_CONFIGURED', message: 'No key is configured for this provider (env ' + provider.keyEnv + ' or a tab key for the selected provider). It was not probed.' });
      continue;
    }
    if (!probe) {
      results.push({ ...entry, ok: null, status: 'configured_not_probed', code: 'AI_PROVIDER_CONFIGURED', message: 'A key is configured; this health check did not spend it. Use provider health with probe=all or ?probe=keyed to send a tiny real request.' });
      continue;
    }
    const apiKey = providerKeyFor(provider, env);
    const model = providerModelFor(provider, env) || provider.defaultModel;
    const baseUrl = provider.id === 'openai' || provider.id === 'custom' ? configuredAiBase(env, '') : provider.baseUrl;
    const result = await tinyProviderRequest(provider, { apiKey, model, baseUrl, fetchImpl, timeoutMs });
    results.push(result);
  }
  return results;
}

export async function probeKnowledgeSources({ fetchImpl = globalThis.fetch, env = process.env, timeoutMs = 8000 } = {}) {
  const results = [];
  for (const probe of KNOWLEDGE_HEALTH_PROBES) {
    const started = Date.now();
    const checkedAt = new Date().toISOString();
    const base = { id: probe.id, name: probe.name, host: providerHost(probe.url), checkedAt };
    try {
      const res = await fetchWithTimeout(fetchImpl, probe.url, { headers: { Accept: 'application/json', 'User-Agent': 'obd-ai-diagnostics/3.0' } }, timeoutMs);
      const text = await res.text().catch(() => '');
      if (!res.ok) {
        results.push({ ...base, ok: false, status: res.status === 429 ? 'rate_limited' : 'error', code: 'KNOWLEDGE_PROVIDER_ERROR', httpStatus: res.status, durationMs: Date.now() - started, message: cleanText(text, 200) });
        continue;
      }
      let valid = false;
      try { const parsed = JSON.parse(text); valid = Boolean(parsed && typeof parsed === 'object'); } catch (err) { valid = false; }
      results.push({ ...base, ok: valid, status: valid ? 'ok' : 'degraded', code: valid ? 'KNOWLEDGE_PROVIDER_OK' : 'KNOWLEDGE_INVALID_RESPONSE', httpStatus: res.status, durationMs: Date.now() - started, message: valid ? 'Real public endpoint returned JSON.' : 'The public endpoint did not return JSON.' });
    } catch (err) {
      const timedOut = err && err.name === 'AbortError';
      results.push({ ...base, ok: false, status: timedOut ? 'timeout' : 'error', code: timedOut ? 'KNOWLEDGE_TIMEOUT' : 'KNOWLEDGE_PROVIDER_ERROR', durationMs: Date.now() - started, message: cleanText(err && err.message ? err.message : String(err), 200) });
    }
  }
  results.push({ id: 'tavily', name: 'Tavily search', ok: Boolean(env.TAVILY_API_KEY), status: env.TAVILY_API_KEY ? 'configured_not_probed' : 'not_configured', code: env.TAVILY_API_KEY ? 'KNOWLEDGE_OPTIONAL' : 'KNOWLEDGE_NOT_CONFIGURED', note: env.TAVILY_API_KEY ? 'A key is configured; this health probe did not spend it.' : 'TAVILY_API_KEY is not configured.' });
  results.push({ id: 'brave', name: 'Brave Search', ok: Boolean(env.BRAVE_SEARCH_API_KEY), status: env.BRAVE_SEARCH_API_KEY ? 'configured_not_probed' : 'not_configured', code: env.BRAVE_SEARCH_API_KEY ? 'KNOWLEDGE_OPTIONAL' : 'KNOWLEDGE_NOT_CONFIGURED', note: env.BRAVE_SEARCH_API_KEY ? 'A key is configured; this health probe did not spend it.' : 'BRAVE_SEARCH_API_KEY is not configured.' });
  return results;
}

// Minimal RFC 6455 WebSocket endpoint for /ws/health. No dependency is used;
// it sends a small health JSON frame and answers ping/health messages. It does
// not proxy an OBD adapter and does not carry a key.
const WS_GUID = '258EAFA5-E914-47DA-95CA-C5AB0DC85B11';

function wsFrame(text, opcode = 1) {
  const payload = Buffer.from(String(text), 'utf8');
  const header = [0x80 | (opcode & 0x0f)];
  if (payload.length < 126) header.push(payload.length);
  else if (payload.length <= 0xffff) header.push(126, (payload.length >> 8) & 0xff, payload.length & 0xff);
  else {
    header.push(127);
    const big = Buffer.alloc(8);
    big.writeBigUInt64BE(BigInt(payload.length), 0);
    header.push(...big);
  }
  return Buffer.concat([Buffer.from(header), payload]);
}

function wsParseFrames(buffer) {
  const frames = [];
  let offset = 0;
  while (buffer.length - offset >= 2) {
    const b0 = buffer[offset];
    const b1 = buffer[offset + 1];
    const fin = Boolean(b0 & 0x80);
    const opcode = b0 & 0x0f;
    const masked = Boolean(b1 & 0x80);
    let length = b1 & 0x7f;
    let pos = offset + 2;
    if (length === 126) {
      if (buffer.length < pos + 2) break;
      length = buffer.readUInt16BE(pos);
      pos += 2;
    } else if (length === 127) {
      if (buffer.length < pos + 8) break;
      const big = buffer.readBigUInt64BE(pos);
      if (big > 1048576n) return { frames, rest: Buffer.alloc(0), error: 'WebSocket frame too large' };
      length = Number(big);
      pos += 8;
    }
    let mask = null;
    if (masked) {
      if (buffer.length < pos + 4) break;
      mask = buffer.subarray(pos, pos + 4);
      pos += 4;
    }
    if (buffer.length < pos + length) break;
    const payload = Buffer.from(buffer.subarray(pos, pos + length));
    if (mask) for (let i = 0; i < payload.length; i += 1) payload[i] ^= mask[i % 4];
    frames.push({ fin, opcode, payload });
    offset = pos + length;
  }
  return { frames, rest: buffer.subarray(offset), error: null };
}

function wsSendJson(socket, obj) {
  try { if (socket && !socket.destroyed && socket.writable) socket.write(wsFrame(JSON.stringify(obj))); } catch (err) { /* socket closed */ }
}

function attachHealthWebSocket(server, env = process.env) {
  const sockets = new Set();
  server.on('upgrade', (req, socket) => {
    let pathname = '';
    try { pathname = new URL(req.url || '/', 'http://localhost').pathname; } catch (err) { pathname = ''; }
    const reject = (status, message) => {
      try { socket.write('HTTP/1.1 ' + status + ' ' + message + '\r\nConnection: close\r\nContent-Length: 0\r\n\r\n'); } catch (err) { /* ignore */ }
      socket.destroy();
    };
    if (pathname !== '/ws/health') { reject(404, 'Not Found'); return; }
    const origin = String(req.headers.origin || '').trim();
    if (origin && !isAllowedOrigin(req, env)) { reject(403, 'Forbidden'); return; }
    const key = String(req.headers['sec-websocket-key'] || '').trim();
    if (!key || String(req.headers.upgrade || '').toLowerCase() !== 'websocket') { reject(400, 'Bad Request'); return; }
    const accept = crypto.createHash('sha1').update(key + WS_GUID).digest('base64');
    socket.write('HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: ' + accept + '\r\n\r\n');
    socket.setNoDelay(true);
    const entry = { socket, timer: null };
    sockets.add(entry);
    const health = () => wsSendJson(socket, { type: 'health', ok: true, server: 'OBD-II Online AI Diagnostics', version: PRODUCT_VERSION, at: new Date().toISOString(), note: 'Server WebSocket health only; not a vehicle connection.' });
    health();
    entry.timer = setInterval(health, 25000);
    if (entry.timer && typeof entry.timer.unref === 'function') entry.timer.unref();
    let buffer = Buffer.alloc(0);
    const cleanup = () => {
      if (entry.timer) { clearInterval(entry.timer); entry.timer = null; }
      sockets.delete(entry);
    };
    socket.on('data', (chunk) => {
      buffer = Buffer.concat([buffer, chunk]);
      const parsed = wsParseFrames(buffer);
      buffer = parsed.rest;
      if (parsed.error) { try { socket.destroy(); } catch (err) { /* ignore */ } cleanup(); return; }
      for (const frame of parsed.frames) {
        if (frame.opcode === 8) {
          try { socket.write(wsFrame('', 8)); } catch (err) { /* ignore */ }
          try { socket.end(); } catch (err) { /* ignore */ }
          cleanup();
          return;
        }
        if (frame.opcode === 9) { try { socket.write(wsFrame(frame.payload.toString('utf8'), 10)); } catch (err) { /* ignore */ } continue; }
        if (frame.opcode !== 1) continue;
        let message = null;
        try { message = JSON.parse(frame.payload.toString('utf8')); } catch (err) { message = null; }
        if (message && message.type === 'ping') wsSendJson(socket, { type: 'pong', at: new Date().toISOString() });
        else if (message && message.type === 'health') health();
        else if (message && message.type !== 'pong') wsSendJson(socket, { type: 'error', ok: false, error: { code: 'UNKNOWN_MESSAGE', message: 'This health endpoint accepts only ping and health messages.' } });
      }
    });
    socket.on('error', cleanup);
    socket.on('close', cleanup);
  });
  server.on('close', () => {
    for (const entry of [...sockets]) {
      if (entry.timer) clearInterval(entry.timer);
      try { entry.socket.destroy(); } catch (err) { /* ignore */ }
      sockets.delete(entry);
    }
  });
}

function contentTypeFor(file) {
  const ext = path.extname(file).toLowerCase();
  return {
    '.html': 'text/html; charset=utf-8', '.htm': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.mjs': 'text/javascript; charset=utf-8',
    '.css': 'text/css; charset=utf-8', '.json': 'application/json; charset=utf-8', '.webmanifest': 'application/manifest+json; charset=utf-8', '.svg': 'image/svg+xml', '.png': 'image/png', '.jpg': 'image/jpeg',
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
  const providerRuntime = createProviderRuntime(env);
  const apiTokenConfigured = Boolean(apiAuthToken(env));
  let requestSeq = 0;
  let keylessQueue = Promise.resolve();
  const enqueueKeyless = (task) => {
    const p = keylessQueue.then(task, task);
    keylessQueue = p.catch(() => {});
    return p;
  };

  const server = http.createServer(async (req, res) => {
    const requestId = 'req-' + (++requestSeq).toString(36) + '-' + Date.now().toString(36);
    const cors = corsHeaders(req, env);
    const json = (status, body, extra = {}) => sendJson(res, status, body, { 'X-Request-Id': requestId, ...cors, ...extra });
    try {
      const url = new URL(req.url || '/', 'http://localhost');
      const pathname = url.pathname;
      if (req.method === 'OPTIONS') {
        const headers = {
          'Content-Length': '0',
          Allow: 'GET, POST, OPTIONS',
          ...securityHeaders(false),
          ...cors,
          'X-Request-Id': requestId,
        };
        res.writeHead(204, headers);
        res.end();
        return;
      }
      if (pathname === '/api/health' && req.method === 'GET') {
        const hasEnvKey = Boolean(env.AI_API_KEY || KEYED_PROVIDER_IDS.some((id) => providerConfigured(KEYED_PROVIDERS[id], env)));
        const corsList = String(env.CORS_ORIGINS || '').split(',').map((s) => s.trim()).filter(Boolean);
        json(200, {
          ok: true,
          product: 'OBD-II Online AI Diagnostics',
          version: PRODUCT_VERSION,
          time: new Date().toISOString(),
          ai: {
            configuredOnServer: hasEnvKey,
            mode: 'multi-provider',
            defaultModel: aiModelDefault,
            baseHost: (() => { try { return new URL(aiBaseDefault).hostname; } catch (err) { return null; } })(),
            keyEntry: 'Default: keyless Pollinations Classic (no key). Enter a provider key in Settings or set the provider-specific environment key on the server.',
            keylessAvailable: keylessProviders.length > 0,
            keyedProviders: providerRegistry(env),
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
          features: {
            pwa: {
              manifest: './manifest.webmanifest',
              serviceWorker: './sw.js',
              offlineShell: true,
              offlineLiveData: false,
              note: 'The cached app shell opens offline; live ECU data, online AI and online retrieval still need the adapter and network.',
            },
            realtime: {
              webSocketPath: '/ws/health',
              upgradeSupported: true,
              secureScheme: 'wss:// on an HTTPS page',
              adapterBridge: false,
              note: 'WebSocket health endpoint only. It reports server health frames and does not bridge an OBD adapter.',
            },
          },
          cors: {
            defaultMode: 'same-origin',
            allowlistConfigured: corsList.length > 0,
            wildcard: corsList.includes('*'),
            credentials: false,
          },
          providerHealthPath: '/api/health/providers',
          providerRuntime: providerRuntime.snapshot(),
          apiAuthConfigured: apiTokenConfigured,
          apiAuthNote: apiTokenConfigured ? 'Send x-obd-token or Authorization: Bearer for all /api routes except this health endpoint.' : 'No API access token is configured on the server; do not deploy a high-value AI key without an edge limiter or API_ACCESS_TOKEN.',
          hardwareValidation: 'Client-side: a real adapter session is required to record hardware validation. The server cannot create one.',
          staticRoot: path.basename(staticRoot),
        });
        return;
      }
      if (pathname.startsWith('/api/') && !apiAuthorized(req, env)) {
        json(401, { ok: false, error: { code: 'API_AUTH_REQUIRED', message: 'Send the API access token in x-obd-token or Authorization: Bearer.' } }, { 'WWW-Authenticate': 'Bearer' });
        return;
      }
      if (pathname === '/api/health/providers' && req.method === 'GET') {
        rateLimit('providers:' + clientKey(req), 12, 60000);
        const probeKeyed = ['all', 'keyed'].includes(String(url.searchParams.get('probe') || '').toLowerCase());
        let keyed = [];
        let keyedError = null;
        const [ai, knowledge] = await Promise.all([
          probeAiProviders({ fetchImpl, env }),
          probeKnowledgeSources({ fetchImpl, env }),
        ]);
        try { keyed = await probeKeyedProviders({ fetchImpl, env, probe: probeKeyed }); }
        catch (err) { keyedError = { code: err && err.code ? err.code : 'PROVIDER_HEALTH_FAILED', message: err && err.message ? err.message : String(err) }; }
        for (const p of keyed) {
          if (p.status === 'ok' || p.status === 'degraded') providerRuntime.recordSuccess(p.id, { latencyMs: p.durationMs || null });
          else if (['rate_limited', 'blocked', 'auth_error', 'timeout', 'error'].includes(p.status)) providerRuntime.recordFailure(p.id, { kind: p.status === 'auth_error' ? 'auth_error' : p.status === 'error' ? 'provider_error' : p.status, code: p.code || 'AI_UPSTREAM_ERROR', httpStatus: p.httpStatus || null, retryAfterSeconds: p.retryAfterSeconds || null, latencyMs: p.durationMs || null, message: p.message || null });
        }
        const checkedAt = new Date().toISOString();
        const aiStatus = (status) => ai.filter((p) => p.status === status).length;
        const knowledgeStatus = (status) => knowledge.filter((p) => p.status === status).length;
        const keyedStatus = (status) => keyed.filter((p) => p.status === status).length;
        json(200, {
          ok: true,
          checkedAt,
          ai,
          keyed,
          keyedError,
          knowledge,
          summary: {
            ai: {
              checked: ai.filter((p) => p.status !== 'not_selected').length,
              ok: aiStatus('ok'),
              degraded: aiStatus('degraded'),
              rateLimited: aiStatus('rate_limited'),
              blocked: aiStatus('blocked'),
              errors: aiStatus('error') + aiStatus('timeout'),
              notSelected: aiStatus('not_selected'),
            },
            keyed: {
              total: keyed.length,
              checked: keyed.filter((p) => !['not_configured', 'configured_not_probed'].includes(p.status)).length,
              ok: keyedStatus('ok'),
              degraded: keyedStatus('degraded'),
              rateLimited: keyedStatus('rate_limited'),
              errors: keyedStatus('error') + keyedStatus('timeout') + keyedStatus('auth_error'),
              notConfigured: keyedStatus('not_configured'),
              configuredNotProbed: keyedStatus('configured_not_probed'),
              probed: probeKeyed,
            },
            knowledge: {
              checked: knowledge.filter((p) => p.status !== 'not_configured' && p.status !== 'configured_not_probed').length,
              ok: knowledgeStatus('ok'),
              degraded: knowledgeStatus('degraded'),
              rateLimited: knowledgeStatus('rate_limited'),
              errors: knowledgeStatus('error') + knowledgeStatus('timeout'),
              notConfigured: knowledgeStatus('not_configured'),
              configuredNotProbed: knowledgeStatus('configured_not_probed'),
            },
          },
          providerRuntime: providerRuntime.snapshot(),
          note: 'The server sent real tiny requests to the configured free AI providers and public knowledge endpoints. Keyed providers are listed as configured_not_probed unless probe=all or probe=keyed; a token-spending real probe sends a tiny request and reports rate-limit/auth/error honestly. No AI diagnosis or source list is invented.',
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
        json(200, result);
        return;
      }
      if (pathname === '/api/knowledge/search') {
        if (req.method !== 'POST') throw new HttpError(405, 'METHOD_NOT_ALLOWED', 'Use POST for /api/knowledge/search.');
        rateLimit('knowledge:' + clientKey(req), 60, 60000);
        const body = await readJsonBody(req);
        const result = await retrieveKnowledge(body, { fetchImpl, env });
        json(200, result);
        return;
      }
      if (pathname === '/api/ai/analyze') {
        if (req.method !== 'POST') throw new HttpError(405, 'METHOD_NOT_ALLOWED', 'Use POST for /api/ai/analyze.');
        rateLimit('ai:' + clientKey(req), 30, 60000);
        const evidence = validateEvidenceShape(await readJsonBody(req));
        const provider = cleanText(String(req.headers['x-ai-provider'] || '').trim().toLowerCase(), 24);
        if (provider === 'keyless') {
          const result = await callKeylessAi({ evidence, fetchImpl, timeoutMs: aiTimeoutMs, queue: enqueueKeyless, env });
          json(200, result);
          return;
        }
        const headerKey = String(req.headers['x-ai-key'] || '').trim();
        const headerBase = String(req.headers['x-ai-base-url'] || '').trim();
        const headerModel = String(req.headers['x-ai-model'] || '').trim();
        let candidates = [];
        if (provider === 'auto' || (!provider && String(env.AI_PROVIDER_PRIORITY || '').trim())) {
          candidates = providerPriority(env).map((id) => KEYED_PROVIDERS[id]).filter((p) => p && (providerConfigured(p, env) || (p.id === 'openai' && headerKey)));
          if (!candidates.length) throw new HttpError(503, 'AI_KEY_MISSING', 'No keyed AI provider is configured for failover. Set a provider-specific environment key (for example OPENAI_API_KEY, GEMINI_API_KEY, ANTHROPIC_API_KEY, GROQ_API_KEY or OPENROUTER_API_KEY) or choose a provider and enter its key in Settings.');
        } else if (provider) {
          const chosen = providerById(provider);
          if (!chosen) throw new HttpError(400, 'AI_PROVIDER_UNKNOWN', 'Unknown AI provider: ' + provider + '. Use openai, gemini, anthropic, groq, openrouter, custom, auto or keyless.');
          candidates = [chosen];
        } else {
          candidates = [KEYED_PROVIDERS.openai];
        }
        let lastError = null;
        let rateLimitedError = null;
        let circuitError = null;
        for (const candidate of candidates) {
          try {
            const result = await callKeyedProvider({ provider: candidate, evidence, headerKey, headerBase, headerModel, env, fetchImpl, timeoutMs: aiTimeoutMs, runtime: providerRuntime });
            json(200, result);
            return;
          } catch (err) {
            lastError = err;
            if (err instanceof HttpError && err.code === 'AI_RATE_LIMITED') rateLimitedError = err;
            if (err instanceof HttpError && err.code === 'AI_CIRCUIT_OPEN') circuitError = err;
            if (candidates.length === 1) throw err;
          }
        }
        if (rateLimitedError) throw rateLimitedError;
        if (circuitError) throw circuitError;
        throw lastError || new HttpError(502, 'AI_UPSTREAM_ERROR', 'No keyed AI provider returned a valid analysis.');
      }
      if (pathname.startsWith('/api/')) {
        json(404, { ok: false, error: { code: 'NOT_FOUND', message: 'Unknown API path.' } });
        return;
      }
      if (req.method !== 'GET' && req.method !== 'HEAD') {
        throw new HttpError(405, 'METHOD_NOT_ALLOWED', 'Static files support GET and HEAD.');
      }
      await serveStatic(staticRoot, req, res, pathname);
    } catch (err) {
      if (res.headersSent) { res.end(); return; }
      const failure = err || new Error('Unknown error');
      logServerError(req, failure, requestId);
      sendError(res, failure, { 'X-Request-Id': requestId, ...cors });
    }
  });
  server.requestTimeout = 90000;
  attachHealthWebSocket(server, env);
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
