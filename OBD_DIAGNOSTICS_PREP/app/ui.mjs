// Product UI for the OBD-II Online AI Diagnostics workspace.
// All dynamic text is inserted with textContent / DOM nodes, never innerHTML.
// No sample vehicle data is shown next to live data; a simulator session is
// labelled as a simulator on every screen.

import { discoverTransports } from './core/transports.mjs';
import { DEFAULT_LIVE_PIDS, PID_DEFS, pidName } from './core/pids.mjs';
import { buildKnowledgeIndex, findAssetsForComponent, assetRawUrl, assetPreviewUrl, loadDataset } from './core/datasets.mjs';
import { clearGuard } from './core/obd2.mjs';
import { liveSummary } from './core/analysis.mjs';
import { reportToMarkdown } from './core/report.mjs';
import { loadPreferences, savePreferences as persistPreferences, normalizePreferences, defaultPreferences, normalizeApiBase, normalizeAiBaseUrl, applyTheme, resolveTheme, THEME_VALUES } from './core/preferences.mjs';
import { detectPlatform, detectCapabilities, compatibilityRows, describeDevice, wsHealthUrl, testWebSocketHealth, setupInstallPrompt } from './core/pwa.mjs';
import { KEYED_PROVIDER_OPTIONS } from './core/providers.mjs';

const AI_PROVIDER_CHOICES = [
  ['keyless', 'Keyless — free providers (no key)'],
  ...KEYED_PROVIDER_OPTIONS.map((p) => [p.id, p.name + ' (key required)']),
];

export const MOBILE_NAV = [
  { id: 'dashboard', label: 'Dashboard' },
  { id: 'connect', label: 'Connect Vehicle' },
  { id: 'live', label: 'Live Diagnostics' },
  { id: 'ai', label: 'AI Diagnosis' },
  { id: 'commands', label: 'Fault Codes' },
  { id: 'vehicle', label: 'Vehicle Information' },
  { id: 'report', label: 'Reports' },
  { id: 'settings', label: 'Settings' },
];

export const SCREENS = [
  { id: 'dashboard', num: 1, title: 'Dashboard', nav: 'Dashboard', desc: 'Mobile overview of this session: adapter, ECU, live data, DTCs, AI and evidence. Live values only appear after a real ECU or labelled simulator read.' },
  { id: 'home', num: 2, title: 'Adapter Connection & Diagnostics', nav: 'Connection', desc: 'Connect an adapter, diagnose the connection/init state and read the ECU. Nothing is preloaded from a vehicle database.' },
  { id: 'connect', num: 3, title: 'Connect Vehicle', nav: 'Connect', desc: 'Choose a transport this browser actually supports, check connection compatibility and reconnect after an unexpected adapter loss.' },
  { id: 'live', num: 4, title: 'Live Vehicle Data', nav: 'Live Data', desc: 'Supported Mode 01 PIDs streamed from the connected ECU, with age and staleness shown; never filled in with fake values.' },
  { id: 'ai', num: 5, title: 'AI Diagnostic Analysis', nav: 'AI Analysis', desc: 'Online AI reasoning over the observed evidence, plus evidence/source details and a separately labelled local triage.' },
  { id: 'rootcause', num: 6, title: 'Recommended Next Actions', nav: 'Next Actions', desc: 'Ranked possible causes with evidence classifications, supporting/contradicting evidence, gaps and the next confirming test.' },
  { id: 'visual', num: 7, title: '3D Evidence & Component View', nav: '3D View', desc: 'Generic stored component models shown as a visual reference only — not a fitment, wiring or physical fault-location claim.' },
  { id: 'repair', num: 8, title: 'Repair Guidance', nav: 'Repair', desc: 'Repair guidance, tools, driving risk and expected post-repair result. A cause is confirmed only by a recorded measured test.' },
  { id: 'commands', num: 9, title: 'DTC Scanning & OBD Commands', nav: 'Fault Codes', desc: 'Fault codes (Mode 03/07/0A), read-only requests and the explicit, guarded Mode 04 clear. Every command and raw answer is logged.' },
  { id: 'recheck', num: 10, title: 'Recheck & Verification', nav: 'Recheck', desc: 'Re-read the ECU after a repair or clear and record a measured confirmation test. Clearing a code is not a repair.' },
  { id: 'report', num: 11, title: 'Diagnostic Report', nav: 'Report', desc: 'Export the observed session evidence, evidence/source details, analysis and hardware-validation state.' },
  { id: 'vehicle', num: 12, title: 'Vehicle Identification', nav: 'Vehicle', desc: 'Vehicle and ECU identity read over Mode 09, plus an optional online NHTSA vPIC VIN decode.' },
  { id: 'settings', num: 13, title: 'Settings', nav: 'Settings', desc: 'Theme, automatic reconnect, persistent preferences, PWA install/update, AI provider and server API base. The AI key stays in this tab only.' },
  { id: 'testing', num: 14, title: 'Diagnostic Testing Dashboard', nav: 'Testing', desc: 'Device/browser capabilities, PWA install state, HTTPS, WebSocket, backend and provider health, adapter state, last ECU communication and honest test results.' },
];

function h(tag, attrs, ...kids) {
  const node = document.createElement(tag);
  if (attrs) {
    for (const [k, v] of Object.entries(attrs)) {
      if (v == null || v === false) continue;
      if (k === 'class') node.className = String(v);
      else if (k === 'text') node.textContent = String(v);
      else if (k === 'value') node.value = String(v);
      else if (k === 'checked' || k === 'disabled' || k === 'selected' || k === 'readOnly') node[k] = Boolean(v);
      else if (k === 'dataset') Object.assign(node.dataset, v);
      else if (k === 'style') node.style.cssText = String(v);
      else if (k.startsWith('on') && typeof v === 'function') node.addEventListener(k.slice(2).toLowerCase(), v);
      else node.setAttribute(k, v === true ? '' : String(v));
    }
  }
  for (const kid of kids.flat(Infinity)) {
    if (kid == null || kid === false) continue;
    node.append(kid instanceof Node ? kid : document.createTextNode(String(kid)));
  }
  return node;
}

function badge(text, tone) { return h('span', { class: 'badge' + (tone ? ' ' + tone : ''), text }); }
function card(title, ...kids) { return h('div', { class: 'card' }, title ? h('h3', { text: title }) : null, ...kids); }
function subcard(title, ...kids) { return h('div', { class: 'subcard' }, title ? h('div', { class: 'strong small mb8', text: title }) : null, ...kids); }
function emptyState(title, text) { return h('div', { class: 'empty' }, h('strong', { text: title }), h('div', { class: 'small', text })); }
function kv(pairs) {
  const dl = h('dl', { class: 'kv' });
  for (const [k, v] of pairs) {
    if (v == null || v === '') continue;
    dl.append(h('dt', { text: k }), h('dd', {}, v instanceof Node ? v : document.createTextNode(String(v))));
  }
  return dl;
}
function formatTime(value) {
  if (!value) return '—';
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return String(value);
  return d.toLocaleString(undefined, { month: 'short', day: '2-digit', hour: '2-digit', minute: '2-digit', second: '2-digit' });
}
function relativeAge(value) {
  if (!value) return '—';
  const ms = Date.now() - new Date(value).getTime();
  if (!Number.isFinite(ms)) return '—';
  if (ms < 1000) return 'just now';
  if (ms < 60000) return Math.round(ms / 1000) + ' s ago';
  return Math.round(ms / 60000) + ' min ago';
}
function pct(confidence) { return confidence == null ? 'not scored' : Math.round(confidence * 100) + '%'; }
function maskVin(vin) { if (!vin) return 'VIN not returned'; return vin.length > 8 ? vin.slice(0, 4) + '…' + vin.slice(-4) : vin; }
function toneForStatus(status) {
  if (['connected', 'ok', 'yes'].includes(status)) return 'ok';
  if (['error', 'failed', 'key_missing', 'unavailable'].includes(status)) return 'err';
  if (['connecting', 'loading', 'attention_threshold_active'].includes(status)) return 'info';
  return '';
}

function svgSpark(samples, width = 180, height = 32) {
  const ns = 'http://www.w3.org/2000/svg';
  const svg = document.createElementNS(ns, 'svg');
  svg.setAttribute('viewBox', '0 0 ' + width + ' ' + height);
  svg.setAttribute('class', 'spark');
  svg.setAttribute('aria-hidden', 'true');
  if (!Array.isArray(samples) || samples.length < 2) {
    const line = document.createElementNS(ns, 'line');
    line.setAttribute('x1', '0'); line.setAttribute('y1', String(height - 2)); line.setAttribute('x2', String(width)); line.setAttribute('y2', String(height - 2));
    line.setAttribute('stroke', 'rgba(142,160,181,.45)'); line.setAttribute('stroke-dasharray', '4 4'); line.setAttribute('stroke-width', '1.5');
    svg.append(line);
    return svg;
  }
  const vals = samples.slice(-60).map((s) => Number(s.value)).filter(Number.isFinite);
  if (vals.length < 2) return svg;
  const min = Math.min(...vals), max = Math.max(...vals);
  const span = max - min || 1;
  const pts = vals.map((v, i) => [((i / (vals.length - 1)) * (width - 4)) + 2, height - 3 - ((v - min) / span) * (height - 8)]);
  const path = document.createElementNS(ns, 'polyline');
  path.setAttribute('points', pts.map((p) => p[0].toFixed(1) + ',' + p[1].toFixed(1)).join(' '));
  path.setAttribute('fill', 'none'); path.setAttribute('stroke', 'var(--accent)'); path.setAttribute('stroke-width', '1.8'); path.setAttribute('stroke-linejoin', 'round'); path.setAttribute('stroke-linecap', 'round');
  svg.append(path);
  return svg;
}

export function mountUi(session, roots = {}, runtime = {}) {
  const root = roots.root || document.getElementById('app');
  const modalRoot = roots.modalRoot || document.getElementById('modalRoot');
  const toastRoot = roots.toastRoot || document.getElementById('toastRoot');
  const storage = typeof localStorage !== 'undefined' ? localStorage : null;
  const preferences = normalizePreferences(runtime.preferences || loadPreferences(storage));
  const persist = typeof runtime.savePreferences === 'function'
    ? runtime.savePreferences
    : (prefs) => persistPreferences(storage, prefs);
  const pwa = runtime.pwa || { status: 'not_started', updateAvailable: false, note: 'PWA service worker state is not available in this context.' };
  const installPrompt = runtime.installPrompt || setupInstallPrompt(typeof window !== 'undefined' ? window : null);
  const ui = {
    session, root, modalRoot, toastRoot,
    preferences, pwa, installPrompt,
    resolvedTheme: applyTheme(preferences.theme),
    activeScreen: 'dashboard',
    busy: null,
    selectedAssetId: null,
    selectedDtcCode: null,
    genericCategory: 'Engine_Components',
    modelViewerState: 'idle',
    savedView: null,
    drawerOpen: false,
    serverHealth: null,
    networkOnline: typeof navigator === 'undefined' ? true : navigator.onLine !== false,
    selfTestResults: [],
    selfTestRunning: false,
    selfTestAt: null,
    providerHealth: session.state.providerHealth || { status: 'not_run', checkedAt: null, ai: null, knowledge: null, error: null },
  };
  let renderQueued = false;
  installPrompt.onChange = () => { scheduleRender(); };

  function toast(message, tone = '') {
    if (!toastRoot) return;
    const node = h('div', { class: 'toast ' + tone, text: message });
    toastRoot.append(node);
    setTimeout(() => { try { node.remove(); } catch (e) { /* ignore */ } }, 5200);
  }

  function updatePreferences(patch) {
    const next = normalizePreferences({ ...ui.preferences, ...patch });
    Object.assign(ui.preferences, next);
    try { persist(ui.preferences); } catch (err) { /* storage may be unavailable */ }
    ui.resolvedTheme = applyTheme(ui.preferences.theme);
    return ui.preferences;
  }

  function setTheme(theme) {
    const next = THEME_VALUES.includes(theme) ? theme : 'dark';
    updatePreferences({ theme: next });
    toast('Theme: ' + next + (next === 'system' ? ' (follows this device)' : '') + '. Saved on this device.', 'ok');
    render();
  }

  function networkPill() {
    const online = typeof navigator === 'undefined' ? ui.networkOnline : navigator.onLine !== false;
    return h('span', { class: 'top-pill' }, h('span', { class: 'dot ' + (online ? 'ok' : 'warn') }), online ? 'Online' : 'Offline');
  }

  function currentAppUrl() {
    try { return String(location.href).split('#')[0]; } catch (err) { return ''; }
  }

  function isSecurePage() {
    try { return location.protocol === 'https:' || location.hostname === 'localhost' || location.hostname === '127.0.0.1'; } catch (err) { return false; }
  }

  function applyShellUpdate() {
    const pwaState = ui.pwa || {};
    if (typeof pwaState.applyUpdate !== 'function') {
      toast('The app shell update control is not available in this context. Reload the page after a new version is published.', 'info');
      return;
    }
    ui.pwa.reloadAfterUpdate = true;
    Promise.resolve(pwaState.applyUpdate()).then((result) => {
      if (result && result.ok) {
        toast('Update accepted. The page reloads when the new service worker takes control.', 'ok');
      } else {
        ui.pwa.reloadAfterUpdate = false;
        toast((result && (result.note || result.message)) || 'No app-shell update is waiting.', 'info');
      }
    }).catch((err) => {
      ui.pwa.reloadAfterUpdate = false;
      toast('Could not apply the app-shell update: ' + (err && err.message ? err.message : String(err)), 'err');
    });
  }

  function checkShellUpdate() {
    const pwaState = ui.pwa || {};
    if (typeof pwaState.checkForUpdate !== 'function') {
      toast('This context cannot check for an app-shell update (service worker not registered).', 'info');
      return;
    }
    Promise.resolve(pwaState.checkForUpdate()).then((result) => {
      if (result && result.ok) {
        toast(result.waiting ? 'An app-shell update is ready to reload.' : 'No newer app shell was found.', result.waiting ? 'ok' : 'info');
      } else {
        toast('Update check failed: ' + ((result && result.message) || 'unknown error'), 'err');
      }
      render();
    }).catch((err) => toast('Update check failed: ' + (err && err.message ? err.message : String(err)), 'err'));
  }

  function installApp() {
    if (installPrompt && installPrompt.installed) { toast('This app is already installed.', 'ok'); return; }
    if (installPrompt && installPrompt.available && typeof installPrompt.prompt === 'function') {
      Promise.resolve(installPrompt.prompt()).then((result) => {
        if (result && result.outcome === 'accepted') toast('Install accepted. The app should appear on your home screen.', 'ok');
        else if (result && result.outcome === 'dismissed') toast('Install dismissed. You can install it later from the browser menu.', 'info');
        else toast((result && result.note) || 'No install prompt appeared. On iPhone use Share → Add to Home Screen; on Android use Chrome menu → Install app.', 'info');
        render();
      }).catch((err) => toast('Install prompt failed: ' + (err && err.message ? err.message : String(err)), 'err'));
      return;
    }
    const platform = detectPlatform();
    toast(platform.isIOS
      ? 'On iPhone/iPad: open this HTTPS page in Safari, tap Share → Add to Home Screen, then confirm Add.'
      : 'Install prompt is not available yet. In Chrome/Edge use the browser menu → Install app. The app must be served over HTTPS with a valid manifest and service worker.', 'info');
  }

  function closeModal() { if (modalRoot) modalRoot.replaceChildren(); }
  function openModal(title, bodyNodes, actions, wide = false) {
    if (!modalRoot) return;
    const modal = h('div', { class: 'modal' + (wide ? ' wide' : ''), role: 'dialog', 'aria-modal': 'true', 'aria-label': title },
      h('div', { class: 'modal-head' }, h('h3', { text: title }), h('button', { type: 'button', class: 'btn small ghost', onclick: closeModal, 'aria-label': 'Close dialog' }, 'Close')),
      h('div', { class: 'modal-body' }, ...bodyNodes),
      actions ? h('div', { class: 'modal-actions' }, ...actions) : null
    );
    modalRoot.replaceChildren(h('div', { class: 'modal-backdrop', onclick: (ev) => { if (ev.target === ev.currentTarget) closeModal(); } }, modal));
  }

  async function runAction(label, fn, { quiet = false } = {}) {
    if (ui.busy) { if (!quiet) toast('Please wait: ' + ui.busy + ' is still running.'); return null; }
    ui.busy = label;
    render();
    try {
      const result = await fn();
      if (!quiet) toast(label + ' finished.', 'ok');
      return result;
    } catch (err) {
      toast((err && err.message ? err.message : String(err)), 'err');
      return null;
    } finally {
      ui.busy = null;
      render();
    }
  }

  function openSettings() {
    const current = session.getAiSettings ? session.getAiSettings() : { apiKey: '', baseUrl: '', model: '', provider: 'keyless' };
    const provider = h('select', { class: 'input' }, ...AI_PROVIDER_CHOICES.map(([v, t]) => h('option', { value: v, text: t })));
    provider.value = AI_PROVIDER_CHOICES.some(([v]) => v === current.provider) ? current.provider : 'keyless';
    const key = h('input', { class: 'input', type: 'password', autocomplete: 'off', spellcheck: 'false', placeholder: current.apiKey ? 'Key is loaded in this tab; edit to replace' : 'Paste an AI provider API key' });
    key.value = current.apiKey || '';
    const model = h('input', { class: 'input', type: 'text', autocomplete: 'off', placeholder: 'openai-fast' });
    model.value = current.model || '';
    const base = h('input', { class: 'input', type: 'url', autocomplete: 'off', placeholder: 'https://api.openai.com/v1' });
    base.value = current.baseUrl || '';
    const providerNote = h('div', { class: 'small muted' });
    function syncProviderNote() {
      if (provider.value === 'keyless') {
        providerNote.textContent = 'Keyless mode tries the real free providers in order (Pollinations Classic, then LLM7.io): no key, Pollinations is limited to one request about every 45 s / 100 a day, and LLM7 may report quota_exceeded. Both are best effort; if both fail the UI shows AI_RATE_LIMITED/AI_UPSTREAM_ERROR. Vehicle evidence is sent only when you press Analyse.';
        key.placeholder = 'No key needed in keyless mode';
        model.placeholder = 'openai-fast';
        base.placeholder = 'Not used in keyless mode';
      } else {
        const providerDef = KEYED_PROVIDER_OPTIONS.find((p) => p.id === provider.value);
        providerNote.textContent = 'The key is required for this provider. You can leave it empty only if ' + ((providerDef && providerDef.keyEnv) || 'AI_API_KEY') + ' is set on the product server. A key entered here overrides it for this tab only; it is never persisted.';
        key.placeholder = 'Paste an AI provider API key';
        model.placeholder = (providerDef && providerDef.defaultModel) || 'gpt-4o-mini';
        base.placeholder = provider.value === 'custom' ? 'https://api.example.com/v1' : 'Provider default base URL';
      }
    }
    provider.addEventListener('change', syncProviderNote);
    syncProviderNote();
    const hostNote = h('div', { class: 'small muted', text: 'Keyed providers: OpenAI, Google Gemini, Anthropic, Groq, OpenRouter and a custom OpenAI-compatible HTTPS host. Provider-specific keys are read from the server environment or the tab key; a custom host needs ALLOW_CUSTOM_AI_BASE=1 on the server.' });
    const server = session.state.server;
    const health = h('div', { class: 'small muted', text: server.status === 'unreachable' ? 'Product server is not reachable from this page. Online AI and retrieval need the Node server (Docker / Run).' : 'Server health: ' + server.status + (server.aiConfiguredOnServer ? ' · AI_API_KEY is set on the server' : ' · no AI_API_KEY on the server (keyless AI still available)') });
    openModal('Online AI settings', [
      h('div', { class: 'alert info' }, 'The key is kept in this tab\'s JavaScript memory only, sent to this app\'s server in a request header, and never written to the saved session or report. The server never echoes it back. In keyless mode no key exists to store.'),
      h('div', { class: 'field' }, h('label', { text: 'Provider' }), provider),
      providerNote,
      h('div', { class: 'field' }, h('label', { text: 'API key' }), key),
      h('div', { class: 'field' }, h('label', { text: 'Model' }), model),
      h('div', { class: 'field' }, h('label', { text: 'Base URL (keyed modes only)' }), base),
      hostNote, health,
    ], [
      h('button', { type: 'button', class: 'btn ghost', onclick: () => { key.value = ''; const saved = updatePreferences({ aiProvider: provider.value, aiModel: model.value.trim(), aiBaseUrl: normalizeAiBaseUrl(base.value.trim()) }); session.setAiToken({ apiKey: '', baseUrl: saved.aiBaseUrl, model: saved.aiModel, provider: saved.aiProvider }); toast('Key cleared from this tab. Provider/model preference was kept; the key was never stored.', 'ok'); closeModal(); } }, 'Clear key'),
      h('button', { type: 'button', class: 'btn', onclick: closeModal }, 'Cancel'),
      h('button', { type: 'button', class: 'btn primary', onclick: () => {
        const providerId = provider.value;
        const saved = updatePreferences({ aiProvider: providerId, aiModel: model.value.trim(), aiBaseUrl: normalizeAiBaseUrl(base.value.trim()) });
        const token = providerId === 'keyless'
          ? { apiKey: '', baseUrl: '', model: saved.aiModel, provider: 'keyless' }
          : { apiKey: key.value.trim(), baseUrl: saved.aiBaseUrl, model: saved.aiModel, provider: providerId };
        session.setAiToken(token);
        toast('Online AI settings saved for this tab: ' + providerId + '. Provider/model persist; the key stays in this tab only.', 'ok');
        closeModal();
        render();
      } }, 'Save settings'),
    ]);
  }

  function openClearModal() {
    if (session.state.status !== 'connected') { toast('Connect an adapter before clearing DTCs.', 'err'); return; }
    const storedCodes = session.state.dtcs && session.state.dtcs.stored ? session.state.dtcs.stored.codes : [];
    const pendingCodes = session.state.dtcs && session.state.dtcs.pending ? session.state.dtcs.pending.codes : [];
    const guard = clearGuard({ connected: true, voltage: session.state.voltage, storedCodes, pendingCodes, confirmed: true });
    const input = h('input', { class: 'input mono', type: 'text', autocomplete: 'off', placeholder: 'Type CLEAR', 'aria-label': 'Type CLEAR to confirm' });
    const reasonBox = h('div', { class: 'alert warn' }, guard.reasons.length ? guard.reasons.join(' ') : 'Ready. Type CLEAR to enable the confirmation button.');
    const confirm = h('button', { type: 'button', class: 'btn danger', disabled: true, onclick: async () => {
      if (ui.busy) return;
      ui.busy = 'Clearing DTCs';
      render();
      try {
        const result = await session.clearDtcs({ confirmed: true, typedText: input.value });
        if (result && result.ok) {
          toast('Mode 04 clear acknowledged. This is not a repair; run a recheck.', 'ok');
          closeModal();
        } else {
          reasonBox.textContent = (result && result.reasons ? result.reasons.join(' ') : (result && result.error ? result.error : 'The clear was not acknowledged by the ECU.'));
          toast('Mode 04 clear was not acknowledged.', 'err');
        }
      } catch (err) { toast(err && err.message ? err.message : String(err), 'err'); }
      finally { ui.busy = null; render(); }
    } }, 'Send Mode 04 clear');
    input.addEventListener('input', () => { confirm.disabled = guard.reasons.length > 0 || input.value.trim().toUpperCase() !== 'CLEAR'; });
    openModal('Clear DTCs with Mode 04', [
      h('div', { class: 'alert warn' }, 'Mode 04 asks the ECU to erase emission-related DTCs and reset readiness monitors. It does not repair a mechanical fault. A permanent code may remain until the ECU verifies the repair.'),
      h('div', { class: 'small' }, 'Codes that will be recorded before the clear: ' + (storedCodes.length || pendingCodes.length ? [...storedCodes, ...pendingCodes].join(', ') : 'none')),
      h('div', { class: 'small muted' }, 'Battery voltage: ' + (session.state.voltage == null ? 'not read' : session.state.voltage.toFixed(2) + ' V') + ' · minimum for clear: 12.0 V'),
      reasonBox,
      h('div', { class: 'field' }, h('label', { text: 'Confirmation phrase' }), input),
      h('div', { class: 'small muted', text: 'The app records the pre-clear code list and reads stored/pending/permanent codes again afterwards. Recheck is on page 9.' }),
    ], [h('button', { type: 'button', class: 'btn ghost', onclick: closeModal }, 'Cancel'), confirm], true);
  }

  function openSavedSessions() {
    const list = session.listSavedSessions();
    const rows = list.length ? list.map((s) => h('div', { class: 'subcard' },
      h('div', { class: 'row spread wrap' },
        h('div', {}, h('strong', { text: s.id || 'saved session' }), h('div', { class: 'small muted', text: 'Saved ' + formatTime(s.savedAt) + (s.auto ? ' on disconnect' : ' manually') })),
        h('div', { class: 'row wrap' },
          h('button', { type: 'button', class: 'btn small', onclick: () => { ui.savedView = s; closeModal(); navigate('report'); } }, 'Open'),
          h('button', { type: 'button', class: 'btn small danger', onclick: () => { session.deleteSavedSession(s.id); openSavedSessions(); render(); } }, 'Delete')
        )
      ),
      h('div', { class: 'small muted mt4', text: 'Transport: ' + (s.report && s.report.adapter ? s.report.adapter.label : 'unknown') + ' · hardware validation: ' + (s.report && s.report.hardwareValidation ? s.report.hardwareValidation.status : 'unknown') })
    )) : [emptyState('No saved sessions', 'Saving happens only with explicit consent and stays on this device.')];
    openModal('Saved sessions on this device', [
      h('div', { class: 'alert info' }, 'Saved reports are stored in this browser only because the save consent was on. They are not sent to the server.'),
      ...rows,
    ], [h('button', { type: 'button', class: 'btn ghost', onclick: closeModal }, 'Close')], true);
  }

  async function ensureModelViewer() {
    if (ui.modelViewerState === 'ready') return true;
    if (customElements.get('model-viewer')) { ui.modelViewerState = 'ready'; return true; }
    if (ui.modelViewerState === 'loading') return false;
    ui.modelViewerState = 'loading';
    try {
      await import('https://unpkg.com/@google/model-viewer@4.1.0/dist/model-viewer.min.js');
      ui.modelViewerState = customElements.get('model-viewer') ? 'ready' : 'failed';
    } catch (err) {
      ui.modelViewerState = 'failed';
    }
    return ui.modelViewerState === 'ready';
  }

  function navigate(screen) {
    if (!SCREENS.some((s) => s.id === screen)) screen = 'dashboard';
    ui.activeScreen = screen;
    ui.drawerOpen = false;
    if (screen !== 'report') ui.savedView = null;
    if (screen === 'visual') {
      ensureModelViewer().then(() => render());
      if (!session.getAssets() && !ui.assetsLoading) {
        ui.assetsLoading = true;
        session.loadAssetData().then(() => { ui.assetsLoading = false; render(); }).catch(() => { ui.assetsLoading = false; render(); });
      } else if (ui.modelViewerState === 'idle') ensureModelViewer().then(() => render());
    }
    try { history.replaceState(null, '', '#/' + screen); } catch (err) { /* ignore */ }
    render();
    const main = document.getElementById('view');
    if (main) main.focus({ preventScroll: true });
    window.scrollTo({ top: 0, behavior: 'auto' });
  }

  function navButton(s) {
    return h('button', { type: 'button', class: 'nav-item', 'aria-current': ui.activeScreen === s.id ? 'page' : null, onclick: () => navigate(s.id) },
      h('span', { class: 'nav-num', text: String(s.num) }),
      h('span', { text: s.nav })
    );
  }

  function connectionPill() {
    const st = session.state.status;
    const tone = toneForStatus(st);
    const label = st === 'idle' ? 'No adapter' : st === 'connecting' ? 'Connecting…' : st === 'connected' ? (session.state.transport && session.state.transport.isSimulator ? 'Simulator connected' : 'Adapter connected') : st === 'error' ? 'Connection error' : st;
    return h('span', { class: 'top-pill' }, h('span', { class: 'dot ' + tone }), label);
  }

  function buildShell() {
    root.replaceChildren();
    const rail = h('aside', { class: 'rail', 'aria-label': 'Product navigation' },
      h('div', { class: 'brand' }, h('div', { class: 'brand-mark', text: 'OBD' }), h('div', { class: 'brand-text' }, h('strong', { text: 'OBD·AI Diagnostics' }), h('span', { text: 'Online vehicle diagnostics' }))),
      h('nav', { class: 'nav-rail', id: 'railNav' }, ...SCREENS.map(navButton)),
      h('div', { class: 'rail-foot' },
        h('button', { type: 'button', class: 'btn small wide', onclick: openSettings }, 'Online AI settings'),
        h('button', { type: 'button', class: 'btn small wide', onclick: openSavedSessions }, 'Saved sessions'),
        h('button', { type: 'button', class: 'btn small wide', onclick: () => navigate('testing') }, 'Testing dashboard'),
        h('div', { class: 'rail-note' }, 'No fixed vehicle database. Vehicle identity comes from the connected ECU. Saved history is local and opt-in only.')
      )
    );
    const topbar = h('header', { class: 'topbar' },
      h('button', { type: 'button', class: 'btn small ghost menu-btn', 'aria-label': 'Open navigation', onclick: () => { ui.drawerOpen = true; render(); } }, 'Menu'),
      h('div', { class: 'topbar-title', id: 'topbarTitle', text: 'Dashboard' }),
      h('span', { id: 'topNetwork' }, networkPill()),
      h('span', { id: 'topConnection' }, connectionPill()),
      h('span', { id: 'topVehicle', class: 'top-pill vehicle-pill' }, session.state.vehicle && session.state.vehicle.vin ? 'VIN ' + maskVin(session.state.vehicle.vin) : (session.state.vehicle ? 'ECU identity read' : 'No vehicle')),
      h('button', { type: 'button', id: 'topTheme', class: 'btn small ghost', 'aria-label': 'Toggle light or dark theme', onclick: () => setTheme(ui.resolvedTheme === 'light' ? 'dark' : 'light') }, ui.resolvedTheme === 'light' ? 'Dark' : 'Light'),
      h('button', { type: 'button', class: 'btn small ghost', onclick: () => navigate('settings'), 'aria-label': 'Open settings' }, 'Settings')
    );
    const main = h('main', { id: 'view', class: 'view', tabindex: '-1' });
    const mainWrap = h('div', { class: 'main-wrap' }, topbar, main);
    const mobile = h('nav', { class: 'mobile-nav', 'aria-label': 'Primary mobile navigation' },
      ...MOBILE_NAV.map((item) => h('button', {
        type: 'button',
        dataset: { screen: item.id },
        'aria-current': ui.activeScreen === item.id ? 'page' : null,
        onclick: () => navigate(item.id),
      }, h('span', { class: 'mobile-nav-label', text: item.label })))
    );
    root.append(rail, mainWrap, mobile);
    if (ui.drawerOpen) {
      const drawer = h('div', { class: 'drawer open', role: 'dialog', 'aria-label': 'All screens' },
        h('div', { class: 'row spread mb12' }, h('strong', { text: 'All screens' }), h('button', { type: 'button', class: 'btn small ghost', onclick: () => { ui.drawerOpen = false; render(); } }, 'Close')),
        h('nav', { class: 'nav-rail' }, ...SCREENS.map(navButton))
      );
      const back = h('div', { class: 'drawer-backdrop open', onclick: () => { ui.drawerOpen = false; render(); } });
      root.append(back, drawer);
    }
  }

  function updateShell() {
    const title = document.getElementById('topbarTitle');
    const s = SCREENS.find((x) => x.id === ui.activeScreen) || SCREENS[0];
    if (title) title.textContent = s.title + (ui.busy ? ' · ' + ui.busy : '');
    const net = document.getElementById('topNetwork');
    if (net) net.replaceChildren(networkPill());
    const themeBtn = document.getElementById('topTheme');
    if (themeBtn) themeBtn.textContent = ui.resolvedTheme === 'light' ? 'Dark' : 'Light';
    const conn = document.getElementById('topConnection');
    if (conn) conn.replaceChildren(connectionPill());
    const veh = document.getElementById('topVehicle');
    if (veh) veh.textContent = session.state.vehicle && session.state.vehicle.vin ? 'VIN ' + maskVin(session.state.vehicle.vin) : (session.state.vehicle ? 'ECU identity read' : 'No vehicle');
    document.querySelectorAll('#railNav .nav-item').forEach((btn, i) => btn.setAttribute('aria-current', SCREENS[i].id === ui.activeScreen ? 'page' : 'false'));
    document.querySelectorAll('.mobile-nav button[data-screen]').forEach((btn) => {
      btn.setAttribute('aria-current', btn.dataset.screen === ui.activeScreen ? 'page' : 'false');
    });
  }

  // --- Home ---------------------------------------------------------------
  function buildTransportCards(connected, transports = discoverTransports()) {
    return transports.map((t) => {
      const supported = t.isSupported;
      const sim = t.simulator;
      let body;
      if (t.id === 'webserial') {
        const baud = h('select', { class: 'input', 'aria-label': 'Serial baud rate' }, ...[38400, 115200, 9600, 57600].map((b) => h('option', { value: String(b), text: String(b) + ' baud' })));
        baud.value = '38400';
        body = [h('div', { class: 'field' }, h('label', { text: 'Baud rate' }), baud), h('button', { type: 'button', class: 'btn primary', disabled: !supported || connected || Boolean(ui.busy), onclick: () => runAction('Connecting serial adapter', () => session.connect({ transportId: 'webserial', options: { baudRate: Number(baud.value) } })) }, 'Choose serial port & connect')];
      } else if (t.id === 'bluetooth') {
        body = [h('button', { type: 'button', class: 'btn primary', disabled: !supported || connected || Boolean(ui.busy), onclick: () => runAction('Connecting Bluetooth adapter', () => session.connect({ transportId: 'bluetooth' })) }, 'Choose Bluetooth adapter & connect')];
      } else if (t.id === 'wsbridge') {
        const url = h('input', { class: 'input', type: 'url', autocomplete: 'off', placeholder: 'wss://bridge.example/obd' });
        body = [h('div', { class: 'field' }, h('label', { text: 'WebSocket bridge URL' }), url), h('button', { type: 'button', class: 'btn primary', disabled: !supported || connected || Boolean(ui.busy), onclick: () => runAction('Connecting WebSocket bridge', () => session.connect({ transportId: 'wsbridge', options: { url: url.value } })) }, 'Connect WebSocket bridge')];
      } else {
        body = [h('button', { type: 'button', class: 'btn', disabled: connected || Boolean(ui.busy), onclick: () => runAction('Starting simulator', () => session.connect({ transportId: 'simulator' })) }, 'Start simulator (not a vehicle)')];
      }
      return h('div', { class: 'transport-card' + (supported ? '' : ' unsupported') },
        h('div', { class: 'row spread start' }, h('h3', { text: t.label }), h('div', { class: 'pill-list' }, badge(sim ? 'Simulator — not a vehicle' : supported ? 'Available' : 'Not supported here', sim ? 'purple' : supported ? 'ok' : 'warn'))),
        h('p', { text: t.note }),
        ...body
      );
    });
  }

  function reconnectNodeFor(st, connected) {
    const auto = st.autoReconnect || {};
    if (connected || !st.lastDisconnect || !st.lastDisconnect.canReconnect) return null;
    const waiting = auto.status === 'waiting';
    const reconnecting = auto.status === 'reconnecting';
    const failed = auto.status === 'failed';
    return h('div', { class: 'alert ' + (failed ? 'warn' : 'info') },
      'The adapter disconnected unexpectedly. ',
      h('button', { type: 'button', class: 'btn small primary', disabled: Boolean(ui.busy) || reconnecting, onclick: () => runAction('Reconnecting adapter', () => session.reconnect()) }, 'Reconnect adapter'),
      ' A fresh ECU read rebuilds the ephemeral session; it is not restored from a stored vehicle profile. ',
      auto.enabled
        ? (waiting ? 'Automatic reconnect is waiting' + (auto.nextAttemptAt ? ' until ' + formatTime(auto.nextAttemptAt) : '') + ' (' + (auto.attempts || 2) + ' attempt(s)).' : reconnecting ? 'Automatic reconnect is running…' : failed ? 'Automatic reconnect failed' + (auto.error && auto.error.code ? ' (' + auto.error.code + ')' : '') + '; use the Reconnect button.' : 'Automatic reconnect is ready in Settings.')
        : 'Automatic reconnect is off in Settings.'
    );
  }

  function renderHome() {
    const st = session.state;
    const connected = st.status === 'connected';
    const transports = discoverTransports();
    const knowledge = session.getKnowledge ? session.getKnowledge() : null;
    const browserNote = transports.filter((t) => !t.isSupported).map((t) => t.label + ' is not available in this browser').join(' · ');
    const errorAlert = st.lastError ? h('div', { class: 'alert err' }, h('strong', { text: st.lastError.code + ': ' }), st.lastError.message) : null;
    const disconnectAlert = st.lastDisconnect ? h('div', { class: 'alert ' + (st.lastDisconnect.savedWithConsent ? 'ok' : 'info') }, (st.lastDisconnect.reason || 'Disconnected') + '. ' + (st.lastDisconnect.ephemeralCleared ? 'Ephemeral vehicle and live data were cleared.' : '') + (st.lastDisconnect.savedWithConsent ? ' A snapshot was saved locally because save consent was on.' : ' Nothing was saved.')) : null;
    const reconnectNode = reconnectNodeFor(st, connected);

    const hero = h('section', { class: 'card hero' },
      h('div', { class: 'eyebrow' }, h('span', { class: 'dot info' }), 'OBD-II · real ECU data · online AI'),
      h('h2', { text: connected ? 'Live ECU session is active' : 'Connect to the vehicle. Diagnose with evidence.' }),
      h('p', { text: 'Vehicle identity is read from the ECU when you connect. There is no preloaded vehicle profile and no fixed car database. Live samples, DTCs and identity stay in memory for this session unless you explicitly consent to a local save.' }),
      h('div', { class: 'row wrap mt12' },
        connected ? h('button', { type: 'button', class: 'btn primary', onclick: () => navigate('live') }, 'Open live dashboard') : null,
        connected ? h('button', { type: 'button', class: 'btn', onclick: () => navigate('ai') }, 'Open AI analysis') : null,
        connected ? h('button', { type: 'button', class: 'btn', onclick: () => navigate('report') }, 'Open report') : null,
        connected ? h('button', { type: 'button', class: 'btn danger', disabled: Boolean(ui.busy), onclick: () => runAction('Disconnecting', () => session.disconnect()) }, 'Disconnect') : null,
        h('button', { type: 'button', class: 'btn ghost', onclick: openSettings }, 'Online AI settings')
      ),
      errorAlert, disconnectAlert, reconnectNode,
      st.lastError ? h('div', { class: 'mt8 small muted', text: 'Fix the connection issue above, then try again. No reading is shown while the connection is in error.' }) : null
    );

    const transportCards = buildTransportCards(connected, transports);

    const statusCard = card('Session status',
      kv([
        ['Status', badge(st.status, toneForStatus(st.status))],
        ['Transport', st.transport ? st.transport.label + (st.transport.isSimulator ? ' — SIMULATOR, NOT A VEHICLE' : '') : 'not connected'],
        ['Adapter identity', st.transport && st.transport.adapterIdentity ? st.transport.adapterIdentity : '—'],
        ['Protocol', st.protocol ? st.protocol.name + ' (raw ' + (st.protocolRaw || '—') + ')' : 'not detected'],
        ['Battery voltage', st.voltage == null ? 'not read' : st.voltage.toFixed(2) + ' V'],
        ['Vehicle identity', st.vehicle ? (st.vehicle.vin ? 'VIN ' + maskVin(st.vehicle.vin) + ' from ECU' : 'ECU read; VIN not returned') : 'none — connect and read ECU'],
        ['Live polling', st.status === 'connected' ? (st.liveMeta.polling ? 'running every ' + st.liveMeta.intervalMs + ' ms' : 'stopped') : 'not connected'],
        ['Save consent', st.consent.persist ? 'on — save snapshot on disconnect' : 'off — ephemeral data clears on disconnect'],
      ]),
      h('div', { class: 'check mt12' }, h('input', { type: 'checkbox', id: 'consentHome', checked: st.consent.persist, onchange: (ev) => session.setConsent(ev.target.checked) }), h('label', { for: 'consentHome', text: 'Allow this browser to save this session\'s vehicle identity and diagnostic history locally when I disconnect (explicit consent).' })),
      h('div', { class: 'small muted mt8', text: 'Saved history is on this device only (browser localStorage), never sent to the server. Turn consent off and data is cleared on disconnect with no save.' })
    );

    const refCard = card('Reference data & server',
      kv([
        ['Generic DTC KB', knowledge ? badge('loaded · ' + knowledge.byCode.size + ' generic codes', 'ok') : (st.referenceError ? badge('error', 'err') : badge('not loaded yet', 'info'))],
        ['Reference error', st.referenceError ? st.referenceError.message : '—'],
        ['Product server', badge(st.server.status, st.server.status === 'ok' ? 'ok' : st.server.status === 'unreachable' ? 'err' : '')],
        ['Online AI on server', st.server.status === 'ok' ? (st.server.aiConfiguredOnServer ? 'AI key configured on server' : 'no server AI key — enter one in Settings or set AI_API_KEY') : 'open via the product server (Docker / Run)'],
        ['Knowledge retrieval', st.server.status === 'ok' ? 'NHTSA vPIC, NHTSA recalls, Wikipedia, DuckDuckGo + optional Tavily/Brave' : 'needs the product server'],
      ]),
      h('div', { class: 'row wrap mt12' },
        h('button', { type: 'button', class: 'btn small', onclick: () => runAction('Refreshing server health', () => session.refreshServerHealth(), { quiet: true }) }, 'Refresh server health'),
        h('button', { type: 'button', class: 'btn small', onclick: () => runAction('Loading generic references', () => session.loadReferenceData({ force: true })) }, 'Reload generic DTC references'),
        h('button', { type: 'button', class: 'btn small', onclick: openSettings }, 'Online AI settings')
      )
    );

    return [
      hero,
      st.status === 'connecting' || st.initSteps.length ? card('Adapter initialisation', h('div', { class: 'steps' }, ...st.initSteps.map((s) => h('div', { class: 'step-row ' + (s.state === 'done' ? 'done' : s.state === 'error' ? 'error' : 'running') }, h('span', { class: 'step-dot', text: s.state === 'done' ? '✓' : s.state === 'error' ? '!' : '…' }), h('span', { text: s.label + (s.detail ? ' — ' + s.detail : '') }))))) : null,
      h('div', { class: 'grid two' }, statusCard, refCard),
      card('Connect an OBD-II adapter', h('p', { class: 'small muted mb8', text: 'Every transport uses the same ELM327 command layer. A real connection requires a browser with the transport API and your user gesture. The simulator is clearly labelled and is never counted as hardware validation.' }), h('div', { class: 'grid two' }, ...transportCards)),
      browserNote ? h('div', { class: 'alert warn' }, 'Browser support: ' + browserNote + '. Web Serial is available in Chrome, Edge and Android Chrome; iOS Safari needs a WebSocket bridge or Bluefy for Web Bluetooth.') : null,
      card('What this product does not do',
        h('ul', { class: 'small soft' },
          h('li', { text: 'It does not load a fixed vehicle database. Vehicle identity is only what the ECU returns (plus a requested online VIN decode).' }),
          h('li', { text: 'It does not show a value of 0 for an unsupported PID or a missing answer; it says NO DATA / Not supported by this ECU.' }),
          h('li', { text: 'It never marks a cause confirmed without a user-recorded measured test and a service limit.' }),
          h('li', { text: 'Clearing a DTC is not a repair. Permanent codes can remain until the ECU confirms the repair.' }),
          h('li', { text: 'A simulator run is labelled a simulator everywhere. Real hardware validation needs a real adapter session.' })
        )
      ),
    ];
  }

  // --- Dashboard / Connect / Settings / Testing -------------------------------
  function lastEcuCommunication(st) {
    const values = [st.connectedAt, st.liveMeta && st.liveMeta.lastPollAt, st.dtcs && st.dtcs.readAt];
    for (const a of st.actions || []) values.push(a.at);
    for (const r of st.rechecks || []) values.push(r.at);
    const dates = values.filter(Boolean).map((v) => new Date(v)).filter((d) => !Number.isNaN(d.getTime())).sort((a, b) => b - a);
    return dates.length ? dates[0].toISOString() : null;
  }

  function installCard({ withDismiss = false } = {}) {
    const platform = detectPlatform();
    const installed = Boolean(platform.standalone || (ui.installPrompt && ui.installPrompt.installed));
    const promptReady = Boolean(ui.installPrompt && ui.installPrompt.available && !installed);
    const pwaStatus = ui.pwa && ui.pwa.status ? ui.pwa.status : 'not_started';
    const actions = [];
    if (!installed) actions.push(h('button', { type: 'button', class: 'btn primary', onclick: installApp }, promptReady ? 'Install app' : 'How to install'));
    if (withDismiss && !ui.preferences.installHintDismissed && !installed) {
      actions.push(h('button', { type: 'button', class: 'btn ghost', onclick: () => { updatePreferences({ installHintDismissed: true }); toast('Install hint hidden. You can still install from Settings.', 'ok'); render(); } }, 'Hide on Dashboard'));
    }
    return card('Install on the home screen',
      h('div', { class: 'pill-list' },
        badge(installed ? 'Installed / standalone' : promptReady ? 'Install prompt ready' : platform.isIOS ? 'iPhone: Share → Add to Home Screen' : 'Use browser menu → Install app', installed || promptReady ? 'ok' : 'info'),
        badge('Service worker: ' + pwaStatus, pwaStatus === 'registered' ? 'ok' : pwaStatus === 'failed' ? 'err' : 'info')
      ),
      h('div', { class: 'small soft mt8', text: installed ? 'This window is running as the installed app. The cached app shell works offline; live ECU data and online AI still need the adapter and network.' : 'Install needs this page over HTTPS with the manifest and service worker reachable. On iPhone Safari tap Share → Add to Home Screen; on Android Chrome use the menu or the Install app button when the browser offers it.' }),
      actions.length ? h('div', { class: 'row wrap mt12' }, ...actions) : null
    );
  }

  function drawQr(holder, text) {
    if (!holder) return;
    holder.replaceChildren();
    if (!text) { holder.append(h('div', { class: 'small muted', text: 'No page URL is available.' })); return; }
    if (typeof window === 'undefined' || typeof window.qrcode !== 'function') {
      holder.append(h('div', { class: 'small muted', text: 'QR code unavailable: vendor/qrcode.js did not load. The app URL is shown above.' }));
      return;
    }
    try {
      const qr = window.qrcode(0, 'M');
      qr.addData(text);
      qr.make();
      const count = qr.getModuleCount();
      const quiet = 4;
      const total = count + quiet * 2;
      const cell = Math.max(2, Math.floor(260 / total));
      const box = total * cell;
      const ns = 'http://www.w3.org/2000/svg';
      const svg = document.createElementNS(ns, 'svg');
      svg.setAttribute('viewBox', '0 0 ' + box + ' ' + box);
      svg.setAttribute('width', String(box));
      svg.setAttribute('height', String(box));
      svg.setAttribute('role', 'img');
      svg.setAttribute('aria-label', 'QR code for ' + text);
      const bg = document.createElementNS(ns, 'rect');
      bg.setAttribute('width', String(box));
      bg.setAttribute('height', String(box));
      bg.setAttribute('fill', '#ffffff');
      svg.append(bg);
      let d = '';
      for (let row = 0; row < count; row += 1) {
        for (let col = 0; col < count; col += 1) {
          if (!qr.isDark(row, col)) continue;
          const x = (col + quiet) * cell;
          const y = (row + quiet) * cell;
          d += 'M' + x + ' ' + y + 'h' + cell + 'v' + cell + 'h-' + cell + 'z';
        }
      }
      const path = document.createElementNS(ns, 'path');
      path.setAttribute('d', d);
      path.setAttribute('fill', '#000000');
      svg.append(path);
      holder.append(svg);
    } catch (err) {
      holder.append(h('div', { class: 'small muted', text: 'QR code could not be drawn: ' + (err && err.message ? err.message : String(err)) }));
    }
  }

  function statusCounts(st) {
    const activeCodes = [];
    for (const [mode, label] of [['stored', 'stored'], ['pending', 'pending'], ['permanent', 'permanent']]) {
      const m = st.dtcs && st.dtcs[mode];
      if (m && Array.isArray(m.codes)) for (const code of m.codes) activeCodes.push(code + ' (' + label + ')');
    }
    return activeCodes;
  }

  function renderDashboard() {
    const st = session.state;
    const connected = st.status === 'connected';
    const online = typeof navigator === 'undefined' ? ui.networkOnline : navigator.onLine !== false;
    const caps = detectCapabilities();
    const platform = caps.platform;
    const liveRows = Object.values(st.live || {});
    const sampleCount = liveRows.reduce((n, rec) => n + (rec && Array.isArray(rec.samples) ? rec.samples.length : 0), 0);
    const codes = statusCounts(st);
    const lastComm = lastEcuCommunication(st);
    const local = st.localAnalysis;
    const ai = st.ai || {};
    const knowledge = st.knowledge || {};
    const hardware = st.transport && st.transport.isSimulator
      ? badge('Simulator — not hardware validation', 'purple')
      : st.status === 'connected' ? badge('Real adapter session; validation recorded only from this evidence', 'info') : badge('Not performed — no real adapter session', 'warn');

    const hero = h('section', { class: 'card hero mobile-hero' },
      h('div', { class: 'eyebrow' }, h('span', { class: 'dot ' + (connected ? 'ok' : 'info') }), 'OBD-II · mobile diagnostics'),
      h('h2', { text: connected ? 'Vehicle session ready' : 'Connect, read, then diagnose with evidence.' }),
      h('p', { text: 'Dashboard for adapter, ECU, live data, fault codes, AI and reports. No fixed vehicle database; vehicle identity is only what the connected ECU returns (or a requested online VIN decode).' }),
      h('div', { class: 'row wrap mt12' },
        !connected ? h('button', { type: 'button', class: 'btn primary', onclick: () => navigate('connect') }, 'Connect Vehicle') : h('button', { type: 'button', class: 'btn primary', onclick: () => navigate('live') }, 'Open Live Diagnostics'),
        connected ? h('button', { type: 'button', class: 'btn danger', disabled: Boolean(ui.busy), onclick: () => runAction('Disconnecting', () => session.disconnect()) }, 'Disconnect') : null,
        h('button', { type: 'button', class: 'btn', onclick: () => navigate('testing') }, 'Testing dashboard')
      )
    );

    const offlineAlert = !online ? h('div', { class: 'alert warn' }, h('strong', { text: 'Offline. ' }), 'The cached app shell and cached generic reference data are available. Live ECU data, online AI and online retrieval are not available offline; nothing is shown as a live reading while offline.') : null;

    const sessionCard = card('Session at a glance',
      kv([
        ['Connection', badge(st.status, toneForStatus(st.status))],
        ['Transport', st.transport ? st.transport.label + (st.transport.isSimulator ? ' — SIMULATOR, NOT A VEHICLE' : '') : 'not connected'],
        ['Vehicle', st.vehicle ? (st.vehicle.vin ? 'VIN ' + maskVin(st.vehicle.vin) + ' from ECU' : 'ECU identity read; VIN not returned') : 'none — connect and read the ECU'],
        ['Fault codes', codes.length ? badge(codes.join(', '), 'warn') : (st.dtcs ? 'none in answered modes' : 'not read')],
        ['Live samples', String(sampleCount)],
        ['Online AI', badge(ai.status || 'not_run', ai.status === 'ok' ? 'ok' : ['error', 'invalid_response', 'key_missing'].includes(ai.status) ? 'err' : 'info')],
        ['Online sources', String(Array.isArray(knowledge.sources) ? knowledge.sources.length : 0) + (knowledge.status ? ' · ' + knowledge.status : '')],
        ['Last ECU communication', lastComm ? formatTime(lastComm) : 'none yet'],
        ['Hardware validation', hardware],
        ['Automatic reconnect', (st.autoReconnect && st.autoReconnect.enabled) ? (st.autoReconnect.status || 'idle') : 'off'],
      ]),
      local ? h('div', { class: 'small muted mt8', text: 'Local triage: ' + local.rootCause.status + ' — ' + (local.summary && local.summary.hypotheses != null ? local.summary.hypotheses + ' possible hypothesis(es)' : 'no confirmed root cause.') }) : null,
      connected ? h('div', { class: 'row wrap mt12' }, h('button', { type: 'button', class: 'btn small', onclick: () => navigate('ai') }, 'AI Diagnosis'), h('button', { type: 'button', class: 'btn small', onclick: () => navigate('commands') }, 'Fault Codes'), h('button', { type: 'button', class: 'btn small', onclick: () => navigate('report') }, 'Reports')) : null
    );

    const quickCard = card('Connection compatibility on this device',
      h('div', { class: 'pill-list mb8' },
        badge(platform.os, 'info'), badge(platform.browser.label, 'info'), badge(platform.https ? 'HTTPS' : platform.localHost ? 'Localhost HTTP test' : 'Not HTTPS', platform.https ? 'ok' : 'warn'),
        badge(caps.webSerial.supported ? 'Web Serial available' : 'Web Serial unsupported', caps.webSerial.supported ? 'ok' : 'warn'),
        badge(caps.webBluetooth.supported ? 'Web Bluetooth available' : 'Web Bluetooth unsupported', caps.webBluetooth.supported ? 'ok' : 'warn'),
        badge(caps.webSocket.supported ? 'WebSocket available' : 'WebSocket unsupported', caps.webSocket.supported ? 'ok' : 'warn')
      ),
      h('div', { class: 'small soft', text: platform.isIOS && !caps.webSerial.supported && !caps.webBluetooth.supported ? 'iPhone Safari has no Web Serial or Web Bluetooth API. Use a Wi-Fi ELM327 adapter through a wss:// bridge; direct BLE is not claimed. See Connect Vehicle for the full compatibility screen.' : 'Unsupported APIs are shown as unsupported here and are never counted as PASS. See Connect Vehicle for the full compatibility screen.' }),
      h('div', { class: 'row wrap mt12' }, h('button', { type: 'button', class: 'btn small', onclick: () => navigate('connect') }, 'Open Connect Vehicle'), h('button', { type: 'button', class: 'btn small', onclick: () => navigate('testing') }, 'Open Testing Dashboard'))
    );

    return [hero, offlineAlert, sessionCard, quickCard, installCard({ withDismiss: true })];
  }

  function renderConnect() {
    const st = session.state;
    const connected = st.status === 'connected';
    const platform = detectPlatform();
    const rows = compatibilityRows();
    const compatCards = rows.map((r) => h('div', { class: 'subcard compatibility-row' },
      h('div', { class: 'row spread start wrap' }, h('strong', { class: 'small', text: r.method }), badge(r.status, r.tone)),
      h('div', { class: 'small soft mt4', text: r.detail })
    ));
    const device = describeDevice();
    const auto = st.autoReconnect || {};
    return [
      h('section', { class: 'card hero mobile-hero' },
        h('div', { class: 'eyebrow' }, h('span', { class: 'dot info' }), 'Connect Vehicle'),
        h('h2', { text: connected ? 'Adapter connected' : 'Choose a connection method this browser supports' }),
        h('p', { text: 'The app feature-detects the browser APIs instead of assuming a transport. Web Serial/BLE are only shown as available when this browser exposes them; a Wi-Fi ELM327 adapter needs a wss:// bridge on an HTTPS page.' })
      ),
      reconnectNodeFor(st, connected),
      card('This device & browser', kv([
        ['Device / OS', device.os],
        ['Browser', device.browser + ' (' + device.browserEngine + ')'],
        ['HTTPS / secure context', device.https ? 'HTTPS' : platform.localHost ? 'Localhost HTTP (test only)' : 'Not HTTPS'],
        ['Standalone / installed', device.standalone ? 'yes (' + device.displayMode + ')' : 'no (' + device.displayMode + ')'],
        ['Network', device.online ? 'online' : 'offline'],
        ['Screen', device.screen],
      ]), h('div', { class: 'small muted mt8', text: device.browserNote })),
      card('Connection compatibility for this browser', h('div', { class: 'grid' }, ...compatCards),
        h('div', { class: 'alert info mt12' }, platform.isIOS ? 'iPhone compatibility: Safari does not expose Web Serial or Web Bluetooth. A Wi-Fi ELM327 adapter behind a wss:// bridge works without either browser API. BLE adapters need a browser/bridge that exposes Web Bluetooth (for example Bluefy, when its API is present) or a BLE-to-wss:// bridge; the app never claims direct BLE support in Safari.' : 'The capability rows above come from this browser\'s real API detection. Unsupported is not an error; use another method or a supported browser.')),
      card('Automatic reconnect', kv([
        ['Enabled', auto.enabled ? 'on' : 'off'],
        ['Status', auto.status || 'idle'],
        ['Attempts', String(auto.attempts || 2)],
        ['Delay', String(auto.delayMs == null ? 350 : auto.delayMs) + ' ms'],
        ['Next attempt', auto.nextAttemptAt ? formatTime(auto.nextAttemptAt) : '—'],
        ['Last reconnect', st.lastReconnect ? st.lastReconnect.status + (st.lastReconnect.attempt ? ' (attempt ' + st.lastReconnect.attempt + '/' + st.lastReconnect.attempts + ')' : '') : '—'],
      ]), h('div', { class: 'small muted mt8', text: 'After an unexpected adapter loss the app waits briefly, reconnects the previous transport and rebuilds the ephemeral session from a fresh ECU read. It never restores a stored vehicle profile. An explicit user disconnect clears the reconnect target.' }),
        h('div', { class: 'row wrap mt12' },
          h('button', { type: 'button', class: 'btn small', onclick: () => navigate('settings') }, 'Reconnect settings'),
          !connected && st.lastDisconnect && st.lastDisconnect.canReconnect ? h('button', { type: 'button', class: 'btn small primary', disabled: Boolean(ui.busy), onclick: () => runAction('Reconnecting adapter', () => session.reconnect()) }, 'Reconnect now') : null
        )),
      card('Connect an OBD-II adapter', h('p', { class: 'small muted mb8', text: 'Every transport uses the same ELM327 command layer. The simulator is clearly labelled and is never counted as hardware validation.' }), h('div', { class: 'grid two' }, ...buildTransportCards(connected))),
    ];
  }

  function providerTone(status) {
    if (['ok', 'AI_PROVIDER_OK', 'KNOWLEDGE_PROVIDER_OK'].includes(status)) return 'ok';
    if (['rate_limited', 'blocked', 'degraded', 'configured_not_probed'].includes(status)) return 'warn';
    if (['error', 'timeout', 'auth_error', 'AI_INVALID_RESPONSE', 'AI_TURNSTILE_REQUIRED', 'KNOWLEDGE_PROVIDER_ERROR', 'KNOWLEDGE_INVALID_RESPONSE', 'KNOWLEDGE_TIMEOUT'].includes(status)) return 'err';
    return 'info';
  }

  function providerHealthNodes(kind) {
    const ph = ui.providerHealth || session.state.providerHealth || { status: 'not_run' };
    if (!ph || ph.status === 'not_run') {
      return [h('div', { class: 'small muted', text: 'Not checked in this browser session. Press Check provider health: the product server makes real tiny requests and reports the actual response. No result is invented.' })];
    }
    if (ph.status === 'error') {
      return [h('div', { class: 'alert err' }, 'Provider health check failed: ' + ((ph.error && ph.error.code) || 'PROVIDER_HEALTH_FAILED') + ' — ' + ((ph.error && ph.error.message) || 'the product server could not be reached or did not answer.'))];
    }
    const list = kind === 'ai'
      ? [...(Array.isArray(ph.ai) ? ph.ai : []), ...(Array.isArray(ph.keyed) ? ph.keyed : [])]
      : (Array.isArray(ph.knowledge) ? ph.knowledge : []);
    if (!list.length) return [h('div', { class: 'small muted', text: 'No ' + kind + ' provider entries were returned.' })];
    return [
      h('div', { class: 'small muted mb8', text: 'Checked ' + formatTime(ph.checkedAt) + ' by the product server. These are real provider responses; no AI diagnosis or source content is invented.' }),
      ...list.map((p) => h('div', { class: 'subcard provider-row' },
        h('div', { class: 'row spread start wrap' },
          h('strong', { class: 'small', text: p.name || p.id || 'Provider' }),
          badge(p.status || 'unknown', providerTone(p.status))
        ),
        h('div', { class: 'small muted mt4', text: [p.model, p.host, p.httpStatus ? 'HTTP ' + p.httpStatus : null, p.retryAfterSeconds ? 'retry ' + p.retryAfterSeconds + ' s' : null].filter(Boolean).join(' · ') }),
        h('div', { class: 'small soft mt4', text: p.message || p.note || '' })
      ))
    ];
  }

  function queryCacheStatus() {
    const sw = typeof navigator !== 'undefined' ? navigator.serviceWorker : null;
    if (!sw || !sw.controller || typeof MessageChannel === 'undefined') {
      ui.cacheStatus = { status: 'unavailable', note: sw && sw.controller ? 'MessageChannel is unavailable in this browser.' : 'No active service worker controls this page yet. Reload over HTTPS after the worker is registered; the cached shell is not claimed until it responds.' };
      render();
      return;
    }
    const channel = new MessageChannel();
    const timer = setTimeout(() => { ui.cacheStatus = { status: 'timeout', note: 'No cache-status reply arrived from the service worker.' }; render(); }, 5000);
    channel.port1.onmessage = (event) => {
      clearTimeout(timer);
      ui.cacheStatus = { status: 'ok', ...(event.data || {}) };
      render();
    };
    try { sw.controller.postMessage({ type: 'CACHE_STATUS' }, [channel.port2]); }
    catch (err) { clearTimeout(timer); ui.cacheStatus = { status: 'failed', note: err && err.message ? err.message : String(err) }; render(); }
  }

  function renderSettings() {
    const prefs = ui.preferences;
    const st = session.state;
    const platform = detectPlatform();
    const aiSettings = session.getAiSettings ? session.getAiSettings() : { apiKey: '', baseUrl: '', model: '', provider: prefs.aiProvider };
    const themeSel = h('select', { class: 'input', id: 'prefTheme', 'aria-label': 'Theme' },
      ...THEME_VALUES.map((v) => h('option', { value: v, text: v === 'dark' ? 'Dark' : v === 'light' ? 'Light' : 'System (follow this device)' }))
    );
    themeSel.value = prefs.theme;
    themeSel.addEventListener('change', () => setTheme(themeSel.value));

    const autoCheck = h('input', { type: 'checkbox', id: 'prefAutoReconnect', checked: prefs.autoReconnect });
    const attemptsInput = h('input', { class: 'input', type: 'number', inputmode: 'numeric', min: '1', max: '5', value: String(prefs.reconnectAttempts), 'aria-label': 'Reconnect attempts' });
    const delayInput = h('input', { class: 'input', type: 'number', inputmode: 'numeric', min: '0', max: '5000', value: String(prefs.reconnectDelayMs), 'aria-label': 'Reconnect delay in milliseconds' });
    const apiBaseInput = h('input', { class: 'input', type: 'url', autocomplete: 'off', placeholder: 'https://api.example.com', value: prefs.apiBase, 'aria-label': 'Product server HTTPS base URL' });
    const apiTokenInput = h('input', { class: 'input', type: 'password', autocomplete: 'off', spellcheck: 'false', placeholder: session.hasApiToken && session.hasApiToken() ? 'Access token loaded in this tab; edit to replace' : 'Optional server API access token (tab memory only)', 'aria-label': 'Product server API access token' });

    const aiProvider = h('select', { class: 'input', id: 'prefAiProvider', 'aria-label': 'AI provider' },
      ...AI_PROVIDER_CHOICES.map(([v, t]) => h('option', { value: v, text: t }))
    );
    aiProvider.value = AI_PROVIDER_CHOICES.some(([v]) => v === prefs.aiProvider) ? prefs.aiProvider : 'keyless';
    const aiModel = h('input', { class: 'input', type: 'text', autocomplete: 'off', placeholder: 'openai-fast', value: prefs.aiModel, 'aria-label': 'AI model' });
    const aiBase = h('input', { class: 'input', type: 'url', autocomplete: 'off', placeholder: 'https://api.openai.com/v1', value: prefs.aiBaseUrl, 'aria-label': 'AI base URL' });
    const aiKey = h('input', { class: 'input', type: 'password', autocomplete: 'off', spellcheck: 'false', placeholder: aiSettings.apiKey ? 'Key loaded in this tab; edit to replace' : 'Paste an AI provider API key (kept in this tab only)', 'aria-label': 'AI provider API key' });

    const saveConnection = () => {
      const rawApi = apiBaseInput.value.trim();
      const normalized = normalizeApiBase(rawApi);
      updatePreferences({
        autoReconnect: autoCheck.checked,
        reconnectAttempts: Number(attemptsInput.value),
        reconnectDelayMs: Number(delayInput.value),
        apiBase: normalized,
      });
      session.setAutoReconnect({ enabled: ui.preferences.autoReconnect, attempts: ui.preferences.reconnectAttempts, delayMs: ui.preferences.reconnectDelayMs });
      const applied = session.setApiBase(ui.preferences.apiBase);
      session.setApiToken(apiTokenInput.value.trim());
      apiTokenInput.value = '';
      const invalidApi = Boolean(rawApi && !normalized);
      toast('Connection preferences saved on this device. Product server API base: ' + (applied || 'same-origin') + '. API access token: ' + (session.hasApiToken && session.hasApiToken() ? 'loaded in this tab only' : 'not set') + '.' + (invalidApi ? ' The API base must be HTTPS without credentials/search/hash; same-origin was kept instead.' : ''), invalidApi ? 'warn' : 'ok');
      render();
    };

    const saveAi = (clearKey = false) => {
      const saved = updatePreferences({
        aiProvider: aiProvider.value,
        aiModel: aiModel.value.trim(),
        aiBaseUrl: normalizeAiBaseUrl(aiBase.value.trim()),
      });
      session.setAiToken({ apiKey: clearKey ? '' : aiKey.value.trim(), baseUrl: saved.aiBaseUrl, model: saved.aiModel, provider: saved.aiProvider });
      aiKey.value = '';
      toast(clearKey ? 'AI key cleared from this tab. Provider/model preference was kept.' : 'AI preferences saved on this device; the key stays in this tab only and is never persisted.', 'ok');
      render();
    };

    const cacheNode = ui.cacheStatus ? h('div', { class: 'alert ' + (ui.cacheStatus.status === 'ok' ? 'ok' : ui.cacheStatus.status === 'unavailable' || ui.cacheStatus.status === 'timeout' ? 'warn' : 'err') },
      ui.cacheStatus.status === 'ok' ? 'Cached app shell: ' + (ui.cacheStatus.shellEntries || 0) + ' entries · version ' + (ui.cacheStatus.version || 'unknown') + '. Cached interface only — not live vehicle data.' : (ui.cacheStatus.note || 'Cache status is not available.')
    ) : null;

    return [
      card('Appearance',
        h('div', { class: 'field' }, h('label', { for: 'prefTheme', text: 'Theme' }), themeSel),
        h('div', { class: 'small muted mt8', text: 'The theme applies immediately and is saved on this device. System follows the device light/dark preference. Dark and light themes are both supported.' })
      ),
      card('Connection & automatic reconnect',
        h('div', { class: 'check' }, autoCheck, h('label', { for: 'prefAutoReconnect', text: 'Automatically reconnect after an unexpected adapter loss (a fresh ECU read; not a stored vehicle profile).' })),
        h('div', { class: 'grid two mt12' },
          h('div', { class: 'field' }, h('label', { text: 'Attempts (1–5)' }), attemptsInput),
          h('div', { class: 'field' }, h('label', { text: 'Delay in ms (0–5000)' }), delayInput)
        ),
        h('div', { class: 'field mt12' }, h('label', { text: 'Product server API base (HTTPS)' }), apiBaseInput),
        h('div', { class: 'field' }, h('label', { text: 'Product server API access token (memory only)' }), apiTokenInput),
        h('div', { class: 'small muted mt4', text: 'Leave the base empty to use the same origin as this page. For a static preview with a separately deployed backend, enter its HTTPS base URL; the backend must allow this page origin in CORS_ORIGINS. The access token is required only when API_ACCESS_TOKEN is set on the server; it stays in this tab memory, is sent in x-obd-token and is never persisted. An explicit user disconnect clears the reconnect target.' }),
        h('div', { class: 'row wrap mt12' }, h('button', { type: 'button', class: 'btn primary', onclick: saveConnection }, 'Save connection preferences'))
      ),
      card('Online AI',
        h('div', { class: 'field' }, h('label', { for: 'prefAiProvider', text: 'Provider' }), aiProvider),
        h('div', { class: 'field' }, h('label', { text: 'Model' }), aiModel),
        h('div', { class: 'field' }, h('label', { text: 'Base URL (keyed modes only)' }), aiBase),
        h('div', { class: 'field' }, h('label', { text: 'API key (memory only)' }), aiKey),
        h('div', { class: 'small muted', text: aiSettings.apiKey ? 'A key is loaded in this tab\'s JavaScript memory. It is sent only to this product server in a request header, never echoed and never saved in preferences or reports.' : 'No key is loaded in this tab. Keyless mode needs no key; a keyed provider needs a key here or AI_API_KEY on the server. Provider/model/base persist on this device; the key never does.' }),
        h('div', { class: 'alert info mt8' }, 'Free keyless providers are tried in order: Pollinations Classic (current catalog model openai-fast) then LLM7.io (gpt-3.5 is not assumed; model gpt-oss:20b). Keyed providers (OpenAI, Gemini, Anthropic, Groq, OpenRouter or a custom HTTPS host) use the provider-specific server key or the tab key and fail over only when the server is configured with AI_PROVIDER_PRIORITY. A provider failure is reported; no diagnosis is invented. The tab can spend the quota of a key pasted here or the server provider key.'),
        h('div', { class: 'row wrap mt12' },
          h('button', { type: 'button', class: 'btn primary', onclick: () => saveAi(false) }, 'Save AI preferences'),
          h('button', { type: 'button', class: 'btn ghost', onclick: () => saveAi(true) }, 'Clear key'),
          h('button', { type: 'button', class: 'btn', onclick: () => runAction('Refreshing server health', () => session.refreshServerHealth(), { quiet: true }) }, 'Refresh server health')
        )
      ),
      card('PWA install, updates & offline shell',
        installCard(),
        h('div', { class: 'row wrap mt12' },
          h('button', { type: 'button', class: 'btn small', onclick: checkShellUpdate }, 'Check for app-shell update'),
          ui.pwa && ui.pwa.updateAvailable ? h('button', { type: 'button', class: 'btn small primary', onclick: applyShellUpdate }, 'Reload to use the update') : null,
          h('button', { type: 'button', class: 'btn small', onclick: queryCacheStatus }, 'Read cache status')
        ),
        cacheNode,
        h('div', { class: 'small muted mt8', text: 'The service worker caches the app shell and generic reference JSON. Cached interface is not live vehicle diagnostics; live ECU data, online AI and online retrieval need the adapter/network. Updates are detected and announced; they are applied only when you choose to reload. The current in-memory session ends on reload.' })
      ),
      card('Testing & diagnostics',
        h('div', { class: 'row wrap' },
          h('button', { type: 'button', class: 'btn', onclick: () => navigate('testing') }, 'Open Diagnostic Testing Dashboard'),
          h('button', { type: 'button', class: 'btn', onclick: openSavedSessions }, 'Saved sessions on this device')
        ),
        h('div', { class: 'small muted mt8', text: 'The testing dashboard shows device/browser info, PWA install state, HTTPS, Web Serial/Bluetooth availability, WebSocket connectivity, backend and provider health, adapter state and honest test results.' })
      ),
      card('Persistent preferences & data',
        kv([
          ['Saved on this device', 'Theme, connection, AI provider/model/base and install hint'],
          ['Not saved', 'AI key (tab memory only), live ECU samples, vehicle identity unless save consent is on'],
          ['Consent', st.consent && st.consent.persist ? 'on — save a snapshot when you disconnect' : 'off — ephemeral data clears on disconnect'],
          ['Saved sessions', String(session.listSavedSessions ? session.listSavedSessions().length : 0) + ' in this browser'],
        ]),
        h('div', { class: 'row wrap mt12' },
          h('button', { type: 'button', class: 'btn ghost', onclick: () => { updatePreferences(defaultPreferences()); session.setAutoReconnect({ enabled: true, attempts: 2, delayMs: 350 }); session.setApiBase(''); session.setAiToken({ apiKey: '', baseUrl: '', model: '', provider: 'keyless' }); toast('App preferences reset to defaults. Saved sessions were kept; the AI key in this tab was cleared.', 'ok'); render(); } }, 'Reset app preferences')
        )
      ),
    ];
  }

  function statusToneForTest(status) {
    if (status === 'PASS') return 'ok';
    if (status === 'FAIL') return 'err';
    if (status === 'BLOCKED' || status === 'UNSUPPORTED') return 'warn';
    if (status === 'SIMULATED PASS') return 'purple';
    return 'info';
  }

  async function fetchCheck(url, options = {}, timeoutMs = 8000) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), timeoutMs);
    try { return await fetch(url, { ...options, cache: 'no-store', signal: controller.signal }); }
    finally { clearTimeout(timer); }
  }

  async function runSelfCheck() {
    if (ui.selfTestRunning) return;
    ui.selfTestRunning = true;
    ui.selfTestResults = [];
    render();
    const results = [];
    const add = (id, label, status, detail, tone = null) => {
      const entry = { id, label, status, tone: tone || statusToneForTest(status), detail, at: new Date().toISOString() };
      results.push(entry);
      ui.selfTestResults = results.slice();
      ui.selfTestAt = entry.at;
      render();
    };
    try {
      const platform = detectPlatform();
      const caps = detectCapabilities();
      add('https', 'HTTPS / secure context', platform.https || platform.localHost ? 'PASS' : 'FAIL', platform.https ? 'Served over HTTPS (' + platform.protocol + ').' : platform.localHost ? 'Localhost HTTP test only; a public install needs HTTPS.' : 'This page is not HTTPS. PWA install and service workers need HTTPS on a public device.');

      // Manifest + icon reachability (real same-origin GETs).
      try {
        const res = await fetchCheck('./manifest.webmanifest', { headers: { Accept: 'application/manifest+json, application/json' } });
        if (!res.ok) throw new Error('HTTP ' + res.status);
        const manifest = await res.json();
        const icons = Array.isArray(manifest.icons) ? manifest.icons : [];
        const required = ['name', 'short_name', 'start_url', 'display', 'icons'];
        const missing = required.filter((k) => !manifest[k] || (k === 'icons' && !icons.length));
        if (missing.length) throw new Error('Manifest fields missing: ' + missing.join(', '));
        const failures = [];
        const optionalFailures = [];
        const checks = await Promise.all(icons.slice(0, 4).filter((icon) => icon && icon.src).map(async (icon) => {
          const isSvg = /\.svg(?:\?|$)/i.test(String(icon.src));
          try {
            const ir = await fetchCheck(new URL(icon.src, location.href).href, { cache: 'no-store' }, 15000);
            return { icon, ok: ir.ok, detail: ir.ok ? '' : icon.src + ' HTTP ' + ir.status, optional: isSvg };
          } catch (err) {
            return { icon, ok: false, detail: icon.src + ' ' + (err && err.message ? err.message : 'failed'), optional: isSvg };
          }
        }));
        const requiredChecks = checks.filter((c) => !c.optional);
        for (const c of checks) {
          if (c.ok) continue;
          if (c.optional) optionalFailures.push(c.detail);
          else failures.push(c.detail);
        }
        if (!requiredChecks.length) throw new Error('No 192x192/512x512 PNG installability icon is declared in the manifest.');
        if (failures.length) throw new Error('Required PNG icon(s) unreachable: ' + failures.join('; '));
        const checked = checks.length - optionalFailures.length;
        add('manifest', 'PWA manifest and icons', 'PASS', 'Manifest parsed (name, short_name, start_url, display, ' + icons.length + ' icon entries); ' + checked + ' icon request(s) returned OK' + (optionalFailures.length ? '; optional SVG check failed (' + optionalFailures.join('; ') + '), the PNG installability icons are reachable' : '') + '. Installability also depends on the browser and HTTPS.');
      } catch (err) {
        add('manifest', 'PWA manifest and icons', 'FAIL', 'Manifest or icon check failed: ' + (err && err.message ? err.message : String(err)));
      }

      // Service worker support/registration.
      if (!caps.serviceWorker.supported) {
        add('service-worker', 'Service Worker', 'UNSUPPORTED', 'This browser does not expose a Service Worker API; no offline shell is claimed.');
      } else if (ui.pwa && ui.pwa.status === 'registered') {
        add('service-worker', 'Service Worker', 'PASS', 'Registered for scope ' + ((ui.pwa.registration && ui.pwa.registration.scope) || './') + '. Update state: ' + (ui.pwa.updateAvailable ? 'an update is waiting' : 'no update waiting') + '. A reload is needed before controller status changes.');
      } else {
        add('service-worker', 'Service Worker', 'FAIL', 'Registration state: ' + ((ui.pwa && ui.pwa.note) || (ui.pwa && ui.pwa.status) || 'unknown') + '.');
      }

      // Backend health (real request; no result invented).
      try {
        const health = await session.refreshServerHealth();
        if (health && session.state.server.status === 'ok') {
          add('backend', 'Backend health', 'PASS', 'Product server answered /api/health (version ' + (health.version || 'unknown') + '). Online AI: ' + (health.ai && health.ai.keylessAvailable ? 'keyless providers configured' : 'no keyless providers or keyed configuration') + '. CORS default: ' + ((health.cors && health.cors.defaultMode) || 'same-origin') + '.');
        } else {
          add('backend', 'Backend health', 'FAIL', (session.state.server.note || 'The product server did not answer /api/health. A static preview has no backend; use the product server/Docker or a deployed backend.'));
        }
      } catch (err) {
        add('backend', 'Backend health', 'FAIL', err && err.message ? err.message : String(err));
      }

      // WebSocket connectivity (only when the browser has WebSocket).
      if (!caps.webSocket.supported) {
        add('websocket', 'WebSocket health', 'UNSUPPORTED', 'This browser does not expose a WebSocket API.');
      } else {
        const ws = await testWebSocketHealth({ url: wsHealthUrl(location), WebSocketImpl: typeof WebSocket === 'function' ? WebSocket : null, timeoutMs: 6000 });
        ui.wsHealthResult = ws;
        add('websocket', 'WebSocket health', ws.ok ? 'PASS' : ws.status === 'unsupported' ? 'UNSUPPORTED' : 'FAIL', (ws.ok ? 'Health frame received from ' + (ws.url || wsHealthUrl(location)) + ' (server ' + (ws.serverVersion || 'unknown') + ').' : (ws.message || 'WebSocket health failed.')) + ' This is server WebSocket connectivity, not an adapter bridge.');
      }

      // AI + online knowledge provider health (real tiny provider requests).
      try {
        const ph = await session.refreshProviderHealth({ probe: 'all' });
        ui.providerHealth = ph;
        if (ph.status !== 'checked') {
          const why = (ph.error && (ph.error.code ? ph.error.code + ' — ' : '') + (ph.error.message || 'provider health check unavailable')) || 'the product server could not be reached';
          add('ai-providers', 'AI provider health', 'BLOCKED', 'No real provider check was made: ' + why + '. This is not a provider PASS and no AI result is claimed.');
          add('knowledge-providers', 'Online knowledge source health', 'BLOCKED', 'No real public endpoint check was made: ' + why + '. This is not a source PASS and no source list is invented.');
        } else {
          const aiList = Array.isArray(ph.ai) ? ph.ai : [];
          const kList = Array.isArray(ph.knowledge) ? ph.knowledge : [];
          const aiOk = aiList.filter((p) => p.status === 'ok' || p.status === 'degraded').length;
          const aiLimited = aiList.filter((p) => p.status === 'rate_limited' || p.status === 'blocked').length;
          const aiError = aiList.filter((p) => p.status === 'error' || p.status === 'timeout').length;
          const aiStatus = aiOk > 0 ? 'PASS' : aiLimited > 0 ? 'BLOCKED' : 'FAIL';
          add('ai-providers', 'AI provider health', aiStatus, 'Real provider check: ' + aiList.length + ' provider(s); ' + aiOk + ' returned a valid reply, ' + aiLimited + ' rate-limited/blocked, ' + aiError + ' error/timeout. No live AI diagnosis is claimed by this health check.');
          const kOk = kList.filter((p) => p.status === 'ok' || p.status === 'degraded').length;
          const kError = kList.filter((p) => p.status === 'error' || p.status === 'timeout').length;
          const kStatus = kOk > 0 ? 'PASS' : 'FAIL';
          add('knowledge-providers', 'Online knowledge source health', kStatus, 'Real public endpoint check: ' + kList.length + ' source(s); ' + kOk + ' returned JSON, ' + kError + ' error/timeout. Optional keyed providers are listed as configured/not configured without spending a key.');
        }
      } catch (err) {
        add('ai-providers', 'AI provider health', 'BLOCKED', 'The provider health request could not run: ' + (err && err.message ? err.message : String(err)) + '. No provider result is invented.');
        add('knowledge-providers', 'Online knowledge source health', 'BLOCKED', 'The provider health request could not run: ' + (err && err.message ? err.message : String(err)) + '. No source result is invented.');
      }

      // Adapter connection / ECU evidence state (do not fake when absent).
      const st = session.state;
      if (st.status === 'connected') {
        const sim = Boolean(st.transport && st.transport.isSimulator);
        add('adapter', 'Adapter connection', sim ? 'SIMULATED PASS' : 'PASS', (st.transport ? st.transport.label : 'adapter') + (sim ? ' — labelled simulator; not hardware validation' : ' — a real adapter session') + '. Protocol: ' + (st.protocol ? st.protocol.name : 'not detected') + '.');
      } else if (st.status === 'error') {
        add('adapter', 'Adapter connection', 'FAIL', (st.lastError ? st.lastError.code + ': ' + st.lastError.message : 'The last connection attempt failed.'));
      } else {
        add('adapter', 'Adapter connection', 'NOT RUN', 'No adapter is connected in this session. This is not an app failure; connect a real adapter or the labelled simulator.');
      }
      const lastComm = lastEcuCommunication(st);
      add('ecu-comm', 'Last successful ECU communication', lastComm ? 'PASS' : 'NOT RUN', lastComm ? 'Last ECU communication: ' + formatTime(lastComm) + '. ' + (st.transport && st.transport.isSimulator ? 'Simulator data, not a real vehicle.' : 'From this session\'s connected adapter.') : 'No ECU communication has happened in this browser session.');
    } finally {
      ui.selfTestRunning = false;
      ui.selfTestAt = new Date().toISOString();
      ui.selfTestResults = results.slice();
      render();
      const passed = results.filter((r) => r.status === 'PASS' || r.status === 'SIMULATED PASS').length;
      const failed = results.filter((r) => r.status === 'FAIL').length;
      const blocked = results.filter((r) => r.status === 'BLOCKED' || r.status === 'UNSUPPORTED').length;
      toast('Self-check finished: ' + passed + ' PASS, ' + failed + ' FAIL, ' + blocked + ' BLOCKED/UNSUPPORTED, ' + results.filter((r) => r.status === 'NOT RUN').length + ' NOT RUN.', failed ? 'err' : 'ok');
    }
  }

  function renderTesting() {
    const st = session.state;
    const device = describeDevice();
    const caps = detectCapabilities();
    const platform = caps.platform;
    const url = currentAppUrl();
    const wsUrl = wsHealthUrl(location);
    const lastComm = lastEcuCommunication(st);
    const pwa = ui.pwa || {};
    const server = st.server || { status: 'unknown' };
    const results = ui.selfTestResults || [];
    const qrHolder = h('div', { class: 'qr-holder' });
    drawQr(qrHolder, url);

    const compatNodes = compatibilityRows().map((r) => h('div', { class: 'subcard compatibility-row' },
      h('div', { class: 'row spread start wrap' }, h('strong', { class: 'small', text: r.method }), badge(r.status, r.tone)),
      h('div', { class: 'small soft mt4', text: r.detail })
    ));

    const resultNodes = results.length
      ? results.map((r) => h('div', { class: 'subcard test-result-row' },
          h('div', { class: 'row spread start wrap' }, h('strong', { class: 'small', text: r.label }), badge(r.status, r.tone)),
          h('div', { class: 'small soft mt4', text: r.detail || '' }),
          h('div', { class: 'small muted mt4', text: formatTime(r.at) })
        ))
      : [h('div', { class: 'small muted', text: 'No self-check has been run in this browser session. The cards above still show live capability detection; nothing is labelled PASS until a check actually runs.' })];

    const ws = ui.wsHealthResult;
    const wsBadge = !caps.webSocket.supported
      ? badge('Unsupported in this browser', 'warn')
      : ws ? badge(ws.ok ? 'Connected' : ws.status === 'unsupported' ? 'Unsupported' : 'Not connected', ws.ok ? 'ok' : 'warn') : badge('Not checked', 'info');

    const installed = Boolean(platform.standalone || (ui.installPrompt && ui.installPrompt.installed));
    const pwaState = pwa.status || 'not_started';
    return [
      h('section', { class: 'card hero mobile-hero' },
        h('div', { class: 'eyebrow' }, h('span', { class: 'dot info' }), 'Diagnostic Testing Dashboard'),
        h('h2', { text: 'Check this device, browser, PWA and live services honestly.' }),
        h('p', { text: 'Unsupported APIs are marked UNSUPPORTED, not PASS. Real provider health checks are tiny real requests; no AI diagnosis, vehicle reading or source is invented. Browser emulation is not a physical-device validation.' }),
        h('div', { class: 'row wrap mt12' },
          h('button', { type: 'button', class: 'btn primary', disabled: ui.selfTestRunning, onclick: () => runSelfCheck() }, ui.selfTestRunning ? 'Running self-check…' : 'Run self-check'),
          h('button', { type: 'button', class: 'btn', disabled: ui.selfTestRunning, onclick: () => runAction('Checking provider health', async () => { ui.providerHealth = await session.refreshProviderHealth({ probe: 'all' }); render(); return ui.providerHealth; }) }, 'Check provider health')
        )
      ),
      card('Device & browser information', kv([
        ['Device / OS', device.os],
        ['Browser', device.browser + ' (' + device.browserEngine + ')'],
        ['Display mode', device.displayMode + (device.standalone ? ' (standalone / installed)' : '')],
        ['Protocol / host', (device.protocol || 'unknown') + ' · ' + (device.hostname || 'unknown')],
        ['Secure context / HTTPS', device.https ? 'HTTPS' : platform.localHost ? 'Localhost HTTP test' : 'Not HTTPS'],
        ['Network', device.online ? 'online' : 'offline'],
        ['Screen', device.screen],
        ['Touch', device.touch ? 'yes' : 'no'],
        ['Language', device.language],
        ['Platform', device.platform],
      ]), h('details', { class: 'mt8' }, h('summary', { class: 'small muted', text: 'User agent' }), h('div', { class: 'mono small mt4', text: device.userAgent }))),
      card('Browser API capabilities', h('div', { class: 'pill-list mb12' },
        badge(caps.webSerial.supported ? 'Web Serial available' : 'Web Serial UNSUPPORTED', caps.webSerial.supported ? 'ok' : 'warn'),
        badge(caps.webBluetooth.supported ? 'Web Bluetooth available' : 'Web Bluetooth UNSUPPORTED', caps.webBluetooth.supported ? 'ok' : 'warn'),
        badge(caps.webSocket.supported ? 'WebSocket available' : 'WebSocket UNSUPPORTED', caps.webSocket.supported ? 'ok' : 'warn'),
        badge(caps.serviceWorker.supported ? (caps.serviceWorker.supported && platform.secureContext ? 'Service Worker available' : 'Service Worker needs HTTPS') : 'Service Worker UNSUPPORTED', caps.serviceWorker.supported ? 'ok' : 'warn'),
        badge(caps.notifications.supported ? 'Notifications available' : 'Notifications UNSUPPORTED', caps.notifications.supported ? 'ok' : 'warn')
      ), h('div', { class: 'grid' }, ...compatNodes)),
      card('PWA install, HTTPS & QR',
        h('div', { class: 'pill-list' },
          badge(installed ? 'Installed (standalone)' : 'Not installed in this window', installed ? 'ok' : 'info'),
          badge('Manifest: ./manifest.webmanifest', 'info'),
          badge('Service worker: ' + pwaState, pwaState === 'registered' ? 'ok' : pwaState === 'failed' ? 'err' : 'info'),
          badge(pwa.updateAvailable ? 'Update waiting' : 'No update waiting', pwa.updateAvailable ? 'ok' : 'info'),
          badge(device.https ? 'HTTPS' : platform.localHost ? 'Localhost HTTP test' : 'Not HTTPS', device.https ? 'ok' : 'warn')
        ),
        h('div', { class: 'field mt12' }, h('label', { text: 'Current public / page URL' }), h('div', { class: 'mono small url-box', text: url || 'unavailable' })),
        qrHolder,
        h('div', { class: 'small muted mt8', text: 'The QR code above encodes this page\'s current URL exactly as the browser has it. On a static preview it points to the static app shell; the backend status below says whether the product server is reachable. Install needs HTTPS, a valid manifest and a registered service worker.' }),
        ui.installPrompt && ui.installPrompt.available && !installed ? h('div', { class: 'row wrap mt12' }, h('button', { type: 'button', class: 'btn primary', onclick: installApp }, 'Install app')) : null
      ),
      card('Backend & WebSocket connectivity', kv([
        ['Backend health', badge(server.status, server.status === 'ok' ? 'ok' : server.status === 'unreachable' ? 'err' : '')],
        ['Backend version', server.raw && server.raw.version ? server.raw.version : '—'],
        ['Backend note', server.note || '—'],
        ['WebSocket URL', wsUrl || 'unavailable'],
        ['WebSocket status', wsBadge],
        ['WebSocket detail', ws ? (ws.message || (ws.ok ? 'Health frame received.' : 'No health frame.')) : 'Not checked in this session.'],
        ['CORS default', server.raw && server.raw.cors ? server.raw.cors.defaultMode + (server.raw.cors.allowlistConfigured ? ' + allowlist configured' : ' (no CORS allowlist)') : 'same-origin (default)'],
        ['Realtime endpoint', server.raw && server.raw.features && server.raw.features.realtime ? server.raw.features.realtime.webSocketPath : '/ws/health'],
      ]), h('div', { class: 'row wrap mt12' },
        h('button', { type: 'button', class: 'btn small', onclick: () => runAction('Refreshing server health', () => session.refreshServerHealth(), { quiet: true }) }, 'Refresh backend health'),
        h('button', { type: 'button', class: 'btn small', disabled: !caps.webSocket.supported || ui.selfTestRunning, onclick: () => runAction('Testing WebSocket health', async () => { ui.wsHealthResult = await testWebSocketHealth({ url: wsHealthUrl(location), WebSocketImpl: typeof WebSocket === 'function' ? WebSocket : null, timeoutMs: 6000 }); render(); return ui.wsHealthResult; }) }, 'Test WebSocket')
      ), h('div', { class: 'small muted mt8', text: 'This WebSocket endpoint reports server health frames only; it is not an OBD adapter bridge. Cross-origin WebSocket use requires the page origin in CORS_ORIGINS and wss:// on HTTPS.' })),
      card('AI provider health', ...providerHealthNodes('ai'), h('div', { class: 'row wrap mt12' }, h('button', { type: 'button', class: 'btn small', disabled: ui.selfTestRunning, onclick: () => runAction('Checking AI provider health', async () => { ui.providerHealth = await session.refreshProviderHealth({ probe: 'all' }); render(); return ui.providerHealth; }) }, 'Check AI provider health'))),
      card('Online knowledge source health', ...providerHealthNodes('knowledge'), h('div', { class: 'small muted mt8', text: 'Real public endpoints are probed by the product server; a rate-limit/error is reported. Optional keyed search providers are listed without spending their keys.' })),
      card('Adapter connection & last ECU communication', kv([
        ['Adapter connection', badge(st.status, toneForStatus(st.status))],
        ['Transport', st.transport ? st.transport.label + (st.transport.isSimulator ? ' — SIMULATOR, NOT A VEHICLE' : '') : 'not connected'],
        ['Protocol', st.protocol ? st.protocol.name + ' (raw ' + (st.protocolRaw || '—') + ')' : 'not detected'],
        ['Last ECU communication', lastComm ? formatTime(lastComm) : 'none in this session'],
        ['Automatic reconnect', (st.autoReconnect && st.autoReconnect.enabled) ? (st.autoReconnect.status || 'idle') : 'off'],
        ['Last disconnect', st.lastDisconnect ? (st.lastDisconnect.reason || 'disconnected') + (st.lastDisconnect.canReconnect ? ' · reconnectable' : ' · no reconnect') : '—'],
        ['Last reconnect', st.lastReconnect ? st.lastReconnect.status + (st.lastReconnect.attempt ? ' (attempt ' + st.lastReconnect.attempt + '/' + st.lastReconnect.attempts + ')' : '') : '—'],
      ]), h('div', { class: 'row wrap mt12' }, h('button', { type: 'button', class: 'btn small', onclick: () => navigate('connect') }, 'Open Connect Vehicle'), h('button', { type: 'button', class: 'btn small', onclick: () => navigate('home') }, 'Open Connection Diagnostics'))),
      card('Test results & errors', h('div', { class: 'grid' }, ...resultNodes), h('div', { class: 'row wrap mt12' },
        h('button', { type: 'button', class: 'btn primary', disabled: ui.selfTestRunning, onclick: () => runSelfCheck() }, ui.selfTestRunning ? 'Running self-check…' : 'Run self-check'),
        h('button', { type: 'button', class: 'btn ghost', onclick: () => { ui.selfTestResults = []; ui.selfTestAt = null; ui.wsHealthResult = null; ui.cacheStatus = null; render(); } }, 'Clear results')
      ), h('div', { class: 'small muted mt8', text: 'Results are kept in this page only and are not uploaded. FAIL means a check ran and failed; UNSUPPORTED means this browser lacks the API; BLOCKED means an external provider/device was unavailable; NOT RUN means no adapter/check was attempted. A simulated adapter is labelled SIMULATED PASS.' })),
    ];
  }

  // --- Vehicle -------------------------------------------------------------
  function renderVehicle() {
    const st = session.state;
    if (!st.vehicle) {
      return [emptyState('No vehicle identity yet', 'Connect an adapter and let the ECU identify itself. No fixed vehicle record is loaded before a connection.')];
    }
    const v = st.vehicle;
    const decoded = v.vinDecoded;
    const identityCard = card('ECU identity — read from the vehicle',
      h('div', { class: 'row wrap mb12' }, badge(v.vin ? 'VIN read from ECU' : 'VIN not returned', v.vin ? 'ok' : 'warn'), badge('Read ' + formatTime(v.readAt)), st.transport && st.transport.isSimulator ? badge('Simulator — not a real vehicle', 'purple') : null),
      kv([
        ['VIN', v.vin || 'not returned by Mode 09 PID 02'],
        ['VIN source', v.vinSource || 'unavailable'],
        ['CALID', v.calid || 'not returned'],
        ['CVN', v.cvn || 'not returned'],
        ['ECU name', v.ecuName || 'not returned'],
        ['Note', v.note || '—'],
      ]),
      h('div', { class: 'alert info mt12' }, 'Identity fields come from Mode 09 responses. A VIN is not decoded by the app; online decode is a separate request to NHTSA vPIC and is labelled with its source and retrieval time.'),
      h('div', { class: 'row wrap mt12' },
        h('button', { type: 'button', class: 'btn primary', disabled: !v.vin || Boolean(ui.busy), onclick: () => runAction('Decoding VIN online', () => session.decodeVinOnline()) }, decoded ? 'Re-decode VIN online' : 'Decode VIN online (NHTSA vPIC)')
      ),
      v.vinDecodeError ? h('div', { class: 'alert err mt8' }, h('strong', { text: v.vinDecodeError.code + ': ' }), v.vinDecodeError.message) : null
    );

    const decodedCard = card('Online VIN decode — NHTSA vPIC',
      decoded ? h('div', {},
        kv([
          ['Make', decoded.Make || 'not returned'], ['Model', decoded.Model || 'not returned'], ['Model year', decoded.ModelYear || 'not returned'],
          ['Series / trim', [decoded.Series, decoded.Trim].filter(Boolean).join(' / ') || 'not returned'], ['Body class', decoded.BodyClass || 'not returned'],
          ['Vehicle type', decoded.VehicleType || 'not returned'], ['Engine', [decoded.EngineHP ? decoded.EngineHP + ' hp' : null, decoded.DisplacementL ? decoded.DisplacementL + ' L' : null, decoded.EngineCylinders ? decoded.EngineCylinders + ' cyl' : null].filter(Boolean).join(', ') || 'not returned'],
          ['Fuel', decoded.FuelTypePrimary || 'not returned'], ['Plant country', decoded.PlantCountry || 'not returned'],
        ]),
        h('div', { class: 'small muted mt8', text: 'Source: ' + (v.vinDecodeSource && v.vinDecodeSource.url ? v.vinDecodeSource.url : 'NHTSA vPIC') + ' · retrieved ' + formatTime(v.vinDecodeAt) }),
        v.vinDecodeSource && v.vinDecodeSource.note ? h('div', { class: 'small muted mt4', text: v.vinDecodeSource.note }) : null
      ) : h('div', { class: 'small muted', text: v.vin ? 'Not requested yet. Press “Decode VIN online”. This sends the VIN to NHTSA vPIC.' : 'No VIN was returned by the ECU, so no online decode is requested.' })
    );

    const adapterCard = card('Adapter, protocol and ECU modules',
      kv([
        ['Transport', st.transport ? st.transport.label : '—'],
        ['Adapter identity', st.transport && st.transport.adapterIdentity ? st.transport.adapterIdentity : '—'],
        ['Protocol', st.protocol ? st.protocol.name + ' (raw ' + (st.protocolRaw || '—') + ')' : 'not detected'],
        ['Protocol evidence', st.protocol ? (st.protocol.detected ? 'Adapter reported it with ATDPN; no per-vehicle claim is made.' : 'Adapter did not report a recognised protocol code.') : '—'],
        ['Battery voltage', st.voltage == null ? 'not read' : st.voltage.toFixed(2) + ' V'],
        ['Supported PIDs', (st.supportedPids || []).length ? st.supportedPids.length + ' listed by the ECU' : 'support bitmap not readable / no PID listed'],
      ])
    );

    const sourcesCard = card('Mode 09 responses (per-PID evidence)',
      h('div', { class: 'table-wrap' }, h('table', { class: 'data' },
        h('thead', {}, h('tr', {}, ...['Field', 'Request', 'Status', 'Value', 'Note', 'When'].map((t) => h('th', { scope: 'col', text: t })))),
        h('tbody', {}, ...(v.ecuIdentitySources || []).map((s) => h('tr', {},
          h('td', { text: s.field }), h('td', { class: 'mono', text: s.pid }), h('td', {}, badge(s.status || 'unknown', s.ok ? 'ok' : 'warn')), h('td', { class: 'mono', text: s.text || '—' }), h('td', { class: 'small muted', text: s.note || '—' }), h('td', { class: 'small muted', text: formatTime(s.at) })
        )))
      ))
    );

    return [identityCard, h('div', { class: 'grid two' }, decodedCard, adapterCard), sourcesCard,
      card('What is deliberately absent',
        h('p', { class: 'small soft', text: 'No preloaded make/model/year, no stored vehicle profile and no fixed 37-car catalogue are shown as current vehicle data. The VIN and ECU strings above are what the vehicle answered in this session; the vPIC table is an online decode with its source and retrieval time.' })
      )];
  }

  // --- Live ---------------------------------------------------------------
  function renderLive() {
    const st = session.state;
    if (st.status !== 'connected') return [emptyState('No live session', 'Connect an OBD adapter to stream Mode 01 PIDs. Nothing is displayed as live data before a connection.')];
    const entries = Object.values(st.live || {}).map((rec) => {
      const recSummary = liveSummary(st.live)[rec.pid];
      return { ...rec, summary: recSummary };
    });
    const sorted = entries.sort((a, b) => {
      const ai = DEFAULT_LIVE_PIDS.indexOf(a.pid), bi = DEFAULT_LIVE_PIDS.indexOf(b.pid);
      if (ai !== -1 || bi !== -1) return (ai === -1 ? 999 : ai) - (bi === -1 ? 999 : bi);
      return String(a.pid).localeCompare(String(b.pid));
    });
    const interval = h('select', { class: 'input', 'aria-label': 'Polling interval', style: 'width:auto' }, ...[500, 1000, 2000, 5000].map((ms) => h('option', { value: String(ms), text: (ms / 1000).toFixed(1) + ' s' })));
    interval.value = String(st.liveMeta.intervalMs || 1200);
    if (interval.value !== String(st.liveMeta.intervalMs || 1200)) interval.value = '1000';
    interval.addEventListener('change', () => { session.setPollInterval(Number(interval.value)); });
    const header = card('Live stream control',
      h('div', { class: 'row wrap' },
        badge(st.liveMeta.polling ? 'Polling' : 'Stopped', st.liveMeta.polling ? 'ok' : 'warn'),
        badge('Sequence ' + st.liveMeta.sequence),
        badge('Last cycle ' + formatTime(st.liveMeta.lastPollAt)),
        st.transport && st.transport.isSimulator ? badge('Simulator — not a vehicle', 'purple') : null,
        badge((st.supportedPids || []).length + ' supported PIDs', (st.supportedPids || []).length ? 'ok' : 'warn')
      ),
      h('div', { class: 'row wrap mt12' },
        h('label', { class: 'small muted', for: 'pollInterval' }, 'Interval'), interval,
        st.liveMeta.polling ? h('button', { type: 'button', class: 'btn small', onclick: () => { session.stopPolling(); render(); } }, 'Pause polling') : h('button', { type: 'button', class: 'btn small primary', onclick: () => runAction('Starting live polling', () => session.startPolling({ intervalMs: Number(interval.value) })) }, 'Start polling'),
        h('button', { type: 'button', class: 'btn small', disabled: Boolean(ui.busy), onclick: () => runAction('Reading live PIDs now', () => session.pollOnce()) }, 'Read live PIDs now'),
        h('button', { type: 'button', class: 'btn small ghost', onclick: () => navigate('commands') }, 'Command log')
      ),
      st.liveMeta.lastError ? h('div', { class: 'alert warn mt8', text: st.liveMeta.lastError }) : null,
      h('div', { class: 'small muted mt8', text: 'Only PIDs listed by the ECU support bitmap are polled. A NO DATA answer keeps the last value marked stale and is never shown as zero. A PID the ECU does not support is shown as “Not supported by this ECU”, never as 0. Stale cards are dashed.' })
    );
    const tiles = sorted.length ? sorted.map((rec) => {
      const samples = rec.summary ? rec.summary.samples : 0;
      const hasValue = rec.value != null && Number.isFinite(Number(rec.value));
      const stale = rec.stale === true || !hasValue;
      return h('div', { class: 'tile' + (stale ? ' stale' : '') },
        h('div', { class: 'tile-top' },
          h('div', {}, h('div', { class: 'tile-name', text: rec.name || pidName(rec.pid) }), h('div', { class: 'tile-pid', text: 'PID 0x' + rec.pid + ' · ' + (rec.unit || '') })),
          badge(hasValue ? (stale ? 'stale' : 'live') : (rec.lastStatus || 'NO DATA'), hasValue ? (stale ? 'warn' : 'ok') : 'warn')
        ),
        hasValue ? h('div', {}, h('span', { class: 'value small-value', text: Number(rec.value).toFixed(rec.unit === 'rpm' || rec.unit === 'km/h' || rec.unit === 'kPa' || rec.unit === '°C' ? 0 : 2) }), h('span', { class: 'unit', text: rec.unit || '' })) : h('div', { class: 'value small-value muted', text: 'No data' }),
        h('div', { class: 'small muted mt4', text: (samples ? samples + ' samples · range ' + rec.summary.min + '–' + rec.summary.max + ' ' + (rec.unit || '') : (rec.note || 'Waiting for an answer from the ECU')) + ' · ' + relativeAge(rec.at) }),
        svgSpark(rec.samples || [])
      );
    }) : [emptyState('No supported live PID answered', 'The support bitmap did not list a default live PID, or the ECU returned NO DATA for every default request. The support notes are below; no value is filled in.')];
    const supportedList = (st.supportedPids || []).length ? h('div', { class: 'pill-list mt8' }, ...st.supportedPids.map((p) => badge('0x' + p + ' ' + pidName(p), 'info'))) : null;
    const notes = (st.supportNotes || []).length ? h('div', { class: 'alert warn mt8' }, 'Support bitmap notes: ' + st.supportNotes.map((n) => n.request + ' → ' + n.status + (n.message ? ' (' + n.message + ')' : '')).join(' · ')) : null;
    return [header, card('Sensor readings — observed ECU data', notes, supportedList, h('div', { class: 'grid auto mt12' }, ...tiles))];
  }

  // --- Local & AI analysis rendering --------------------------------------
  function renderHypotheses(list, sourceLabel) {
    if (!list || !list.length) return emptyState('No hypotheses yet', sourceLabel || 'Read the ECU or run the analysis first.');
    return h('div', {}, ...list.map((hyp) => h('div', { class: 'finding' },
      h('div', { class: 'row spread wrap start' },
        h('div', {}, h('h4', { text: (hyp.rank ? hyp.rank + '. ' : '') + (hyp.title || 'Hypothesis') }), hyp.dtcCode ? h('div', { class: 'small mono muted', text: hyp.dtcCode }) : null),
        h('div', { class: 'pill-list' }, badge(hyp.confirmed ? 'Confirmed by user test' : 'Possible cause — not confirmed', hyp.confirmed ? 'ok' : 'warn'), hyp.classification ? badge('evidence: ' + hyp.classification, hyp.classification === 'CONFIRMED' ? 'ok' : hyp.classification === 'STRONGLY_SUPPORTED' ? 'info' : hyp.classification === 'POSSIBLE' ? 'warn' : '') : null)
      ),
      h('div', { class: 'cause', text: hyp.cause || 'No cause stated.' }),
      h('div', { class: 'meta' }, hyp.system ? badge('System: ' + hyp.system) : null, hyp.component ? badge('Component: ' + hyp.component) : null, hyp.likelihood ? badge('Likelihood: ' + hyp.likelihood) : null, hyp.confirmationNote ? badge(hyp.confirmationNote, hyp.confirmed ? 'ok' : 'warn') : null),
      hyp.supportingEvidence && hyp.supportingEvidence.length ? h('div', { class: 'small muted' }, 'Supporting evidence: ', ...hyp.supportingEvidence.map((id) => h('span', { class: 'evidence-ref', text: id }))) : h('div', { class: 'small muted', text: 'No supporting evidence reference attached.' }),
      hyp.contradictingEvidence && hyp.contradictingEvidence.length ? h('div', { class: 'small warn' }, 'Contradicting evidence: ', ...hyp.contradictingEvidence.map((id) => h('span', { class: 'evidence-ref', text: id }))) : h('div', { class: 'small muted', text: 'No contradicting evidence recorded.' }),
      hyp.sourceReferences && hyp.sourceReferences.length ? h('div', { class: 'small muted' }, 'Source references: ', ...hyp.sourceReferences.map((id) => h('span', { class: 'evidence-ref', text: id }))) : null,
      hyp.confirmingTest ? h('div', { class: 'small mt8' }, h('strong', { text: 'Confirming test: ' }), hyp.confirmingTest) : null,
      hyp.evidenceGaps && hyp.evidenceGaps.length ? h('div', { class: 'small muted mt4', text: 'Evidence gaps: ' + hyp.evidenceGaps.join(' ') }) : null
    )));
  }

  function renderLocalAnalysis(local) {
    if (!local) return emptyState('No local triage yet', 'Read the ECU, or press “Run local triage”. Local triage is rule-based and is not the online AI model.');
    const wrap = h('div', { class: 'screen-body' });
    wrap.append(h('div', { class: 'alert info' }, h('strong', { text: 'Local rule-based triage — not the online AI model. ' }), 'It uses observed ECU/live evidence and the generic DTC references only. Every cause remains a possible cause unless a user-recorded measured test confirms it.'));
    const summaryGrid = h('div', { class: 'grid three' });
    summaryGrid.append(subcard('Root cause status', badge(local.rootCause.status, local.summary.confirmedFaults ? 'ok' : 'warn'), h('div', { class: 'small soft mt8', text: local.rootCause.summary })));
    summaryGrid.append(subcard('Evidence summary', kv([['Active DTCs', local.summary.activeDtcCodes.length ? local.summary.activeDtcCodes.join(', ') : 'none in answered modes'], ['Stored / pending / permanent', local.summary.activeCounts.stored + ' / ' + local.summary.activeCounts.pending + ' / ' + local.summary.activeCounts.permanent], ['Live samples', String(local.summary.liveSampleCount)], ['Anomalies triggered', String(local.summary.anomalies)], ['Confirmed faults', String(local.summary.confirmedFaults)]])));
    summaryGrid.append(subcard('DTC read status', local.summary.dtcReadState ? kv(Object.entries(local.summary.dtcReadState).map(([k, v]) => [k, v])) : h('div', { class: 'small muted', text: 'No DTC read yet.' })));
    wrap.append(summaryGrid);
    const grid = h('div', { class: 'grid two' });
    const anomaliesCard = h('div', { class: 'card' }, h('h3', { text: 'Attention thresholds (not a diagnosis)' }));
    if (!local.abnormalities.length) {
      anomaliesCard.append(h('div', { class: 'small muted', text: 'No generic attention threshold was triggered. That does not prove the vehicle is fault-free.' }));
    } else {
      const list = h('div', {});
      for (const a of local.abnormalities) {
        const item = h('div', { class: 'finding ' + (a.attention === 'high' ? 'high' : a.attention === 'caution' ? 'caution' : '') });
        item.append(h('div', { class: 'row spread wrap' }, h('h4', { text: a.title }), badge(a.attention, a.attention === 'high' ? 'err' : a.attention === 'caution' ? 'warn' : 'info')));
        item.append(h('div', { class: 'small soft mt4', text: a.detail }));
        item.append(h('div', { class: 'small muted mt4', text: a.threshold + (a.pid ? ' · PID 0x' + a.pid : '') }));
        if (a.evidenceIds && a.evidenceIds.length) item.append(h('div', { class: 'mt4' }, ...a.evidenceIds.map((id) => h('span', { class: 'evidence-ref', text: id }))));
        list.append(item);
      }
      anomaliesCard.append(list);
    }
    const missingCard = h('div', { class: 'card' }, h('h3', { text: 'What is missing' }));
    if (!local.knowledgeGaps.length) {
      missingCard.append(h('div', { class: 'small muted', text: 'No evidence gap was listed for this analysis.' }));
    } else {
      const ul = h('ul', { class: 'small soft' });
      for (const g of local.knowledgeGaps) ul.append(h('li', { text: g }));
      missingCard.append(ul);
    }
    grid.append(anomaliesCard, missingCard);
    wrap.append(grid);
    const hypCard = h('div', { class: 'card' }, h('h3', { text: 'Hypotheses — possible causes, not confirmed' }));
    hypCard.append(renderHypotheses(local.hypotheses, 'Local triage could not form a hypothesis from the current evidence.'));
    wrap.append(hypCard);
    const testsCard = h('div', { class: 'card' }, h('h3', { text: 'Next tests' }));
    if (!local.nextTests.length) {
      testsCard.append(h('div', { class: 'small muted', text: 'No next test is recorded yet.' }));
    } else {
      const list = h('div', {});
      for (const t of local.nextTests) {
        const item = h('div', { class: 'subcard' });
        item.append(h('div', { class: 'row spread wrap' }, h('strong', { class: 'small', text: t.title }), t.requiresConfirmation ? badge('record measured test', 'warn') : badge('read-only', 'info')));
        item.append(h('div', { class: 'small soft mt4', text: t.how }));
        item.append(kv([['OBD request', t.obdRequest || '—'], ['Expected', t.expected || '—'], ['Source', t.source || '—']]));
        list.append(item);
      }
      testsCard.append(list);
    }
    wrap.append(testsCard);
    const evCard = h('div', { class: 'card' }, h('h3', { text: 'Evidence index' }));
    if (!local.evidenceIndex || !local.evidenceIndex.length) {
      evCard.append(h('div', { class: 'small muted', text: 'No evidence index.' }));
    } else {
      const table = h('table', { class: 'data' });
      const thead = h('thead');
      const headRow = h('tr');
      for (const label of ['Evidence id', 'Type', 'Summary', 'When']) headRow.append(h('th', { scope: 'col', text: label }));
      thead.append(headRow);
      const tbody = h('tbody');
      for (const e of local.evidenceIndex) {
        const row = h('tr');
        row.append(h('td', { class: 'mono', text: e.id }), h('td', { text: e.type }), h('td', { text: e.summary }), h('td', { class: 'small muted', text: formatTime(e.at) }));
        tbody.append(row);
      }
      table.append(thead, tbody);
      evCard.append(h('div', { class: 'table-wrap' }, table));
    }
    wrap.append(evCard);
    return wrap;
  }

  function renderKnowledgeOnline(k) {
    if (!k || k.status === 'not_run') return h('div', { class: 'small muted', text: 'Online technical sources have not been requested in this session.' });
    if (k.status === 'loading') return h('div', { class: 'alert info', text: 'Retrieving online technical sources…' });
    if (k.status === 'error') return h('div', { class: 'alert err' }, h('strong', { text: 'Online retrieval error: ' }), k.error ? k.error.message : 'unknown error');
    return h('div', {},
      h('div', { class: 'row wrap mb8' }, badge('Retrieved ' + formatTime(k.retrievedAt), k.sources.length ? 'ok' : 'warn'), badge(k.sources.length + ' source(s)'), ...(k.providers || []).map((p) => badge(p.id + ': ' + p.status, p.status === 'ok' ? 'ok' : p.status === 'error' ? 'err' : ''))),
      k.sources.length ? h('div', {}, ...k.sources.map((s) => h('div', { class: 'subcard' },
        h('div', { class: 'row spread wrap start' }, h('a', { href: s.url || '#', target: '_blank', rel: 'noopener noreferrer', class: 'small strong', text: s.title || s.id || 'source' }), badge(s.provider || 'online source', 'info')),
        h('div', { class: 'small muted mt4', text: 'Retrieved ' + formatTime(s.retrievedAt) + (s.licence ? ' · ' + s.licence : '') }),
        s.snippet ? h('div', { class: 'small soft mt4', text: s.snippet }) : null
      ))) : h('div', { class: 'alert warn', text: 'No online source was returned. The product does not invent a source; you can retry when the network is available.' }),
      k.warnings && k.warnings.length ? h('div', { class: 'alert warn mt8' }, ...k.warnings.map((w) => h('div', { text: w }))) : null,
      k.query ? h('div', { class: 'small muted mt8', text: 'Query: ' + k.query }) : null
    );
  }

  function renderAiAnalysis(ai) {
    if (!ai || !ai.analysis) return null;
    const a = ai.analysis;
    return h('div', { class: 'screen-body' },
      h('div', { class: 'alert info' }, h('strong', { text: 'Online AI analysis — status ' + (ai.status || 'ok') + '. ' }), 'Provider: ' + (ai.provider || 'unknown') + ' · model: ' + (ai.model || 'unknown') + ' · generated ' + formatTime(ai.generatedAt) + '. ' + (ai.note || '')),
      ai.warnings && ai.warnings.length ? h('div', { class: 'alert warn' }, ...ai.warnings.map((w) => h('div', { text: w }))) : null,
      card('Summary', h('p', { class: 'soft', text: a.summary })),
      card('Abnormalities', a.abnormalities.length ? h('div', {}, ...a.abnormalities.map((x) => h('div', { class: 'finding ' + (x.attention === 'high' ? 'high' : x.attention === 'caution' ? 'caution' : '') }, h('div', { class: 'row spread wrap' }, h('h4', { text: x.title }), badge(x.attention, x.attention === 'high' ? 'err' : x.attention === 'caution' ? 'warn' : 'info')), h('div', { class: 'small soft mt4', text: x.detail }), x.threshold ? h('div', { class: 'small muted mt4', text: x.threshold }) : null, x.evidenceIds && x.evidenceIds.length ? h('div', { class: 'mt4' }, ...x.evidenceIds.map((id) => h('span', { class: 'evidence-ref', text: id }))) : null))) : h('div', { class: 'small muted', text: 'No abnormality was reported by the online AI.' })),
      card('Ranked hypotheses', renderHypotheses(a.hypotheses, 'The online AI returned no hypotheses.')),
      card('Next tests', a.nextTests.length ? h('div', {}, ...a.nextTests.map((t) => h('div', { class: 'subcard' }, h('div', { class: 'row spread wrap' }, h('strong', { class: 'small', text: t.title }), t.requiresConfirmation ? badge('active test — confirmation required', 'warn') : badge('read-only', 'info')), h('div', { class: 'small soft mt4', text: t.how }), kv([['OBD request', t.obdRequest || '—'], ['Expected', t.expected || '—'], ['Safety', t.safety || '—'], ['Source', t.source || '—']])))) : h('div', { class: 'small muted', text: 'No next test returned.' })),
      card('Sources used by the AI', a.sourcesUsed.length ? h('div', {}, ...a.sourcesUsed.map((s) => h('div', { class: 'row spread wrap small' }, h('a', { href: s.url || '#', target: '_blank', rel: 'noopener noreferrer', text: s.title || s.id || 'source' }), badge(s.unverified ? 'AI-cited — not in retrieved sources' : (s.provider || 'retrieved'), s.unverified ? 'warn' : 'ok')))) : h('div', { class: 'small muted', text: 'No source was cited. Check the retrieved online sources above.' })),
      card('Limitations of this AI output', h('ul', { class: 'small soft' }, ...(a.limitations || []).map((l) => h('li', { text: l }))), a.knowledgeGaps && a.knowledgeGaps.length ? h('div', { class: 'mt8' }, h('strong', { class: 'small' }, 'Knowledge gaps:'), h('ul', { class: 'small soft' }, ...a.knowledgeGaps.map((g) => h('li', { text: g })))) : null)
    );
  }

  function renderAi() {
    const st = session.state;
    const local = st.localAnalysis;
    const ai = st.ai;
    const aiStatusTone = ai.status === 'ok' ? 'ok' : ai.status === 'loading' ? 'info' : ai.status === 'rate_limited' || ai.status === 'key_missing' ? 'warn' : 'err';
    const aiStatusText = ai.status === 'ok'
      ? 'Generated ' + formatTime(ai.generatedAt) + ' · ' + (ai.provider || '') + (ai.model ? ' / ' + ai.model : '')
      : (ai.error ? (ai.error.code + ': ' + ai.error.message) : (ai.note || 'No online AI result yet.'));
    const aiStatusNode = ai.status === 'not_run' ? null : h('div', { class: 'alert ' + aiStatusTone + ' mt12' },
      h('strong', { text: 'Online AI status: ' + ai.status + '. ' }), aiStatusText);
    return [
      card('Analysis controls',
        h('p', { class: 'small muted', text: 'The online AI receives only the evidence from this session. It is not a stored vehicle database. Local triage is rule-based and is labelled separately; it is not the online model.' }),
        st.transport && st.transport.isSimulator ? h('div', { class: 'alert warn mt8' }, 'This is a simulator session. AI output is about simulator data, not a real vehicle and not hardware validation.') : null,
        st.server.status !== 'ok' ? h('div', { class: 'alert err mt8' }, 'The product server is not reachable from this page. Online AI and online retrieval need the Node server (Docker / Run). ' + (st.server.note || '')) : null,
        h('div', { class: 'row wrap mt12' },
          h('button', { type: 'button', class: 'btn primary', disabled: Boolean(ui.busy), onclick: () => runAction('Running online AI analysis', () => session.analyzeOnline()) }, 'Analyse with online AI'),
          h('button', { type: 'button', class: 'btn', disabled: Boolean(ui.busy), onclick: () => runAction('Retrieving online sources', () => session.retrieveKnowledgeOnline()) }, 'Retrieve online technical sources'),
          h('button', { type: 'button', class: 'btn', disabled: Boolean(ui.busy), onclick: () => runAction('Running local triage', () => session.ensureLocalAnalysis()) }, 'Run local rule-based triage'),
          h('button', { type: 'button', class: 'btn ghost', onclick: openSettings }, 'Online AI settings')
        ),
        aiStatusNode,
        st.ai.error && st.ai.error.code === 'AI_KEY_MISSING' ? h('div', { class: 'alert warn mt8' }, 'The selected keyed provider reported AI_KEY_MISSING. Enter a key in Settings, set AI_API_KEY on the server, or choose the real keyless Pollinations Classic provider. Nothing is invented while the key is missing.') : null,
        st.ai.error && st.ai.error.code === 'AI_RATE_LIMITED' ? h('div', { class: 'alert warn mt8' }, 'The keyless Pollinations Classic provider is rate-limited (one free request at a time, about 45 s apart). ' + (st.ai.error.detail && st.ai.error.detail.retryAfterSeconds ? 'Retry after about ' + st.ai.error.detail.retryAfterSeconds + ' s, ' : 'Wait for the next free slot, ') + 'or enter a provider key in Settings. No AI result is invented.') : null,
        st.ai.error && !['AI_KEY_MISSING', 'AI_RATE_LIMITED'].includes(st.ai.error.code) && ai.status === 'error' ? h('div', { class: 'alert err mt8', text: ai.error.message }) : null,
        h('div', { class: 'small muted mt8', text: 'The keyless provider is free and best effort (about 100 replies a day per IP). A hypothesis marked “Confirmed by user test” is confirmed only by a measured value and service limit recorded on the Recheck page. The AI itself cannot set confirmed=true without that evidence.' })
      ),
      card('Online technical sources (retrieved)', renderKnowledgeOnline(st.knowledge)),
      st.referenceError ? h('div', { class: 'alert err' }, h('strong', { text: 'Generic reference error: ' }), st.referenceError.message, ' ', h('button', { type: 'button', class: 'btn small', onclick: () => runAction('Reloading generic references', () => session.loadReferenceData({ force: true })) }, 'Retry')) : null,
      ai && ai.analysis ? renderAiAnalysis(ai) : card('Online AI analysis', emptyState('No online AI analysis yet', ai.status === 'rate_limited' ? 'The keyless Pollinations Classic provider is rate-limited right now. Wait for the next free slot, or enter a provider key in Settings. The local triage below still runs on observed evidence.' : ai.status === 'key_missing' ? 'The selected keyed provider has no AI key. Choose the keyless provider in Settings or enter a key. The local triage below still runs on observed evidence.' : 'Press “Analyse with online AI”. The real provider result will be labelled with provider, model and time.')),
      card('Local rule-based triage (separate from online AI)', renderLocalAnalysis(local))
    ];
  }

  // --- Root cause ----------------------------------------------------------
  function renderRootCause() {
    const st = session.state;
    const local = st.localAnalysis;
    const ai = st.ai && st.ai.analysis ? st.ai.analysis : null;
    if (!local && !ai) return [emptyState('No root cause evidence yet', 'Connect an adapter, read the ECU, and run local triage or online AI. No cause is claimed without evidence.')];
    const root = (ai && ai.summary) ? { summary: ai.summary, hypotheses: ai.hypotheses, confirmed: (ai.hypotheses || []).some((h) => h.confirmed) } : (local ? { summary: local.rootCause.summary, hypotheses: local.hypotheses, confirmed: local.rootCause.confirmed } : null);
    return [
      h('div', { class: 'alert ' + (root.confirmed ? 'ok' : 'warn') }, h('strong', { text: root.confirmed ? 'A cause is confirmed by a user-recorded measured test. ' : 'Root cause status: possible cause — not confirmed. ' }), root.summary),
      card('Leading possible causes', renderHypotheses(root.hypotheses ? (root.hypotheses || []).slice(0, 8) : [], 'No hypothesis.')),
      card('Evidence behind the analysis', local ? kv([['DTCs in answered modes', local.summary.activeDtcCodes.length ? local.summary.activeDtcCodes.join(', ') : 'none'], ['Stored / pending / permanent', local.summary.activeCounts.stored + ' / ' + local.summary.activeCounts.pending + ' / ' + local.summary.activeCounts.permanent], ['Live samples analysed', String(local.summary.liveSampleCount)], ['Produced by', 'Local triage + ' + (ai ? 'online AI' : 'no online AI result')]]) : h('div', { class: 'small muted', text: 'No local evidence summary.' })),
      card('Open gaps before confirmation', local && local.knowledgeGaps.length ? h('ul', { class: 'small soft' }, ...local.knowledgeGaps.map((g) => h('li', { text: g }))) : h('div', { class: 'small muted', text: 'No gaps listed.' })),
      h('div', { class: 'row wrap' }, h('button', { type: 'button', class: 'btn', onclick: () => navigate('repair') }, 'Open repair guide'), h('button', { type: 'button', class: 'btn', onclick: () => navigate('recheck') }, 'Open recheck & confirmation'), h('button', { type: 'button', class: 'btn ghost', onclick: () => navigate('ai') }, 'Open AI analysis'))
    ];
  }

  // --- Visual --------------------------------------------------------------
  function renderVisual() {
    const st = session.state;
    const assets = session.getAssets ? session.getAssets() : null;
    if (!assets) {
      if (ui.assetsLoading) return [emptyState('Loading the generic visual asset index', 'The stored asset index is being read. This is a visual reference index, not a vehicle profile.')];
      return [h('div', { class: 'alert err' }, h('strong', { text: 'Generic visual assets are not loaded. ' }), st.referenceError ? st.referenceError.message : 'The asset index could not be read.', ' ', h('button', { type: 'button', class: 'btn small', onclick: () => { session.loadAssetData().then(render).catch(() => render()); } }, 'Retry'))];
    }
    let knowledge = session.getKnowledge();
    const componentOptions = [];
    if (knowledge && st.dtcs) {
      for (const mode of ['stored', 'pending', 'permanent']) {
        const m = st.dtcs[mode];
        if (!m || !Array.isArray(m.codes)) continue;
        for (const code of m.codes) {
          const rec = knowledge.byCode.get(code);
          for (const comp of (rec && rec.related_components) || []) {
            componentOptions.push({ code, name: comp.name, category: comp.component_category, exampleIds: comp.example_asset_ids || [] });
          }
        }
      }
    }
    const uniqueOptions = [...new Map(componentOptions.map((o) => [o.code + '|' + o.name, o])).values()];
    let selected = uniqueOptions.find((o) => ui.selectedDtcCode === o.code + '|' + o.name);
    if (!selected && uniqueOptions.length) {
      selected = ui.selectedDtcCode && uniqueOptions.find((o) => o.code === ui.selectedDtcCode);
      if (!selected) selected = uniqueOptions[0];
    }
    let matches;
    if (selected) matches = findAssetsForComponent(assets, selected.name, selected.category, selected.exampleIds);
    else matches = assets.acquired.filter((a) => a.category === ui.genericCategory).slice(0, 12);
    if (selected && !matches.length) matches = assets.acquired.filter((a) => a.category === selected.category).slice(0, 12);
    if (!selected && !matches.length) matches = assets.acquired.slice(0, 12);
    if (!ui.selectedAssetId || !matches.some((a) => a.asset_id === ui.selectedAssetId)) ui.selectedAssetId = matches[0] ? matches[0].asset_id : null;
    const selectedAsset = matches.find((a) => a.asset_id === ui.selectedAssetId) || null;
    const preview = assetPreviewUrl(selectedAsset);
    const raw = assetRawUrl(selectedAsset);
    const viewer = h('div', { class: 'viewer-box' });
    if (selectedAsset) {
      if (ui.modelViewerState === 'ready' && raw) {
        const mv = document.createElement('model-viewer');
        mv.setAttribute('src', raw);
        if (preview) mv.setAttribute('poster', preview);
        mv.setAttribute('alt', 'Generic stored 3D component: ' + (selectedAsset.name || selectedAsset.asset_id));
        mv.setAttribute('camera-controls', '');
        mv.setAttribute('touch-action', 'pan-y');
        mv.setAttribute('shadow-intensity', '0.6');
        mv.setAttribute('exposure', '1.1');
        mv.setAttribute('loading', 'lazy');
        mv.setAttribute('reveal', 'auto');
        mv.setAttribute('style', 'width:100%;height:420px');
        viewer.append(mv);
      } else if (preview) {
        viewer.append(h('img', { class: 'preview-fallback', src: preview, alt: 'Preview of ' + (selectedAsset.name || selectedAsset.asset_id), loading: 'lazy' }));
      } else viewer.append(emptyState('No preview image stored', 'The GLB can still be loaded in the 3D viewer when the model-viewer library is available.'));
      const viewerNoteText = ui.modelViewerState === 'ready'
        ? '3D model from a stored asset · Visual reference only — not a fitment, wiring or physical fault-location claim.'
        : ui.modelViewerState === 'loading'
          ? 'Loading the 3D viewer library…'
          : ui.modelViewerState === 'failed'
            ? '3D viewer library unavailable — preview image shown. Visual reference only.'
            : 'Visual reference only — not a fitment, wiring or physical fault-location claim.';
      viewer.append(h('div', { class: 'viewer-note', text: viewerNoteText }));
    } else viewer.append(emptyState('No stored visual asset for this selection', 'No asset is shown rather than a placeholder model.'));
    const selectControls = h('div', { class: 'screen-body' },
      uniqueOptions.length ? subcard('Components named by the current DTC evidence', h('div', { class: 'pill-list' }, ...uniqueOptions.map((o) => h('button', { type: 'button', class: 'btn small' + (selected && selected.code + '|' + selected.name === o.code + '|' + o.name ? ' primary' : ''), onclick: () => { ui.selectedDtcCode = o.code + '|' + o.name; ui.selectedAssetId = null; render(); } }, o.code + ' · ' + o.name)))) : subcard('No DTC-named component', h('div', { class: 'small muted', text: 'Connect and read a DTC, or browse the generic category below. No fault location is claimed.' })),
      subcard('Browse generic component category', h('select', { class: 'input', 'aria-label': 'Generic component category', onchange: (ev) => { ui.genericCategory = ev.target.value; ui.selectedDtcCode = null; ui.selectedAssetId = null; render(); } }, ...['Engine_Components', 'Transmission_Components', 'Braking_Components', 'Suspension_Components', 'Fuel_System', 'Cooling_System', 'Electrical_Components', 'Sensors_And_Electronics', 'Complete_Vehicles'].map((c) => h('option', { value: c, text: c.replace(/_/g, ' '), selected: ui.genericCategory === c }))))
    );
    return [
      h('div', { class: 'alert warn' }, 'Visual reference only — not a fitment or wiring claim. The model is a stored generic asset; it is not a scan of this vehicle and does not prove the physical location of a fault.'),
      h('div', { class: 'visual-layout' },
        h('div', { class: 'grid' },
          card('3D model viewer', viewer, raw ? h('div', { class: 'small muted mt8', text: 'Asset: ' + (selectedAsset.name || selectedAsset.asset_id) + ' · licence ' + (selectedAsset.licence || 'recorded in the asset index') + ' · accuracy class ' + (selectedAsset.accuracy_class || '—') + ' · compatibility state ' + (selectedAsset.compatibility_state || '—') }) : null, selectedAsset && selectedAsset._reason ? h('div', { class: 'small muted mt4', text: 'Why shown: ' + selectedAsset._reason }) : null),
          h('div', { class: 'card' },
            h('h3', { text: 'Stored generic asset list' }),
            matches.length ? h('div', { class: 'asset-list' }, ...matches.map((a) => h('button', { type: 'button', class: 'item-btn', 'aria-current': a.asset_id === ui.selectedAssetId ? 'true' : 'false', onclick: () => { ui.selectedAssetId = a.asset_id; render(); } }, a.preview_path ? h('img', { src: assetPreviewUrl(a), alt: '', loading: 'lazy' }) : h('span', { class: 'badge' }, 'no preview'), h('span', { class: 'item-text' }, h('strong', { text: a.name || a.asset_id }), h('span', { text: (a.category || '') + ' · ' + (a.licence || 'licence not recorded') + ' · class ' + (a.accuracy_class || '—') }), h('span', { text: a._reason || '' }))))) : emptyState('No stored asset matches', 'No placeholder model is shown. Try another category or read the ECU first.')
          )
        ),
        h('div', { class: 'grid' }, selectControls)
      ),
      card('Evidence boundary', h('p', { class: 'small soft', text: 'The 3D view is a visual aid from the repository asset library. It is not a mechanical relationship, a wiring diagram, an OEM part number or a physical location claim for this vehicle. A DTC names a system and possible components; it does not point to a location in a generic model.' }))
    ];
  }

  // --- Repair --------------------------------------------------------------
  function renderRepair() {
    const st = session.state;
    const ai = st.ai && st.ai.analysis ? st.ai.analysis : null;
    const local = st.localAnalysis;
    const plans = ai && ai.repairPlan && ai.repairPlan.length ? ai.repairPlan : (local ? local.repairPlan : []);
    const tests = ai && ai.nextTests && ai.nextTests.length ? ai.nextTests : (local ? local.nextTests : []);
    if (!plans.length && !tests.length) return [emptyState('No repair guidance yet', 'Connect an adapter and read the ECU so the generic knowledge base or the online AI can suggest a test and repair path. No repair is confirmed by this page.')];
    return [
      h('div', { class: 'alert warn' }, 'Generic repair guidance only. Verify against the OEM service information for this vehicle. Clearing a code is not a repair; a repair is confirmed only by a recorded measured test and a post-repair recheck.'),
      st.transport && st.transport.isSimulator ? h('div', { class: 'alert info' }, 'This is a simulator session. The guidance is about simulator data and is not a real-vehicle repair recommendation.') : null,
      ...plans.map((p) => card(p.title || 'Repair guidance',
        h('div', { class: 'row wrap mb8' }, badge(p.source || 'guidance', 'info'), badge('Driving risk: ' + (p.drivingRisk || 'unknown'), p.drivingRisk === 'high' ? 'err' : p.drivingRisk === 'medium' ? 'warn' : ''), p.requiresConfirmation ? badge('confirm with measured test', 'warn') : null),
        kv([
          ['Component', p.component || 'not named'],
          ['ECU evidence', (p.evidence || []).length ? (p.evidence || []).join(', ') : '—'],
          ['Confirming test', p.confirmingTest || '—'],
          ['Tools / skills', (p.toolsSkills || []).join('; ') || '—'],
          ['Repair method', p.repairMethod || (p.steps || []).join(' ') || '—'],
          ['Driving risk', (p.drivingRisk || 'unknown') + (p.drivingRiskReason ? ' — ' + p.drivingRiskReason : '')],
          ['Expected result', p.expectedResult || '—'],
        ]),
        p.steps && p.steps.length ? h('ol', { class: 'small soft mt8' }, ...p.steps.map((step) => h('li', { text: step }))) : null
      )),
      card('Tests that can confirm or reject a cause', tests.length ? h('div', {}, ...tests.map((t) => h('div', { class: 'subcard' }, h('div', { class: 'row spread wrap' }, h('strong', { class: 'small', text: t.title }), t.requiresConfirmation ? badge('active — confirm before doing', 'warn') : badge('read-only', 'info')), h('div', { class: 'small soft mt4', text: t.how }), kv([['OBD request', t.obdRequest || '—'], ['Expected', t.expected || '—'], ['Safety', t.safety || '—']])))) : h('div', { class: 'small muted', text: 'No test listed.' })),
      h('div', { class: 'row wrap' }, h('button', { type: 'button', class: 'btn', onclick: () => navigate('commands') }, 'Open OBD commands'), h('button', { type: 'button', class: 'btn', onclick: () => navigate('recheck') }, 'Record a confirmation test / recheck'), h('button', { type: 'button', class: 'btn ghost', onclick: () => navigate('ai') }, 'Back to AI analysis'))
    ];
  }

  // --- Commands ------------------------------------------------------------
  function modeStatus(mode) {
    const st = session.state;
    if (mode === '03') return st.dtcs && st.dtcs.stored ? st.dtcs.stored.status : 'not read';
    if (mode === '07') return st.dtcs && st.dtcs.pending ? st.dtcs.pending.status : 'not read';
    if (mode === '0A') return st.dtcs && st.dtcs.permanent ? st.dtcs.permanent.status : 'not read';
    if (mode === '02') return st.freezeFrames && st.freezeFrames.frames && st.freezeFrames.frames.length ? 'read' : 'no frame / not read';
    if (mode === '09') return st.vehicle ? 'read from ECU' : 'not read';
    return '—';
  }

  function renderCommands() {
    const st = session.state;
    const connected = st.status === 'connected';
    const guard = clearGuard({ connected, voltage: st.voltage, storedCodes: st.dtcs && st.dtcs.stored ? st.dtcs.stored.codes : [], pendingCodes: st.dtcs && st.dtcs.pending ? st.dtcs.pending.codes : [], confirmed: true });
    const log = (session.elmLog || []).slice(-60).reverse();
    return [
      card('Allowed commands and capability boundaries',
        h('div', { class: 'alert info' }, 'The product issues read requests only, plus Mode 04 clear after explicit typed confirmation and the 12.0 V guard. No actuator test, Mode 08, coding or ECU programming command is sent.'),
        h('div', { class: 'table-wrap' }, h('table', { class: 'data' },
          h('thead', {}, h('tr', {}, ...['Command', 'Purpose', 'State in this session', 'Guard / limits'].map((t) => h('th', { scope: 'col', text: t })))),
          h('tbody', {},
            ...[
              ['Mode 01 · 01xx', 'Live PID read', (st.supportedPids || []).length ? st.supportedPids.length + ' PIDs listed by ECU' : 'not requested / no bitmap', 'Only supported PIDs are polled; NO DATA is kept as no data, never 0.'],
              ['Mode 02 · 02xx', 'Freeze frame', modeStatus('02'), 'Read-only; a NO DATA frame is not a fault and is not a confirmed code.'],
              ['Mode 03 · 03', 'Stored DTCs', modeStatus('03'), 'Stored is an ECU status, not a confirmed component failure.'],
              ['Mode 07 · 07', 'Pending DTCs', modeStatus('07'), 'NO DATA means unsupported or no pending; the app says it cannot distinguish them.'],
              ['Mode 0A · 0A', 'Permanent DTCs', modeStatus('0A'), 'Permanent may remain after a clear until the ECU confirms the repair.'],
              ['Mode 09 · 0902/04/06/0A', 'VIN / CALID / CVN / ECU name', modeStatus('09'), 'Read-only identity; no VIN is guessed or decoded by the app.'],
              ['Mode 04 · 04', 'Clear DTCs & reset monitors', st.lastClear ? 'last sent ' + formatTime(st.lastClear.at) : 'not sent', 'Requires connected, voltage >= 12.0 V, stored/pending codes present, typed CLEAR. Not a repair.'],
              ['UDS read-only 22 F190', 'Optional VIN by UDS', 'codec ready; not probed in this session', 'Optional read-only UDS probe requires adapter/vehicle confirmation; no flashing or actuator command.'],
            ].map((row) => h('tr', {}, ...row.map((cell) => h('td', { text: cell }))))
          )
        ))
      ),
      card('Run read / guarded actions',
        h('div', { class: 'row wrap' },
          h('button', { type: 'button', class: 'btn', disabled: !connected || Boolean(ui.busy), onclick: () => runAction('Refreshing DTCs and freeze frames', () => session.readDtcsNow()) }, 'Read DTCs + freeze frames now'),
          h('button', { type: 'button', class: 'btn', disabled: !connected || Boolean(ui.busy), onclick: () => runAction('Reading live PIDs now', () => session.pollOnce()) }, 'Read live PIDs now'),
          h('button', { type: 'button', class: 'btn', disabled: !connected || Boolean(ui.busy), onclick: () => runAction('Retrieving online sources', () => session.retrieveKnowledgeOnline()) }, 'Retrieve online knowledge'),
          h('button', { type: 'button', class: 'btn danger', disabled: !connected || Boolean(ui.busy), onclick: openClearModal }, 'Clear DTCs (Mode 04)…'),
          h('button', { type: 'button', class: 'btn ghost', onclick: () => { session.pollOnce(); render(); } }, 'Refresh screen')
        ),
        h('div', { class: 'small mt12' }, guard.allowed ? badge('Clear guard: ready once CLEAR is typed', 'ok') : badge('Clear guard: blocked — ' + guard.reasons[0], 'warn')),
        guard.reasons.length ? h('ul', { class: 'small muted mt4' }, ...guard.reasons.map((r) => h('li', { text: r }))) : null,
        h('div', { class: 'small muted mt4' }, 'Battery voltage: ' + (st.voltage == null ? 'not read' : st.voltage.toFixed(2) + ' V') + ' · minimum ' + guard.minVoltage + ' V.'),
        st.lastClear ? h('div', { class: 'alert ' + (st.lastClear.repaired ? 'ok' : 'warn') + ' mt8' }, h('strong', { text: 'Last Mode 04: ' }), st.lastClear.message || 'acknowledged', ' Pre-clear codes: ' + ((st.lastClear.pre.storedCodes || []).concat(st.lastClear.pre.pendingCodes || []).join(', ') || 'none') + '. Post-clear stored: ' + ((st.lastClear.post.storedCodes || []).join(', ') || 'none') + '. Not marked repaired.') : null
      ),
      card('Adapter command log — raw request and answer',
        log.length ? h('div', { class: 'log-list' }, ...log.map((e) => h('div', { class: 'log-line' }, h('span', { class: 'log-time', text: formatTime(e.at) }), (e.command || '') + ' → ' + (e.status || '') + (e.error ? ' (' + e.error + ')' : '') + (e.raw ? ' · ' + String(e.raw).replace(/\s+/g, ' ').slice(0, 220) : '')))) : h('div', { class: 'small muted', text: 'No command has been sent in this session yet.' })
      )
    ];
  }

  // --- Recheck -------------------------------------------------------------
  function renderRecheck() {
    const st = session.state;
    const connected = st.status === 'connected';
    const rechecks = st.rechecks || [];
    const confirmations = st.confirmations || [];
    const title = h('input', { class: 'input', type: 'text', placeholder: 'e.g. Compression test, coil swap, smoke test' });
    const code = h('input', { class: 'input mono', type: 'text', placeholder: 'P0300 (optional)', maxlength: '5' });
    const value = h('input', { class: 'input', type: 'number', step: 'any', placeholder: 'Measured value' });
    const unit = h('input', { class: 'input', type: 'text', placeholder: 'Unit (kPa, bar, Ω, °C…)' });
    const limit = h('input', { class: 'input', type: 'text', placeholder: 'Service limit / reference range' });
    const confirms = h('input', { type: 'checkbox' });
    const note = h('textarea', { class: 'input', placeholder: 'What was tested, how and with what reference? The app records your entry; it did not measure it.' });
    const form = card('Record a user confirmation test',
      h('div', { class: 'alert info' }, 'This is the ONLY way a cause becomes confirmed. Enter a measured value and the service limit it was compared with. The app records this as “user-recorded”, not as its own measurement.'),
      h('div', { class: 'grid two' },
        h('div', { class: 'field' }, h('label', { text: 'Test title' }), title),
        h('div', { class: 'field' }, h('label', { text: 'Related DTC (optional)' }), code),
        h('div', { class: 'field' }, h('label', { text: 'Measured value' }), value),
        h('div', { class: 'field' }, h('label', { text: 'Unit' }), unit),
        h('div', { class: 'field' }, h('label', { text: 'Service limit / reference range' }), limit)
      ),
      h('div', { class: 'field' }, h('label', { text: 'Note' }), note),
      h('div', { class: 'check mt8' }, confirms, h('label', { text: 'This measured test confirms the hypothesis (I compared the value with the stated service limit).' })),
      h('div', { class: 'row wrap mt12' }, h('button', { type: 'button', class: 'btn primary', onclick: () => {
        try {
          const rec = session.recordConfirmation({ testTitle: title.value, dtcCode: code.value, value: value.value, unit: unit.value, serviceLimit: limit.value, confirmsFault: confirms.checked, note: note.value });
          toast('Confirmation recorded as user-recorded test.', 'ok');
          render();
          return rec;
        } catch (err) { toast(err && err.message ? err.message : String(err), 'err'); return null; }
      } }, 'Record confirmation test'))
    );
    return [
      h('div', { class: 'alert warn' }, 'Clearing a DTC is not a repair. A post-repair recheck reads the ECU again and compares it with the baseline recorded at connection. It never marks the vehicle repaired by itself; a repair is confirmed only by a user-recorded measured test with a service limit.'),
      card('Post-repair ECU recheck',
        h('div', { class: 'row wrap' },
          h('button', { type: 'button', class: 'btn primary', disabled: !connected || Boolean(ui.busy), onclick: () => runAction('Running post-repair recheck', () => session.recheck()) }, 'Run post-repair recheck now'),
          h('button', { type: 'button', class: 'btn', disabled: !connected || Boolean(ui.busy), onclick: () => runAction('Reading DTCs now', () => session.readDtcsNow()) }, 'Read DTCs now'),
          st.lastClear ? badge('Last clear ' + formatTime(st.lastClear.at) + ' — not a repair', 'warn') : null
        ),
        st.baseline ? h('div', { class: 'small muted mt8', text: 'Baseline recorded at ' + formatTime(st.baseline.at) + ' · stored ' + ((st.baseline.storedCodes || []).join(', ') || 'none') }) : h('div', { class: 'small muted mt8', text: 'No baseline yet; it is recorded when the session connects and reads the ECU.' })
      ),
      rechecks.length ? h('div', { class: 'grid' }, ...rechecks.slice().reverse().map((r) => card('Recheck ' + formatTime(r.at),
        h('div', { class: 'row wrap' }, badge('Stored returned: ' + (r.returnedCodes.length ? r.returnedCodes.join(', ') : 'none'), r.storedReturned ? 'warn' : 'ok'), badge('New codes: ' + (r.newCodes.length ? r.newCodes.join(', ') : 'none'), r.newCodes.length ? 'err' : ''), badge('Not returned: ' + (r.notReturnedCodes.length ? r.notReturnedCodes.join(', ') : 'none'), 'info')),
        kv([['Before stored', (r.before.storedCodes || []).join(', ') || 'none'], ['Before pending', (r.before.pendingCodes || []).join(', ') || 'none'], ['Before permanent', (r.before.permanentCodes || []).join(', ') || 'none'], ['After stored', (r.after.storedCodes || []).join(', ') || 'none'], ['After pending', (r.after.pendingCodes || []).join(', ') || 'none'], ['After permanent', (r.after.permanentCodes || []).join(', ') || 'none'], ['Repair claimed by recheck', 'no — read only']]),
        h('div', { class: 'small muted mt8', text: r.notePolicy })
      ))) : emptyState('No recheck recorded', 'Run a recheck after the repair or clear. The baseline is the ECU read from when the session connected.'),
      form,
      card('User-recorded confirmations', confirmations.length ? h('div', {}, ...confirmations.slice().reverse().map((c) => h('div', { class: 'subcard' }, h('div', { class: 'row spread wrap' }, h('strong', { class: 'small', text: c.testTitle }), badge(c.confirmsFault ? 'Confirms hypothesis' : 'Does not confirm fault', c.confirmsFault ? 'ok' : 'info')), kv([['Measured', c.value + ' ' + (c.unit || '')], ['Service limit', c.serviceLimit], ['Related DTC', c.dtcCode || '—'], ['Recorded', formatTime(c.at) + ' · ' + c.source], ['Note', c.note || '—']])))) : emptyState('No user-recorded test yet', 'A cause is possible until you record a measured value and service limit here.'))
    ];
  }

  // --- Report --------------------------------------------------------------
  function exportReport() {
    const saved = ui.savedView && ui.savedView.report ? ui.savedView.report : null;
    const report = saved || session.buildReport();
    return { report, saved: Boolean(saved) };
  }

  function download(filename, text, mime) {
    const blob = new Blob([text], { type: mime });
    const url = URL.createObjectURL(blob);
    const a = h('a', { href: url, download: filename });
    document.body.append(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 2000);
  }

  function renderReport() {
    const st = session.state;
    const saved = ui.savedView && ui.savedView.report ? ui.savedView.report : null;
    const report = saved || session.buildReport();
    const hw = report.hardwareValidation || {};
    const savedList = session.listSavedSessions();
    const liveRows = Object.values(report.liveData || {}).filter((s) => s.samples > 0);
    const liveCard = h('div', { class: 'card' }, h('h3', { text: 'Live data summary' }));
    if (!liveRows.length) {
      liveCard.append(h('div', { class: 'small muted', text: 'No live PID samples in this session.' }));
    } else {
      const table = h('table', { class: 'data' });
      const thead = h('thead');
      const headRow = h('tr');
      for (const label of ['PID', 'Sensor', 'Latest', 'Samples', 'Range', 'State']) headRow.append(h('th', { scope: 'col', text: label }));
      thead.append(headRow);
      const tbody = h('tbody');
      for (const s of liveRows) {
        const row = h('tr');
        row.append(h('td', { class: 'mono', text: s.pid }), h('td', { text: s.name }), h('td', { text: s.latest + (s.unit ? ' ' + s.unit : '') }), h('td', { text: String(s.samples) }), h('td', { text: s.min + '–' + s.max }), h('td', {}, badge(s.stale ? 'stale' : 'fresh', s.stale ? 'warn' : 'ok')));
        tbody.append(row);
      }
      table.append(thead, tbody);
      liveCard.append(h('div', { class: 'table-wrap' }, table));
    }
    const controls = h('div', { class: 'row wrap no-print' },
      saved ? h('button', { type: 'button', class: 'btn', onclick: () => { ui.savedView = null; render(); } }, 'Back to current report') : null,
      h('button', { type: 'button', class: 'btn primary', onclick: () => { const { report: r } = exportReport(); download('obd-session-' + (r.session && r.session.id ? r.session.id : 'report') + '.json', JSON.stringify(r, null, 2) + '\n', 'application/json'); toast('JSON report downloaded.', 'ok'); } }, 'Download JSON'),
      h('button', { type: 'button', class: 'btn', onclick: () => { const { report: r } = exportReport(); download('obd-session-' + (r.session && r.session.id ? r.session.id : 'report') + '.md', reportToMarkdown(r), 'text/markdown'); toast('Markdown report downloaded.', 'ok'); } }, 'Download Markdown'),
      h('button', { type: 'button', class: 'btn', onclick: () => window.print() }, 'Print / Save PDF'),
      h('button', { type: 'button', class: 'btn ghost', onclick: async () => { try { await navigator.clipboard.writeText(reportToMarkdown(exportReport().report)); toast('Report Markdown copied.', 'ok'); } catch (err) { toast('Clipboard is unavailable in this browser.', 'err'); } } }, 'Copy Markdown'),
      !saved ? h('button', { type: 'button', class: 'btn', disabled: !st.consent.persist, onclick: () => { try { session.saveCurrentSession({ auto: false }); toast('Session saved locally with consent.', 'ok'); render(); } catch (err) { toast(err && err.message ? err.message : String(err), 'err'); } } }, st.consent.persist ? 'Save this session locally' : 'Turn on save consent on Home first') : null
    );
    const hwTone = hw.performed ? 'ok' : hw.status === 'simulator_only' ? 'purple' : 'warn';
    return [
      saved ? h('div', { class: 'alert info no-print' }, h('strong', { text: 'Saved session snapshot. ' }), 'This is a report saved on this device at ' + formatTime(ui.savedView.savedAt) + ' with consent. It is a snapshot, not the current session.') : null,
      h('div', { class: 'screen-head' }, h('div', {}, h('h2', { text: 'Session report' }), h('p', { text: 'Generated ' + formatTime(report.generatedAt) + ' from this session\'s observed evidence.' })), controls),
      h('div', { class: 'alert ' + hwTone }, h('strong', { text: 'Hardware validation: ' + (hw.performed ? 'recorded in this session' : hw.status || 'not performed') + '. ' }), hw.reason || 'A real adapter session is required; the simulator is not hardware validation.'),
      card('Session and adapter', kv([
        ['Session', report.session.id + ' · ' + report.session.status],
        ['Created', formatTime(report.session.createdAt)],
        ['Closed', report.session.closedAt ? formatTime(report.session.closedAt) : 'still open'],
        ['Transport', report.adapter ? report.adapter.label + (report.adapter.isSimulator ? ' — SIMULATOR, NOT A VEHICLE' : '') : 'not connected'],
        ['Adapter identity', report.adapter && report.adapter.adapterIdentity ? report.adapter.adapterIdentity : 'not reported'],
        ['Protocol', report.connection && report.connection.protocol ? report.connection.protocol.name + ' (raw ' + (report.connection.protocolRaw || '—') + ')' : 'not detected'],
        ['Voltage', report.connection && report.connection.voltage != null ? report.connection.voltage + ' V' : 'not read'],
        ['Ephemeral policy', report.session.ephemeralDataPolicy],
      ])),
      card('Vehicle identity and ECU identity', report.vehicleIdentity && (report.vehicleIdentity.vin || report.vehicleIdentity.calid || report.vehicleIdentity.ecuName) ? kv([
        ['VIN from ECU', report.vehicleIdentity.vin || 'not returned'],
        ['VIN source', report.vehicleIdentity.vinSource || '—'],
        ['VIN online decode', report.vehicleIdentity.vinDecoded ? 'available (see JSON report)' : 'not requested / unavailable'],
        ['CALID', report.vehicleIdentity.calid || 'not returned'],
        ['CVN', report.vehicleIdentity.cvn || 'not returned'],
        ['ECU name', report.vehicleIdentity.ecuName || 'not returned'],
      ]) : h('div', { class: 'small muted', text: 'No vehicle identity in this report. No fixed vehicle profile was loaded.' })),
      card('DTCs and freeze frames', report.dtcs ? h('div', {}, ...[['stored', 'Stored (Mode 03)'], ['pending', 'Pending (Mode 07)'], ['permanent', 'Permanent (Mode 0A)']].map(([k, label]) => {
        const m = report.dtcs[k];
        return h('div', { class: 'subcard' }, h('div', { class: 'row spread wrap' }, h('strong', { class: 'small', text: label }), badge(m ? m.status : 'not read', m && m.ok ? (m.codes && m.codes.length ? 'warn' : 'ok') : 'warn')), h('div', { class: 'small soft mt4', text: m ? ((m.codes && m.codes.length) ? m.codes.join(', ') : 'No codes in the answered response') + (m.note ? ' · ' + m.note : '') : 'Not read.' }));
      })) : h('div', { class: 'small muted', text: 'No DTC read in this session.' })),
      liveCard,
      card('Local triage and online AI', kv([
        ['Local triage', report.localTriage ? report.localTriage.rootCause.status + ' — ' + report.localTriage.summary.activeDtcCodes.length + ' active DTC(s), ' + report.localTriage.summary.anomalies + ' attention threshold(s)' : 'not run'],
        ['Online AI', report.onlineAI.status + (report.onlineAI.provider ? ' · ' + report.onlineAI.provider : '') + (report.onlineAI.model ? ' / ' + report.onlineAI.model : '')],
        ['Online AI generated', report.onlineAI.generatedAt ? formatTime(report.onlineAI.generatedAt) : 'not run'],
        ['Online sources retrieved', String(report.onlineKnowledge.sources.length)],
      ]), report.onlineAI.note ? h('div', { class: 'small muted mt8', text: report.onlineAI.note }) : null
      ),
      card('Confirmations and rechecks', h('div', { class: 'small muted', text: (report.confirmations || []).length ? (report.confirmations || []).length + ' user-recorded confirmation test(s); ' + report.confirmations.filter((c) => c.confirmsFault).length + ' confirming a cause.' : 'No user-recorded confirmation test. Causes remain possible.' }), h('div', { class: 'small muted mt4', text: (report.rechecks || []).length ? (report.rechecks || []).length + ' post-repair recheck(s) recorded.' : 'No recheck recorded.' })),
      card('Limitations and data policy', h('ul', { class: 'small soft' }, ...(report.limitations || []).map((l) => h('li', { text: l })))),
      card('Saved sessions on this device', savedList.length ? h('div', {}, ...savedList.slice().reverse().map((s) => h('div', { class: 'subcard' }, h('div', { class: 'row spread wrap' }, h('div', {}, h('strong', { class: 'small', text: s.id }), h('div', { class: 'small muted', text: 'Saved ' + formatTime(s.savedAt) + (s.auto ? ' on disconnect' : ' manually') })), h('div', { class: 'row wrap no-print' }, h('button', { type: 'button', class: 'btn small', onclick: () => { ui.savedView = s; render(); } }, 'Open'), h('button', { type: 'button', class: 'btn small danger', onclick: () => { session.deleteSavedSession(s.id); render(); } }, 'Delete')))))) : h('div', { class: 'small muted', text: 'No saved session. Saving requires explicit consent.' }))
    ];
  }

  function renderScreen() {
    const st = session.state;
    const screen = SCREENS.find((s) => s.id === ui.activeScreen) || SCREENS[0];
    switch (screen.id) {
      case 'dashboard': return renderDashboard();
      case 'home': return renderHome();
      case 'connect': return renderConnect();
      case 'vehicle': return renderVehicle();
      case 'live': return renderLive();
      case 'ai': return renderAi();
      case 'rootcause': return renderRootCause();
      case 'visual': return renderVisual();
      case 'repair': return renderRepair();
      case 'commands': return renderCommands();
      case 'recheck': return renderRecheck();
      case 'report': return renderReport();
      case 'settings': return renderSettings();
      case 'testing': return renderTesting();
      default: return renderDashboard();
    }
  }

  function render() {
    if (!root) return;
    if (!document.getElementById('view')) buildShell();
    updateShell();
    const main = document.getElementById('view');
    if (!main) return;
    const s = SCREENS.find((x) => x.id === ui.activeScreen) || SCREENS[0];
    const head = h('div', { class: 'screen-head' }, h('div', {}, h('div', { class: 'eyebrow', text: 'Screen ' + s.num + ' of ' + SCREENS.length }), h('h2', { text: s.title }), h('p', { text: s.desc })));
    const updateBanner = ui.pwa && ui.pwa.updateAvailable
      ? h('div', { class: 'alert warn no-print update-banner' }, h('strong', { text: 'A new app shell is ready. ' }), h('button', { type: 'button', class: 'btn small primary', onclick: applyShellUpdate }, 'Reload to use the update'), ' The interface updates when you reload; the current in-memory session ends and is rebuilt by the adapter/ECU on the next connect.')
      : null;
    let body;
    try { body = renderScreen(); } catch (err) {
      console.error('screen render failed', err);
      body = [h('div', { class: 'alert err' }, 'This screen could not be rendered: ' + (err && err.message ? err.message : String(err)))];
    }
    main.replaceChildren(...[head, updateBanner, ...body.flat(Infinity)].filter(Boolean));
    if (ui.drawerOpen) { buildShell(); updateShell(); }
  }

  function scheduleRender() {
    if (renderQueued) return;
    renderQueued = true;
    requestAnimationFrame(() => { renderQueued = false; render(); });
  }

  session.subscribe((state, type) => {
    if (type === 'providers') ui.providerHealth = state.providerHealth;
    if (type === 'live' && ui.activeScreen !== 'live' && ui.activeScreen !== 'dashboard') return;
    scheduleRender();
  });

  if (typeof window !== 'undefined') {
    window.addEventListener('online', () => {
      ui.networkOnline = true;
      toast('Network connection restored. Live ECU data and online AI still depend on the adapter and provider availability.', 'ok');
      scheduleRender();
    });
    window.addEventListener('offline', () => {
      ui.networkOnline = false;
      toast('Offline. The cached app shell and cached generic references are available; live ECU data, online AI and online retrieval are not.', 'err');
      scheduleRender();
    });
  }

  const initial = (() => {
    const raw = String(location.hash || '').replace(/^#\/?/, '').split('/')[0];
    return SCREENS.some((s) => s.id === raw) ? raw : 'dashboard';
  })();
  ui.activeScreen = initial;
  buildShell();
  render();
  window.addEventListener('hashchange', () => {
    const raw = String(location.hash || '').replace(/^#\/?/, '').split('/')[0];
    if (SCREENS.some((s) => s.id === raw) && raw !== ui.activeScreen) navigate(raw);
  });

  return { render, navigate, toast, openSettings, openClearModal, openSavedSessions, state: ui };
}
