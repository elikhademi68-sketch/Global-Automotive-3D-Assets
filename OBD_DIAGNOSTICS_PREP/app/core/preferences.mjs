// Persistent user preferences for the OBD-II product app.
//
// Only interface preferences live here (theme, connection behaviour and the AI
// provider/model/base selection). The tab-entered AI API key is deliberately NOT
// stored here: it stays in page JavaScript memory for this tab, as documented in
// the security audit. Vehicle identity, live samples and DTC evidence are never
// written to these preferences.

export const PREFS_STORAGE_KEY = 'g3d.obd.ai.preferences.v1';
export const THEME_VALUES = ['dark', 'light', 'system'];
export const AI_PROVIDERS = ['keyless', 'openai', 'gemini', 'anthropic', 'groq', 'openrouter', 'custom'];

export function defaultPreferences() {
  return {
    theme: 'dark',
    autoReconnect: true,
    reconnectAttempts: 2,
    reconnectDelayMs: 350,
    pollIntervalMs: 1200,
    installHintDismissed: false,
    aiProvider: 'keyless',
    aiModel: '',
    aiBaseUrl: '',
    apiBase: '',
  };
}

function clampInt(value, min, max, fallback) {
  const n = Number(value);
  if (!Number.isFinite(n)) return fallback;
  return Math.max(min, Math.min(max, Math.round(n)));
}

export function normalizeApiBase(value) {
  const raw = String(value == null ? '' : value).trim();
  if (!raw) return '';
  let url;
  try { url = new URL(raw); } catch (err) { return ''; }
  if (url.protocol !== 'https:') return '';
  if (url.username || url.password) return '';
  if (url.search || url.hash) return '';
  return raw.replace(/\/+$/, '');
}

export function normalizeAiBaseUrl(value) {
  return normalizeApiBase(value);
}

export function normalizePreferences(raw) {
  const base = defaultPreferences();
  if (!raw || typeof raw !== 'object' || Array.isArray(raw)) return base;
  const out = { ...base };
  out.theme = THEME_VALUES.includes(raw.theme) ? raw.theme : base.theme;
  out.autoReconnect = raw.autoReconnect === undefined ? base.autoReconnect : Boolean(raw.autoReconnect);
  out.reconnectAttempts = clampInt(raw.reconnectAttempts, 1, 5, base.reconnectAttempts);
  out.reconnectDelayMs = clampInt(raw.reconnectDelayMs, 0, 5000, base.reconnectDelayMs);
  out.pollIntervalMs = clampInt(raw.pollIntervalMs, 300, 10000, base.pollIntervalMs);
  out.installHintDismissed = Boolean(raw.installHintDismissed);
  out.aiProvider = AI_PROVIDERS.includes(raw.aiProvider) ? raw.aiProvider : base.aiProvider;
  out.aiModel = typeof raw.aiModel === 'string' ? raw.aiModel.trim().slice(0, 80) : '';
  out.aiBaseUrl = normalizeAiBaseUrl(raw.aiBaseUrl);
  out.apiBase = normalizeApiBase(raw.apiBase);
  // Never accept an API key field in stored preferences, even if a future caller
  // passes one: keys are tab-memory only.
  delete out.apiKey;
  delete out.aiKey;
  return out;
}

export function loadPreferences(storage = (typeof localStorage !== 'undefined' ? localStorage : null), key = PREFS_STORAGE_KEY) {
  if (!storage || typeof storage.getItem !== 'function') return defaultPreferences();
  try {
    const text = storage.getItem(key);
    if (!text) return defaultPreferences();
    return normalizePreferences(JSON.parse(text));
  } catch (err) {
    return defaultPreferences();
  }
}

export function savePreferences(storage, prefs, key = PREFS_STORAGE_KEY) {
  if (!storage || typeof storage.setItem !== 'function') return false;
  try {
    storage.setItem(key, JSON.stringify(normalizePreferences(prefs)));
    return true;
  } catch (err) {
    return false;
  }
}

export function clearPreferences(storage, key = PREFS_STORAGE_KEY) {
  try { if (storage && typeof storage.removeItem === 'function') storage.removeItem(key); } catch (err) { /* ignore */ }
  return defaultPreferences();
}

export function resolveTheme(theme, matchMediaImpl = (typeof matchMedia !== 'undefined' ? matchMedia : null)) {
  if (theme === 'light' || theme === 'dark') return theme;
  if (typeof matchMediaImpl === 'function') {
    try {
      const mq = matchMediaImpl('(prefers-color-scheme: light)');
      if (mq && mq.matches) return 'light';
    } catch (err) { /* fall through to dark */ }
  }
  return 'dark';
}

export function applyTheme(theme, doc = (typeof document !== 'undefined' ? document : null)) {
  const resolved = resolveTheme(theme);
  if (doc && doc.documentElement) {
    doc.documentElement.setAttribute('data-theme', resolved);
    if (doc.documentElement.style) doc.documentElement.style.colorScheme = resolved;
    const meta = doc.querySelector ? doc.querySelector('meta[name="theme-color"]') : null;
    if (meta && typeof meta.setAttribute === 'function') meta.setAttribute('content', resolved === 'light' ? '#f3f8fc' : '#070c12');
  }
  return resolved;
}

export function watchSystemTheme(callback, matchMediaImpl = (typeof matchMedia !== 'undefined' ? matchMedia : null)) {
  if (typeof matchMediaImpl !== 'function') return () => {};
  let mq = null;
  try { mq = matchMediaImpl('(prefers-color-scheme: light)'); } catch (err) { return () => {}; }
  if (!mq || typeof mq.addEventListener !== 'function') return () => {};
  const handler = () => { try { callback(mq.matches ? 'light' : 'dark'); } catch (err) { /* ignore */ } };
  mq.addEventListener('change', handler);
  return () => { try { mq.removeEventListener('change', handler); } catch (err) { /* ignore */ } };
}
