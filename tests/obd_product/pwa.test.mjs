import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  defaultPreferences, normalizePreferences, loadPreferences, savePreferences,
  applyTheme, resolveTheme, normalizeApiBase, PREFS_STORAGE_KEY,
} from '../../OBD_DIAGNOSTICS_PREP/app/core/preferences.mjs';
import {
  detectPlatform, detectCapabilities, compatibilityRows, describeDevice,
  wsHealthUrl, testWebSocketHealth, registerServiceWorker,
} from '../../OBD_DIAGNOSTICS_PREP/app/core/pwa.mjs';

class MemoryStorage {
  constructor() { this.map = new Map(); }
  getItem(k) { return this.map.has(k) ? this.map.get(k) : null; }
  setItem(k, v) { this.map.set(k, String(v)); }
  removeItem(k) { this.map.delete(k); }
}

test('persistent preferences clamp values, persist UI choices and never store an API key', () => {
  const storage = new MemoryStorage();
  const raw = normalizePreferences({
    theme: 'light', autoReconnect: false, reconnectAttempts: 99, reconnectDelayMs: -4,
    pollIntervalMs: 50, installHintDismissed: true, aiProvider: 'custom',
    aiModel: '  model-x  ', aiBaseUrl: 'https://api.example.com/v1/', apiBase: 'http://insecure.example', apiKey: 'should-not-be-stored',
  });
  assert.equal(raw.theme, 'light');
  assert.equal(raw.autoReconnect, false);
  assert.equal(raw.reconnectAttempts, 5);
  assert.equal(raw.reconnectDelayMs, 0);
  assert.equal(raw.pollIntervalMs, 300);
  assert.equal(raw.installHintDismissed, true);
  assert.equal(raw.aiProvider, 'custom');
  assert.equal(raw.aiModel, 'model-x');
  assert.equal(raw.aiBaseUrl, 'https://api.example.com/v1');
  assert.equal(raw.apiBase, '', 'non-HTTPS API base is rejected to same-origin');
  assert.equal('apiKey' in raw, false);
  assert.equal(JSON.stringify(raw).includes('should-not-be-stored'), false);

  assert.equal(savePreferences(storage, raw), true);
  const storedText = storage.getItem(PREFS_STORAGE_KEY);
  assert.equal(storedText.includes('apiKey'), false);
  const loaded = loadPreferences(storage);
  assert.deepEqual(loaded, raw);
  assert.equal(normalizePreferences({ apiBase: 'https://user:pass@api.example.com', aiBaseUrl: 'https://api.example.com/v1?x=1' }).apiBase, '');
  assert.equal(normalizePreferences({ aiBaseUrl: 'https://api.example.com/v1?x=1' }).aiBaseUrl, '');
  assert.equal(normalizeApiBase('https://api.example.com/'), 'https://api.example.com');
});

test('theme resolution applies dark/light/system and updates the document theme', () => {
  assert.equal(resolveTheme('light'), 'light');
  assert.equal(resolveTheme('dark'), 'dark');
  assert.equal(resolveTheme('system', () => ({ matches: true })), 'light');
  assert.equal(resolveTheme('system', () => ({ matches: false })), 'dark');
  const attrs = {};
  const meta = { content: '', setAttribute(k, v) { this[k] = v; } };
  const doc = { documentElement: { style: {}, setAttribute(k, v) { attrs[k] = v; } }, querySelector: () => meta };
  assert.equal(applyTheme('light', doc), 'light');
  assert.equal(attrs['data-theme'], 'light');
  assert.equal(doc.documentElement.style.colorScheme, 'light');
  assert.equal(meta.content, '#f3f8fc');
  assert.equal(applyTheme('dark', doc), 'dark');
  assert.equal(attrs['data-theme'], 'dark');
  assert.equal(defaultPreferences().theme, 'dark');
});

test('browser capability detection reports unsupported APIs honestly on iPhone Safari', () => {
  const iphoneSafari = {
    navigator: {
      userAgent: 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1',
      platform: 'iPhone', maxTouchPoints: 5, onLine: true, language: 'en-US',
    },
    location: { protocol: 'https:', hostname: 'example.org', host: 'example.org' },
    window: { innerWidth: 390, innerHeight: 844, devicePixelRatio: 3, matchMedia: () => ({ matches: false }) },
    isSecureContext: true,
    WebSocketImpl: null,
  };
  const platform = detectPlatform(iphoneSafari);
  assert.equal(platform.isIOS, true);
  assert.equal(platform.isMobile, true);
  assert.equal(platform.https, true);
  assert.equal(platform.secureContext, true);
  assert.equal(platform.browser.label, 'Safari');
  const caps = detectCapabilities(iphoneSafari);
  assert.equal(caps.webSerial.supported, false);
  assert.equal(caps.webBluetooth.supported, false);
  assert.equal(caps.webSocket.supported, false, 'Node test environment has no window.WebSocket in this fixture');
  assert.equal(caps.serviceWorker.supported, false);
  const rows = compatibilityRows(iphoneSafari);
  const serial = rows.find((r) => r.id === 'webserial');
  const ble = rows.find((r) => r.id === 'bluetooth');
  assert.match(serial.status, /Unsupported in this browser/);
  assert.match(serial.detail, /wss:\/\/ ELM327/i);
  assert.match(ble.detail, /does not support the required Web Bluetooth API/i);
  assert.match(ble.detail, /Bluefy|bridge/i);
  assert.equal(rows.find((r) => r.id === 'simulator').tone, 'purple');
  assert.match(describeDevice(iphoneSafari).browserNote, /Safari/i);
});

test('Android Chrome capability rows mark Web Serial and Web Bluetooth available and build wss URLs', () => {
  class FakeWS {}
  const androidChrome = {
    navigator: {
      userAgent: 'Mozilla/5.0 (Linux; Android 15; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36',
      platform: 'Linux armv8l', maxTouchPoints: 5, onLine: true,
      serial: { requestPort: async () => ({}) },
      bluetooth: { requestDevice: async () => ({}) },
      serviceWorker: { register: async () => ({}) },
    },
    location: { protocol: 'https:', hostname: 'app.example.org', host: 'app.example.org' },
    window: { innerWidth: 412, innerHeight: 915, devicePixelRatio: 2.6, WebSocket: FakeWS, matchMedia: () => ({ matches: false }) },
    isSecureContext: true,
    WebSocketImpl: FakeWS,
  };
  const platform = detectPlatform(androidChrome);
  assert.equal(platform.isAndroid, true);
  assert.equal(platform.browser.label, 'Google Chrome');
  const caps = detectCapabilities(androidChrome);
  assert.equal(caps.webSerial.supported, true);
  assert.equal(caps.webBluetooth.supported, true);
  assert.equal(caps.webSocket.supported, true);
  assert.equal(caps.serviceWorker.supported, true);
  const rows = compatibilityRows(androidChrome);
  assert.match(rows.find((r) => r.id === 'webserial').status, /Available in this browser/);
  assert.match(rows.find((r) => r.id === 'bluetooth').status, /Available in this browser/);
  assert.match(rows.find((r) => r.id === 'wsbridge').status, /Available/);
  assert.equal(wsHealthUrl({ protocol: 'https:', host: 'app.example.org' }), 'wss://app.example.org/ws/health');
  assert.equal(wsHealthUrl({ protocol: 'http:', host: '127.0.0.1:8080' }), 'ws://127.0.0.1:8080/ws/health');
  assert.equal(wsHealthUrl({ protocol: 'file:', host: '' }), '');
});

test('WebSocket health helper reports unsupported, success and failure without inventing a result', async () => {
  const unsupported = await testWebSocketHealth({ url: 'wss://example.org/ws/health', WebSocketImpl: null });
  assert.equal(unsupported.status, 'unsupported');
  assert.equal(unsupported.ok, false);
  const noUrl = await testWebSocketHealth({ url: '', WebSocketImpl: class FakeWS {} });
  assert.equal(noUrl.status, 'not_configured');

  class GoodWS {
    constructor(url) {
      this.url = url;
      this.listeners = {};
      this.closed = false;
      setTimeout(() => {
        this.emit('open', {});
        this.emit('message', { data: JSON.stringify({ type: 'health', ok: true, server: 'OBD test', version: '3.0.0' }) });
      }, 0);
    }
    addEventListener(type, fn) { (this.listeners[type] ||= []).push(fn); }
    emit(type, event) { for (const fn of this.listeners[type] || []) fn(event); }
    close() { this.closed = true; }
  }
  const good = await testWebSocketHealth({ url: 'ws://127.0.0.1:1/ws/health', WebSocketImpl: GoodWS, timeoutMs: 1000 });
  assert.equal(good.ok, true);
  assert.equal(good.status, 'connected');
  assert.equal(good.serverVersion, '3.0.0');

  class BadWS {
    constructor() { this.listeners = {}; setTimeout(() => this.emit('error', {}), 0); }
    addEventListener(type, fn) { (this.listeners[type] ||= []).push(fn); }
    emit(type, event) { for (const fn of this.listeners[type] || []) fn(event); }
    close() {}
  }
  const bad = await testWebSocketHealth({ url: 'wss://static.example/ws', WebSocketImpl: BadWS, timeoutMs: 1000 });
  assert.equal(bad.ok, false);
  assert.equal(bad.status, 'failed');
  assert.match(bad.message, /failed|static preview/i);
});

test('service worker registration reports unsupported and HTTPS-required states honestly', async () => {
  const unsupported = await registerServiceWorker({ nav: {}, loc: { protocol: 'http:', host: 'localhost' }, win: {} });
  assert.equal(unsupported.status, 'unsupported');
  assert.equal(unsupported.supported, false);
  const noHttps = await registerServiceWorker({
    nav: { serviceWorker: { register: async () => ({}) } },
    loc: { protocol: 'http:', hostname: 'example.org', host: 'example.org' },
    win: {},
  });
  assert.equal(noHttps.status, 'https_required');
  assert.equal(noHttps.supported, true);
  assert.match(noHttps.note, /HTTPS/);
});
