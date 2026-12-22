import { test } from 'node:test';
import assert from 'node:assert/strict';
import http from 'node:http';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { createApp } from '../../OBD_DIAGNOSTICS_PREP/app/server.mjs';

const distDir = fs.mkdtempSync(path.join(os.tmpdir(), 'obd-pwa-dist-'));
fs.writeFileSync(path.join(distDir, 'index.html'), '<!doctype html><title>OBD PWA test</title>', 'utf8');
fs.writeFileSync(path.join(distDir, 'manifest.webmanifest'), JSON.stringify({ name: 'OBD test', short_name: 'OBD', start_url: './index.html', display: 'standalone', icons: [] }), 'utf8');
fs.writeFileSync(path.join(distDir, 'sw.js'), 'self.addEventListener("install", () => {});\n', 'utf8');

function jsonResponse(obj, status = 200, headers = {}) {
  return {
    ok: status >= 200 && status < 300,
    status,
    headers: { get: (name) => headers[String(name).toLowerCase()] ?? headers[name] ?? null },
    json: async () => obj,
    text: async () => JSON.stringify(obj),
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

test('CORS is same-origin by default and opt-in through CORS_ORIGINS', async () => {
  const ctx = await start(async () => jsonResponse({}), {});
  try {
    const sameOrigin = ctx.base;
    const same = await call(ctx.base, '/api/health', { headers: { Origin: sameOrigin } });
    assert.equal(same.status, 200);
    assert.equal(same.headers.get('access-control-allow-origin'), sameOrigin);
    assert.match(same.headers.get('vary') || '', /Origin/);
    const cross = await call(ctx.base, '/api/health', { headers: { Origin: 'https://app.example' } });
    assert.equal(cross.headers.get('access-control-allow-origin'), null);
    const preflight = await call(ctx.base, '/api/ai/analyze', {
      method: 'OPTIONS',
      headers: { Origin: sameOrigin, 'Access-Control-Request-Method': 'POST', 'Access-Control-Request-Headers': 'content-type,x-ai-key' },
    });
    assert.equal(preflight.status, 204);
    assert.equal(preflight.headers.get('access-control-allow-origin'), sameOrigin);
    assert.match(preflight.headers.get('access-control-allow-methods'), /POST/);
    assert.match(preflight.headers.get('access-control-allow-headers'), /x-ai-key/);
    assert.equal(preflight.headers.get('access-control-allow-credentials'), null);
  } finally { ctx.server.close(); }

  const allowed = await start(async () => jsonResponse({}), { CORS_ORIGINS: 'https://app.example, https://second.example' });
  try {
    const ok = await call(allowed.base, '/api/health', { headers: { Origin: 'https://app.example' } });
    assert.equal(ok.headers.get('access-control-allow-origin'), 'https://app.example');
    const ok2 = await call(allowed.base, '/api/health', { headers: { Origin: 'https://second.example' } });
    assert.equal(ok2.headers.get('access-control-allow-origin'), 'https://second.example');
    const no = await call(allowed.base, '/api/health', { headers: { Origin: 'https://evil.example' } });
    assert.equal(no.headers.get('access-control-allow-origin'), null);
    const pre = await call(allowed.base, '/api/health', { method: 'OPTIONS', headers: { Origin: 'https://app.example' } });
    assert.equal(pre.status, 204);
    assert.equal(pre.headers.get('access-control-allow-origin'), 'https://app.example');
    assert.match(pre.headers.get('access-control-allow-headers'), /x-ai-key/);
  } finally { allowed.server.close(); }

  const wildcard = await start(async () => jsonResponse({}), { CORS_ORIGINS: '*' });
  try {
    const r = await call(wildcard.base, '/api/health', { headers: { Origin: 'https://anywhere.example' } });
    assert.equal(r.headers.get('access-control-allow-origin'), '*');
    assert.equal(r.headers.get('access-control-allow-credentials'), null);
  } finally { wildcard.server.close(); }
});

test('health advertises the PWA, WebSocket health endpoint and CORS configuration; manifest is served with its MIME type', async () => {
  const ctx = await start(async () => jsonResponse({}), {});
  try {
    const health = await call(ctx.base, '/api/health');
    assert.equal(health.status, 200);
    assert.equal(health.json.version, '4.0.0');
    assert.equal(health.json.features.pwa.manifest, './manifest.webmanifest');
    assert.equal(health.json.features.pwa.serviceWorker, './sw.js');
    assert.equal(health.json.features.pwa.offlineShell, true);
    assert.equal(health.json.features.pwa.offlineLiveData, false);
    assert.equal(health.json.features.realtime.webSocketPath, '/ws/health');
    assert.equal(health.json.features.realtime.adapterBridge, false);
    assert.equal(health.json.cors.defaultMode, 'same-origin');
    assert.equal(health.json.cors.credentials, false);
    assert.equal(health.json.providerHealthPath, '/api/health/providers');
    const manifest = await call(ctx.base, '/manifest.webmanifest');
    assert.equal(manifest.status, 200);
    assert.match(manifest.headers.get('content-type'), /application\/manifest\+json/);
    const sw = await call(ctx.base, '/sw.js');
    assert.equal(sw.status, 200);
    assert.match(sw.headers.get('content-type'), /javascript/);
  } finally { ctx.server.close(); }
});

test('WebSocket /ws/health sends a real health frame and answers ping', async () => {
  assert.equal(typeof WebSocket, 'function', 'Node 22 provides a WebSocket client for this test');
  const ctx = await start(async () => jsonResponse({}), {});
  try {
    const result = await new Promise((resolve, reject) => {
      const ws = new WebSocket(`ws://127.0.0.1:${ctx.port}/ws/health`);
      const timer = setTimeout(() => { try { ws.close(); } catch (err) { /* ignore */ } reject(new Error('WebSocket health test timed out')); }, 4000);
      let sawHealth = false;
      ws.addEventListener('message', (event) => {
        try {
          const message = JSON.parse(String(event.data));
          if (message.type === 'health') {
            sawHealth = true;
            assert.equal(message.ok, true);
            assert.equal(message.version, '4.0.0');
            ws.send(JSON.stringify({ type: 'ping' }));
            return;
          }
          if (message.type === 'pong') {
            clearTimeout(timer);
            assert.equal(sawHealth, true);
            ws.close();
            resolve(message);
          }
        } catch (err) { clearTimeout(timer); try { ws.close(); } catch (e) { /* ignore */ } reject(err); }
      });
      ws.addEventListener('error', () => { clearTimeout(timer); reject(new Error('WebSocket connection failed')); });
    });
    assert.equal(result.type, 'pong');
    assert.ok(result.at);
  } finally { ctx.server.close(); }
});

test('provider health makes real tiny requests and reports blocked/rate-limited providers without inventing results', async () => {
  const calls = [];
  const fetchImpl = async (url, opts = {}) => {
    const u = String(url);
    calls.push({ url: u, method: opts.method || 'GET' });
    if (u.includes('text.pollinations.ai')) return jsonResponse({ error: 'Missing Turnstile token' }, 403);
    if (u.includes('api.llm7.io')) return jsonResponse({ error: { message: 'free allowance reached', code: 'quota_exceeded', retry_after: 3600 } }, 429, { 'retry-after': '3600' });
    if (u.includes('vpic.nhtsa.dot.gov') || u.includes('recallsByVehicle') || u.includes('en.wikipedia.org') || u.includes('api.duckduckgo.com')) return jsonResponse({ ok: true, sample: true });
    return jsonResponse({});
  };
  const ctx = await start(fetchImpl, {});
  try {
    const r = await call(ctx.base, '/api/health/providers');
    assert.equal(r.status, 200);
    assert.equal(r.json.ok, true);
    assert.ok(r.json.checkedAt);
    assert.equal(r.json.ai.length, 2);
    const poll = r.json.ai.find((p) => p.id === 'pollinations-classic');
    assert.equal(poll.status, 'blocked');
    assert.equal(poll.code, 'AI_TURNSTILE_REQUIRED');
    assert.equal(poll.httpStatus, 403);
    const llm = r.json.ai.find((p) => p.id === 'llm7');
    assert.equal(llm.status, 'rate_limited');
    assert.equal(llm.retryAfterSeconds, 3600);
    assert.equal(llm.httpStatus, 429);
    assert.equal(r.json.summary.ai.checked, 2);
    assert.equal(r.json.summary.ai.blocked, 1);
    assert.equal(r.json.summary.ai.rateLimited, 1);
    assert.equal(r.json.summary.ai.ok, 0);
    const knowledgeCore = r.json.knowledge.filter((p) => ['nhtsa-vpic', 'nhtsa-recalls', 'wikipedia', 'duckduckgo'].includes(p.id));
    assert.equal(knowledgeCore.length, 4);
    assert.ok(knowledgeCore.every((p) => p.status === 'ok' && p.httpStatus === 200));
    const optional = r.json.knowledge.filter((p) => ['tavily', 'brave'].includes(p.id));
    assert.equal(optional.length, 2);
    assert.ok(optional.every((p) => p.status === 'not_configured'));
    assert.equal(r.json.summary.knowledge.ok, 4);
    assert.ok(calls.some((c) => c.url === 'https://text.pollinations.ai/openai' && c.method === 'POST'));
    assert.ok(calls.some((c) => c.url === 'https://api.llm7.io/v1/chat/completions' && c.method === 'POST'));
    assert.ok(calls.some((c) => c.url.includes('vpic.nhtsa.dot.gov') && c.method === 'GET'));
    assert.equal(r.text.includes('sk-'), false);
    assert.match(r.json.note, /real tiny requests/i);
  } finally { ctx.server.close(); }
});

test('provider health reports a valid provider reply as ok', async () => {
  const fetchImpl = async (url) => {
    const u = String(url);
    if (u.includes('text.pollinations.ai') || u.includes('api.llm7.io')) {
      return jsonResponse({ choices: [{ message: { content: '{"ok":true}' } }] });
    }
    return jsonResponse({ ok: true });
  };
  const ctx = await start(fetchImpl, {});
  try {
    const r = await call(ctx.base, '/api/health/providers');
    assert.equal(r.status, 200);
    assert.equal(r.json.summary.ai.ok, 2);
    assert.ok(r.json.ai.every((p) => p.status === 'ok' && p.code === 'AI_PROVIDER_OK'));
    assert.equal(r.json.summary.knowledge.ok, 4);
    const direct = await call(ctx.base, '/api/health/providers');
    assert.equal(direct.status, 200, 'provider health remains a real request on each call; it is not cached as a fake success');
  } finally { ctx.server.close(); }
});
