// Platform compatibility, PWA state and health helpers.
//
// Feature detection is honest: an absent browser API is reported as unsupported,
// never as PASS. On iPhone Safari there is no Web Serial and no Web Bluetooth;
// Wi-Fi ELM327 adapters need a wss:// bridge, and BLE needs a browser/bridge
// that actually exposes the API (the app tests navigator.bluetooth live).

export function detectBrowser(nav = {}) {
  const ua = String(nav.userAgent || '');
  const dataBrands = nav.userAgentData && Array.isArray(nav.userAgentData.brands) ? nav.userAgentData.brands : null;
  if (/Bluefy/i.test(ua)) return { id: 'bluefy', label: 'Bluefy', engine: 'WebKit', note: 'iOS browser that may expose Web Bluetooth/Web Serial; the app still feature-detects the API.' };
  if (dataBrands) {
    const names = dataBrands.map((b) => String(b.brand || ''));
    if (names.some((n) => /Microsoft Edge/i.test(n))) return { id: 'edge', label: 'Microsoft Edge', engine: 'Chromium', note: 'Chromium-based browser.' };
    if (names.some((n) => /Google Chrome/i.test(n))) return { id: 'chrome', label: 'Google Chrome', engine: 'Chromium', note: 'Chromium-based browser.' };
    if (names.some((n) => /Opera/i.test(n))) return { id: 'opera', label: 'Opera', engine: 'Chromium', note: 'Chromium-based browser.' };
  }
  if (/CriOS/i.test(ua)) return { id: 'chrome-ios', label: 'Chrome on iOS', engine: 'WebKit', note: 'Chrome on iOS uses WebKit; browser APIs depend on the iOS engine.' };
  if (/FxiOS/i.test(ua)) return { id: 'firefox-ios', label: 'Firefox on iOS', engine: 'WebKit', note: 'Firefox on iOS uses WebKit; browser APIs depend on the iOS engine.' };
  if (/EdgiOS/i.test(ua)) return { id: 'edge-ios', label: 'Edge on iOS', engine: 'WebKit', note: 'Edge on iOS uses WebKit; browser APIs depend on the iOS engine.' };
  if (/Edg\//i.test(ua)) return { id: 'edge', label: 'Microsoft Edge', engine: 'Chromium', note: 'Chromium-based browser.' };
  if (/OPR\//i.test(ua)) return { id: 'opera', label: 'Opera', engine: 'Chromium', note: 'Chromium-based browser.' };
  if (/Chrome\//i.test(ua)) return { id: 'chrome', label: 'Google Chrome', engine: 'Chromium', note: 'Chromium-based browser.' };
  if (/Firefox\//i.test(ua)) return { id: 'firefox', label: 'Mozilla Firefox', engine: 'Gecko', note: 'Gecko-based browser.' };
  if (/Safari\//i.test(ua)) return { id: 'safari', label: 'Safari', engine: 'WebKit', note: 'Safari/WebKit browser.' };
  if (/AppleWebKit/i.test(ua) && /iPhone|iPad|iPod|Mobile/i.test(ua)) return { id: 'ios-webview', label: 'iOS WebKit browser / WebView', engine: 'WebKit', note: 'This iOS browser/user agent does not identify Safari or Chrome. Check the API availability above; an in-app WebView may expose fewer APIs than Safari.' };
  return { id: 'unknown', label: 'Unknown browser', engine: 'unknown', note: 'Browser could not be identified from its user agent.' };
}

export function isStandalone(env = {}) {
  const nav = env.navigator || (typeof navigator !== 'undefined' ? navigator : {});
  const win = env.window || (typeof window !== 'undefined' ? window : {});
  if (nav.standalone === true || win.navigator && win.navigator.standalone === true) return true;
  const mm = env.matchMedia || (typeof win.matchMedia === 'function' ? win.matchMedia.bind(win) : null);
  if (typeof mm === 'function') {
    try {
      if (mm('(display-mode: standalone)').matches) return true;
      if (mm('(display-mode: minimal-ui)').matches) return true;
    } catch (err) { /* ignore */ }
  }
  return false;
}

export function detectPlatform(env = {}) {
  const nav = env.navigator || (typeof navigator !== 'undefined' ? navigator : {});
  const loc = env.location || (typeof location !== 'undefined' ? location : {});
  const win = env.window || (typeof window !== 'undefined' ? window : {});
  const ua = String(nav.userAgent || '');
  const plat = String(nav.platform || (nav.userAgentData && nav.userAgentData.platform) || '');
  const touch = Number(nav.maxTouchPoints || 0) > 0;
  const isIOS = /iPad|iPhone|iPod/i.test(ua) || /iPad|iPhone|iPod/i.test(plat) || (plat === 'MacIntel' && touch);
  const isAndroid = /Android/i.test(ua) || /Android/i.test(plat);
  const isWindows = /Windows/i.test(ua);
  const isMac = /Macintosh|Mac OS X/i.test(ua) && !isIOS;
  const os = isIOS ? 'iOS / iPadOS' : isAndroid ? 'Android' : isWindows ? 'Windows' : isMac ? 'macOS' : 'Other / unknown';
  const browser = detectBrowser(nav);
  const protocol = String(loc.protocol || '');
  const hostname = String(loc.hostname || '');
  const localHost = hostname === 'localhost' || hostname === '127.0.0.1' || hostname === '[::1]';
  const secureContext = typeof env.isSecureContext === 'boolean' ? env.isSecureContext : (protocol === 'https:' || localHost);
  const mm = env.matchMedia || (typeof win.matchMedia === 'function' ? win.matchMedia.bind(win) : null);
  let displayMode = 'browser';
  if (typeof mm === 'function') {
    try {
      for (const mode of ['standalone', 'minimal-ui', 'fullscreen', 'window-controls-overlay']) {
        if (mm('(display-mode: ' + mode + ')').matches) { displayMode = mode; break; }
      }
    } catch (err) { /* ignore */ }
  }
  const standalone = isStandalone({ navigator: nav, window: win, matchMedia: mm });
  return {
    os,
    isIOS,
    isAndroid,
    isMobile: isIOS || isAndroid || /Mobi|Mobile/i.test(ua),
    isDesktop: !isIOS && !isAndroid && (/Windows|Macintosh|Linux/i.test(plat) || !/Mobi|Mobile/i.test(ua)),
    browser,
    protocol,
    hostname,
    localHost,
    secureContext,
    https: protocol === 'https:',
    online: nav.onLine !== false,
    touch,
    standalone,
    displayMode,
    language: String(nav.language || ''),
    platform: plat || 'unknown',
    userAgent: ua || 'unavailable',
    screenWidth: Number(win.innerWidth || 0) || null,
    screenHeight: Number(win.innerHeight || 0) || null,
    devicePixelRatio: Number(win.devicePixelRatio || 0) || null,
    timezone: (() => { try { return Intl.DateTimeFormat().resolvedOptions().timeZone || ''; } catch (err) { return ''; } })(),
  };
}

export function detectCapabilities(env = {}) {
  const nav = env.navigator || (typeof navigator !== 'undefined' ? navigator : {});
  const win = env.window || (typeof window !== 'undefined' ? window : {});
  const platform = detectPlatform(env);
  const serial = Boolean(nav.serial && typeof nav.serial.requestPort === 'function');
  const bluetooth = Boolean(nav.bluetooth && typeof nav.bluetooth.requestDevice === 'function');
  const wsImpl = Object.prototype.hasOwnProperty.call(env, 'WebSocketImpl')
    ? env.WebSocketImpl
    : (typeof win.WebSocket === 'function' ? win.WebSocket : (typeof WebSocket !== 'undefined' ? WebSocket : null));
  const webSocket = typeof wsImpl === 'function';
  const serviceWorker = Boolean(nav.serviceWorker && typeof nav.serviceWorker.register === 'function');
  return {
    platform,
    webSerial: {
      supported: serial,
      label: serial ? 'Web Serial available' : 'Web Serial unsupported in this browser',
      note: serial ? 'Choose a USB/serial ELM327 port from the browser chooser.' : 'Android Chrome/Edge and desktop Chromium browsers expose Web Serial; iPhone Safari does not.',
    },
    webBluetooth: {
      supported: bluetooth,
      label: bluetooth ? 'Web Bluetooth available' : 'Web Bluetooth unsupported in this browser',
      note: bluetooth ? 'Choose a BLE ELM327 adapter from the browser chooser.' : 'Android Chrome/Edge expose Web Bluetooth. iPhone Safari does not expose it; use a wss:// ELM327 bridge, or a browser/bridge such as Bluefy that actually exposes the API.',
    },
    webSocket: {
      supported: webSocket,
      label: webSocket ? 'WebSocket available' : 'WebSocket unsupported in this browser',
      note: webSocket ? 'Wi-Fi ELM327 adapters need a wss:// bridge on an HTTPS page.' : 'This browser has no WebSocket API.',
      secureOnly: platform.https || platform.localHost,
    },
    serviceWorker: {
      supported: serviceWorker,
      label: serviceWorker ? (platform.secureContext ? 'Service Worker available over HTTPS' : 'Service Worker needs HTTPS or localhost') : 'Service Worker unsupported in this browser',
      note: serviceWorker ? 'Required for the installable PWA and cached app shell.' : 'The app still works online without offline shell caching.',
    },
    https: {
      supported: platform.https,
      secureContext: platform.secureContext,
      label: platform.https ? 'HTTPS' : platform.localHost ? 'Localhost (HTTP) — test only' : 'Not HTTPS',
    },
    notifications: {
      supported: typeof (env.Notification || (typeof Notification !== 'undefined' ? Notification : null)) !== 'undefined',
      label: typeof (env.Notification || (typeof Notification !== 'undefined' ? Notification : null)) !== 'undefined' ? 'Notifications API available' : 'Notifications API unsupported',
    },
  };
}

export function compatibilityRows(env = {}) {
  const caps = detectCapabilities(env);
  const p = caps.platform;
  const rows = [];
  rows.push({
    id: 'webserial',
    method: 'USB / serial ELM327 (Web Serial)',
    status: caps.webSerial.supported ? 'Available in this browser' : 'Unsupported in this browser',
    tone: caps.webSerial.supported ? 'ok' : 'warn',
    detail: caps.webSerial.note + (p.isIOS && !caps.webSerial.supported ? ' On iPhone, use a wss:// ELM327 Wi-Fi bridge instead; never assume direct Web Serial.' : ''),
  });
  rows.push({
    id: 'bluetooth',
    method: 'Bluetooth LE ELM327 (Web Bluetooth)',
    status: caps.webBluetooth.supported ? 'Available in this browser' : 'Unsupported in this browser',
    tone: caps.webBluetooth.supported ? 'ok' : 'warn',
    detail: caps.webBluetooth.note + (p.isIOS && !caps.webBluetooth.supported ? ' iPhone Safari does not support the required Web Bluetooth API, so this app does not claim direct BLE compatibility there. Use a Wi-Fi ELM327 wss:// bridge or an iOS browser/bridge (for example Bluefy) that exposes navigator.bluetooth.' : ''),
  });
  const wsTone = caps.webSocket.supported ? (p.secureContext ? 'ok' : 'warn') : 'warn';
  rows.push({
    id: 'wsbridge',
    method: 'Wi-Fi ELM327 via WebSocket bridge',
    status: caps.webSocket.supported ? (p.secureContext ? 'Available (use wss://)' : 'WebSocket present; HTTPS needed for wss://') : 'Unsupported in this browser',
    tone: wsTone,
    detail: caps.webSocket.note + ' A wss:// bridge works from iPhone Safari and Android when the bridge itself is reachable.',
  });
  rows.push({
    id: 'simulator',
    method: 'Labelled simulator',
    status: 'Available (SIMULATOR — not a vehicle)',
    tone: 'purple',
    detail: 'Deterministic UI/protocol testing only. It is labelled on every screen and is never counted as a real adapter or vehicle read.',
  });
  return rows;
}

export function describeDevice(env = {}) {
  const caps = detectCapabilities(env);
  const p = caps.platform;
  return {
    os: p.os,
    browser: p.browser.label,
    browserEngine: p.browser.engine,
    browserNote: p.browser.note,
    mobile: p.isMobile,
    ios: p.isIOS,
    android: p.isAndroid,
    standalone: p.standalone,
    displayMode: p.displayMode,
    protocol: p.protocol || 'unknown',
    hostname: p.hostname || 'unknown',
    secureContext: p.secureContext,
    https: p.https,
    online: p.online,
    touch: p.touch,
    language: p.language || 'unknown',
    platform: p.platform,
    userAgent: p.userAgent,
    screen: p.screenWidth && p.screenHeight ? p.screenWidth + '×' + p.screenHeight + (p.devicePixelRatio ? ' @' + p.devicePixelRatio + 'x' : '') : 'not available',
    capabilities: caps,
  };
}

export function wsHealthUrl(loc = (typeof location !== 'undefined' ? location : {}), path = '/ws/health') {
  const protocol = String(loc.protocol || '');
  const host = String(loc.host || '');
  if (!host) return '';
  const scheme = protocol === 'https:' ? 'wss:' : 'ws:';
  return scheme + '//' + host + path;
}

function addWsListener(ws, type, fn) {
  if (ws && typeof ws.addEventListener === 'function') ws.addEventListener(type, fn);
  else if (ws) ws['on' + type] = fn;
}

export function testWebSocketHealth({ url, WebSocketImpl = (typeof WebSocket !== 'undefined' ? WebSocket : null), timeoutMs = 6000 } = {}) {
  if (typeof WebSocketImpl !== 'function') {
    return Promise.resolve({ ok: false, status: 'unsupported', checkedAt: new Date().toISOString(), url: url || null, message: 'WebSocket is not available in this browser.' });
  }
  if (!url) return Promise.resolve({ ok: false, status: 'not_configured', checkedAt: new Date().toISOString(), url: null, message: 'No WebSocket URL is available for this page.' });
  return new Promise((resolve) => {
    let finished = false;
    let ws = null;
    const started = Date.now();
    const finish = (result) => {
      if (finished) return;
      finished = true;
      clearTimeout(timer);
      try { if (ws && typeof ws.close === 'function') ws.close(); } catch (err) { /* ignore */ }
      resolve({ ...result, url, durationMs: Date.now() - started, checkedAt: new Date().toISOString() });
    };
    const timer = setTimeout(() => finish({ ok: false, status: 'timeout', message: 'The WebSocket health endpoint did not answer within ' + Math.round(timeoutMs / 1000) + ' s.' }), timeoutMs);
    try { ws = new WebSocketImpl(url); } catch (err) {
      finish({ ok: false, status: 'failed', message: err && err.message ? err.message : String(err) });
      return;
    }
    addWsListener(ws, 'open', () => { /* wait for the JSON health frame */ });
    addWsListener(ws, 'message', (event) => {
      let message = null;
      try { message = JSON.parse(String(event && event.data != null ? event.data : '')); } catch (err) { message = null; }
      if (message && message.type === 'health' && message.ok === true) {
        finish({ ok: true, status: 'connected', message: 'Server WebSocket health frame received.', server: message.server || null, serverVersion: message.version || null, serverAt: message.at || null });
      } else {
        finish({ ok: false, status: 'failed', message: 'The WebSocket answered with an unexpected message.', detail: message });
      }
    });
    addWsListener(ws, 'error', () => finish({ ok: false, status: 'failed', message: 'WebSocket connection failed. A static preview has no product server; use the product server (Docker) or a deployed backend.' }));
    addWsListener(ws, 'close', (event) => {
      if (!finished) finish({ ok: false, status: 'closed', message: 'The WebSocket closed before a health frame arrived.' + (event && event.code ? ' Code ' + event.code + '.' : '') });
    });
  });
}

export function setupInstallPrompt(win = (typeof window !== 'undefined' ? window : null)) {
  const controller = { available: false, installed: false, event: null, prompt: null };
  if (!win || typeof win.addEventListener !== 'function') return controller;
  win.addEventListener('beforeinstallprompt', (event) => {
    try { event.preventDefault(); } catch (err) { /* ignore */ }
    controller.event = event;
    controller.available = true;
    try { if (typeof controller.onChange === 'function') controller.onChange(); } catch (err) { /* ignore */ }
  });
  win.addEventListener('appinstalled', () => {
    controller.installed = true;
    controller.available = false;
    controller.event = null;
    try { if (typeof controller.onChange === 'function') controller.onChange(); } catch (err) { /* ignore */ }
  });
  controller.prompt = async () => {
    if (!controller.event) return { outcome: 'unavailable', note: 'No install prompt is available. On iPhone Safari use Share → Add to Home Screen.' };
    try {
      const event = controller.event;
      controller.event = null;
      controller.available = false;
      await event.prompt();
      const choice = await event.userChoice;
      return { outcome: choice && choice.outcome ? choice.outcome : 'unknown', note: choice && choice.platform ? 'Platform: ' + choice.platform : null };
    } catch (err) {
      return { outcome: 'failed', note: err && err.message ? err.message : String(err) };
    } finally {
      try { if (typeof controller.onChange === 'function') controller.onChange(); } catch (err) { /* ignore */ }
    }
  };
  return controller;
}

export async function registerServiceWorker({ nav = (typeof navigator !== 'undefined' ? navigator : null), loc = (typeof location !== 'undefined' ? location : null), win = (typeof window !== 'undefined' ? window : null), onUpdate = null, onState = null, onMessage = null } = {}) {
  const platform = detectPlatform({ navigator: nav, location: loc, window: win });
  if (!nav || !nav.serviceWorker || typeof nav.serviceWorker.register !== 'function') {
    return { status: 'unsupported', supported: false, note: 'This browser has no Service Worker API; the app still runs online.' };
  }
  if (!platform.secureContext) {
    return { status: 'https_required', supported: true, note: 'Service Worker registration needs HTTPS (or localhost). This page is not a secure context.' };
  }
  try {
    const registration = await nav.serviceWorker.register('./sw.js', { scope: './', updateViaCache: 'none' });
    const state = { status: 'registered', supported: true, registration, waiting: Boolean(registration.waiting), installing: Boolean(registration.installing), controlled: Boolean(nav.serviceWorker.controller), updateAvailable: Boolean(registration.waiting), note: 'The cached app shell works offline. Live ECU data and online AI still need the adapter/network.' };
    const notify = () => { try { if (typeof onState === 'function') onState({ ...state, waiting: Boolean(registration.waiting), installing: Boolean(registration.installing), controlled: Boolean(nav.serviceWorker.controller), updateAvailable: Boolean(registration.waiting) }); } catch (err) { /* ignore */ } };
    const found = () => {
      const worker = registration.installing;
      if (!worker) return;
      worker.addEventListener('statechange', () => {
        if (worker.state === 'installed' && nav.serviceWorker.controller) {
          state.updateAvailable = true;
          state.waiting = true;
          notify();
          try { if (typeof onUpdate === 'function') onUpdate({ status: 'update_available', note: 'A new app shell is ready. Reload to use the update; the current session stays in memory until you reload.' }); } catch (err) { /* ignore */ }
        }
      });
    };
    if (registration.waiting && nav.serviceWorker.controller) {
      state.updateAvailable = true;
      try { if (typeof onUpdate === 'function') onUpdate({ status: 'update_available', note: 'A new app shell is ready. Reload to use the update; the current session stays in memory until you reload.' }); } catch (err) { /* ignore */ }
    }
    registration.addEventListener('updatefound', found);
    nav.serviceWorker.addEventListener('controllerchange', () => {
      state.controlled = true;
      notify();
    });
    nav.serviceWorker.addEventListener('message', (event) => {
      try { if (typeof onMessage === 'function') onMessage(event && event.data ? event.data : null); } catch (err) { /* ignore */ }
    });
    const checkForUpdate = async () => {
      try { await registration.update(); return { ok: true, waiting: Boolean(registration.waiting) }; }
      catch (err) { return { ok: false, message: err && err.message ? err.message : String(err) }; }
    };
    const applyUpdate = async () => {
      const waiting = registration.waiting;
      if (!waiting) return { ok: false, note: 'No waiting update.' };
      try { waiting.postMessage({ type: 'SKIP_WAITING' }); return { ok: true, note: 'Reloading with the updated app shell.' }; }
      catch (err) { return { ok: false, message: err && err.message ? err.message : String(err) }; }
    };
    return { ...state, checkForUpdate, applyUpdate };
  } catch (err) {
    return { status: 'failed', supported: true, note: 'Service Worker registration failed: ' + (err && err.message ? err.message : String(err)) };
  }
}
