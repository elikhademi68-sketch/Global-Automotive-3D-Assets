// Browser client for the OBD product server (/api/health, /api/ai/analyze,
// /api/knowledge/search, /api/vehicle/decode). No key is stored in this file
// or in localStorage. A user-supplied key, when configured in the tab, is sent
// only in a request header to this product's server, which forwards it to the
// chosen OpenAI-compatible provider; the server never echoes it back.

export class OnlineError extends Error {
  constructor(code, message, detail) {
    super(message);
    this.name = 'OnlineError';
    this.code = code;
    this.detail = detail || null;
  }
}

async function readJsonResponse(res) {
  const text = await res.text();
  try { return text ? JSON.parse(text) : null; } catch (err) { return { raw: text }; }
}

export class OnlineClient {
  constructor({ apiBase = '', timeoutMs = 30000, apiToken = '' } = {}) {
    this.apiBase = String(apiBase || '').replace(/\/$/, '');
    this.timeoutMs = timeoutMs;
    this.apiToken = String(apiToken || '').trim();
  }

  setApiToken(token = '') {
    this.apiToken = String(token || '').trim();
  }

  async request(path, { method = 'GET', body = null, token = '', signal = null, timeoutMs = this.timeoutMs } = {}) {
    const headers = { accept: 'application/json' };
    if (body != null) headers['content-type'] = 'application/json';
    if (this.apiToken) headers['x-obd-token'] = this.apiToken;
    if (token && token.apiKey) headers['x-ai-key'] = token.apiKey;
    if (token && token.baseUrl) headers['x-ai-base-url'] = token.baseUrl;
    if (token && token.model) headers['x-ai-model'] = token.model;
    if (token && token.provider) headers['x-ai-provider'] = token.provider;
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), timeoutMs);
    const onAbort = () => controller.abort();
    if (signal) {
      if (signal.aborted) controller.abort();
      else signal.addEventListener('abort', onAbort, { once: true });
    }
    let res;
    try {
      res = await fetch(this.apiBase + path, {
        method,
        headers,
        body: body != null ? JSON.stringify(body) : undefined,
        signal: controller.signal,
        cache: 'no-store',
      });
    } catch (err) {
      clearTimeout(timer);
      if (signal) signal.removeEventListener('abort', onAbort);
      if (err && err.name === 'AbortError') throw new OnlineError('ABORTED_OR_TIMEOUT', 'The request was cancelled or timed out.');
      throw new OnlineError('SERVER_UNREACHABLE', 'Could not reach the app server. Check that the product server is running (FreeMilk Run / Docker) and that this page was opened from it.');
    }
    clearTimeout(timer);
    if (signal) signal.removeEventListener('abort', onAbort);
    const data = await readJsonResponse(res);
    if (!res.ok) {
      const error = data && data.error ? data.error : {};
      throw new OnlineError(error.code || 'HTTP_' + res.status, error.message || ('Server returned HTTP ' + res.status), { status: res.status, ...(error.detail ? { detail: error.detail } : {}) });
    }
    return data;
  }

  async health() {
    return this.request('/api/health', { timeoutMs: 8000 });
  }

  async providerHealth({ probe = '' } = {}) {
    const suffix = probe ? '?probe=' + encodeURIComponent(String(probe)) : '';
    return this.request('/api/health/providers' + suffix, { timeoutMs: 35000 });
  }

  async decodeVin(vin) {
    return this.request('/api/vehicle/decode', { method: 'POST', body: { vin }, timeoutMs: 15000 });
  }

  async retrieveKnowledge(payload) {
    return this.request('/api/knowledge/search', { method: 'POST', body: payload, timeoutMs: 20000 });
  }

  async analyze(evidence, token) {
    return this.request('/api/ai/analyze', { method: 'POST', body: evidence, token, timeoutMs: 60000 });
  }
}
