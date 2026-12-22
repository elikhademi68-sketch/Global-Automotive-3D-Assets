// Boot the OBD-II Online AI Diagnostics product PWA.
import { DiagnosticSession } from './core/session.mjs';
import { mountUi } from './ui.mjs';
import { loadPreferences, savePreferences, normalizePreferences } from './core/preferences.mjs';
import { registerServiceWorker, setupInstallPrompt } from './core/pwa.mjs';

function safeStorage() {
  try { return window.localStorage; } catch (err) { return null; }
}

const storage = safeStorage();
let preferences = loadPreferences(storage);
const session = new DiagnosticSession({
  storage,
  isHidden: () => (typeof document !== 'undefined' ? Boolean(document.hidden) : false),
  autoReconnect: preferences.autoReconnect,
  reconnectAttempts: preferences.reconnectAttempts,
  reconnectDelayMs: preferences.reconnectDelayMs,
});
session.setAutoReconnect({ enabled: preferences.autoReconnect, attempts: preferences.reconnectAttempts, delayMs: preferences.reconnectDelayMs });
session.setApiBase(preferences.apiBase);
session.setAiToken({ apiKey: '', baseUrl: preferences.aiBaseUrl, model: preferences.aiModel, provider: preferences.aiProvider });

const installPrompt = setupInstallPrompt(typeof window !== 'undefined' ? window : null);
const pwaState = {
  status: 'not_registered',
  supported: false,
  updateAvailable: false,
  updateNote: null,
  controlled: false,
  note: 'Service worker registration has not run yet.',
  registration: null,
  reloadAfterUpdate: false,
};
const savePrefs = (prefs) => { preferences = normalizePreferences(prefs); savePreferences(storage, preferences); };
const ui = mountUi(session, {}, { preferences, savePreferences: savePrefs, pwa: pwaState, installPrompt });

// Read-only supporting state for browser verification. The AI key in the
// session remains tab memory only and is never written to preferences/reports.
window.__obdApp = { session, ui, preferences, pwa: pwaState };

async function initPwa() {
  if (typeof window === 'undefined' || typeof navigator === 'undefined') return;
  const supported = Boolean(navigator.serviceWorker && typeof navigator.serviceWorker.register === 'function');
  pwaState.supported = supported;
  if (!supported) {
    pwaState.status = 'unsupported';
    pwaState.note = 'This browser has no Service Worker API; the app works online but there is no cached offline app shell.';
    ui.render();
    return;
  }
  pwaState.status = 'registering';
  ui.render();
  const result = await registerServiceWorker({
    onUpdate: (info) => {
      pwaState.updateAvailable = true;
      pwaState.updateNote = info && info.note ? info.note : 'A new app shell is ready.';
      ui.render();
    },
    onState: (state) => {
      Object.assign(pwaState, {
        status: state.status || pwaState.status,
        waiting: Boolean(state.waiting),
        installing: Boolean(state.installing),
        controlled: Boolean(state.controlled),
        updateAvailable: Boolean(state.updateAvailable || pwaState.updateAvailable),
        note: state.note || pwaState.note,
        registration: state.registration || pwaState.registration,
      });
      if (pwaState.reloadAfterUpdate && pwaState.controlled) {
        pwaState.reloadAfterUpdate = false;
        pwaState.status = 'applying_update';
        ui.render();
        setTimeout(() => { try { window.location.reload(); } catch (err) { /* ignore */ } }, 250);
        return;
      }
      ui.render();
    },
  });
  Object.assign(pwaState, result);
  ui.render();
  // Automatic update detection: the browser also checks sw.js on navigation;
  // this explicit check on load and when the tab becomes visible/online only
  // detects an update and announces it. It never replaces the running session
  // until the user chooses "Reload to use the update".
  if (typeof result.checkForUpdate === 'function') {
    result.checkForUpdate().catch(() => {});
    document.addEventListener('visibilitychange', () => {
      if (!document.hidden && typeof pwaState.checkForUpdate === 'function') pwaState.checkForUpdate().catch(() => {});
    });
    window.addEventListener('online', () => {
      if (typeof pwaState.checkForUpdate === 'function') pwaState.checkForUpdate().catch(() => {});
    });
  }
}

initPwa().catch((err) => {
  pwaState.status = 'failed';
  pwaState.note = 'Service Worker registration failed: ' + (err && err.message ? err.message : String(err));
  ui.render();
});

// Read-only supporting state. The reference files are generic DTC knowledge
// and stored visual assets; they are not a vehicle profile.
session.refreshServerHealth().catch(() => {});
session.loadReferenceData().catch((err) => {
  if (ui && ui.toast) ui.toast('Generic references could not be loaded: ' + (err && err.message ? err.message : String(err)), 'err');
});
