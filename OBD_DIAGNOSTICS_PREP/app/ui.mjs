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

export const SCREENS = [
  { id: 'home', num: 1, title: 'Adapter Connection & Diagnostics', nav: 'Connection', desc: 'Connect an adapter, diagnose the connection/init state and read the ECU. Nothing is preloaded from a vehicle database.' },
  { id: 'vehicle', num: 2, title: 'Vehicle Identification', nav: 'Vehicle', desc: 'Vehicle and ECU identity read over Mode 09, plus an optional online NHTSA vPIC VIN decode.' },
  { id: 'live', num: 3, title: 'Live Vehicle Data', nav: 'Live Data', desc: 'Supported Mode 01 PIDs streamed from the connected ECU, with age and staleness shown; never filled in with fake values.' },
  { id: 'ai', num: 4, title: 'AI Diagnostic Analysis', nav: 'AI Analysis', desc: 'Online AI reasoning over the observed evidence, plus evidence/source details and a separately labelled local triage.' },
  { id: 'rootcause', num: 5, title: 'Recommended Next Actions', nav: 'Next Actions', desc: 'Ranked possible causes with evidence classifications, supporting/contradicting evidence, gaps and the next confirming test.' },
  { id: 'visual', num: 6, title: '3D Evidence & Component View', nav: '3D View', desc: 'Generic stored component models shown as a visual reference only — not a fitment, wiring or physical fault-location claim.' },
  { id: 'repair', num: 7, title: 'Repair Guidance', nav: 'Repair', desc: 'Repair guidance, tools, driving risk and expected post-repair result. A cause is confirmed only by a recorded measured test.' },
  { id: 'commands', num: 8, title: 'DTC Scanning & OBD Commands', nav: 'DTC Scan', desc: 'DTC scanning (Mode 03/07/0A), read-only requests and the explicit, guarded Mode 04 clear. Every command and raw answer is logged.' },
  { id: 'recheck', num: 9, title: 'Recheck & Verification', nav: 'Recheck', desc: 'Re-read the ECU after a repair or clear and record a measured confirmation test. Clearing a code is not a repair.' },
  { id: 'report', num: 10, title: 'Diagnostic Report', nav: 'Report', desc: 'Export the observed session evidence, evidence/source details, analysis and hardware-validation state.' },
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

export function mountUi(session, roots = {}) {
  const root = roots.root || document.getElementById('app');
  const modalRoot = roots.modalRoot || document.getElementById('modalRoot');
  const toastRoot = roots.toastRoot || document.getElementById('toastRoot');
  const ui = {
    session, root, modalRoot, toastRoot,
    activeScreen: 'home',
    busy: null,
    selectedAssetId: null,
    selectedDtcCode: null,
    genericCategory: 'Engine_Components',
    modelViewerState: 'idle',
    savedView: null,
    drawerOpen: false,
    serverHealth: null,
  };
  let renderQueued = false;

  function toast(message, tone = '') {
    if (!toastRoot) return;
    const node = h('div', { class: 'toast ' + tone, text: message });
    toastRoot.append(node);
    setTimeout(() => { try { node.remove(); } catch (e) { /* ignore */ } }, 5200);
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
    const provider = h('select', { class: 'input' }, ...[
      ['keyless', 'Keyless — Pollinations Classic (real, free, rate-limited)'],
      ['openai', 'OpenAI (key required)'], ['openrouter', 'OpenRouter (key required)'],
      ['groq', 'Groq (key required)'], ['custom', 'Custom (key + server allowlist)'],
    ].map(([v, t]) => h('option', { value: v, text: t })));
    provider.value = ['keyless', 'openai', 'openrouter', 'groq', 'custom'].includes(current.provider) ? current.provider : 'keyless';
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
        providerNote.textContent = 'The key is required for this provider. You can leave it empty only if AI_API_KEY is set on the product server. A key entered here overrides it for this tab only.';
        key.placeholder = 'Paste an AI provider API key';
        model.placeholder = 'gpt-4o-mini';
        base.placeholder = 'https://api.openai.com/v1';
      }
    }
    provider.addEventListener('change', syncProviderNote);
    syncProviderNote();
    const hostNote = h('div', { class: 'small muted', text: 'Allowed keyed provider hosts: api.openai.com, openrouter.ai, api.groq.com, api.together.xyz, api.deepseek.com, api.mistral.ai. A custom host needs ALLOW_CUSTOM_AI_BASE=1 on the server.' });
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
      h('button', { type: 'button', class: 'btn ghost', onclick: () => { key.value = ''; session.setAiToken({ apiKey: '', baseUrl: base.value.trim(), model: model.value.trim(), provider: provider.value }); toast('Key cleared from this tab.', 'ok'); closeModal(); } }, 'Clear key'),
      h('button', { type: 'button', class: 'btn', onclick: closeModal }, 'Cancel'),
      h('button', { type: 'button', class: 'btn primary', onclick: () => {
        const providerId = provider.value;
        const token = providerId === 'keyless'
          ? { apiKey: '', baseUrl: '', model: model.value.trim(), provider: 'keyless' }
          : { apiKey: key.value.trim(), baseUrl: base.value.trim(), model: model.value.trim(), provider: providerId };
        session.setAiToken(token);
        toast('Online AI settings saved for this tab: ' + providerId + '.', 'ok');
        closeModal();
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
    if (!SCREENS.some((s) => s.id === screen)) screen = 'home';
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
        h('div', { class: 'rail-note' }, 'No fixed vehicle database. Vehicle identity comes from the connected ECU. Saved history is local and opt-in only.')
      )
    );
    const topbar = h('header', { class: 'topbar' },
      h('button', { type: 'button', class: 'btn small ghost menu-btn', 'aria-label': 'Open navigation', onclick: () => { ui.drawerOpen = true; render(); } }, 'Menu'),
      h('div', { class: 'topbar-title', id: 'topbarTitle', text: 'Connect & Overview' }),
      h('span', { id: 'topConnection' }, connectionPill()),
      h('span', { id: 'topVehicle', class: 'top-pill vehicle-pill' }, session.state.vehicle && session.state.vehicle.vin ? 'VIN ' + maskVin(session.state.vehicle.vin) : (session.state.vehicle ? 'ECU identity read' : 'No vehicle')),
      h('button', { type: 'button', class: 'btn small ghost', onclick: openSettings, 'aria-label': 'Open online AI settings' }, 'Settings')
    );
    const main = h('main', { id: 'view', class: 'view', tabindex: '-1' });
    const mainWrap = h('div', { class: 'main-wrap' }, topbar, main);
    const mobile = h('nav', { class: 'mobile-nav', 'aria-label': 'Quick navigation' },
      ...[['home', 'Home'], ['live', 'Live'], ['ai', 'AI'], ['recheck', 'Recheck'], ['report', 'Report']].map(([id, label]) =>
        h('button', { type: 'button', 'aria-current': ui.activeScreen === id ? 'page' : null, onclick: () => navigate(id) }, label)
      ),
      h('button', { type: 'button', onclick: () => { ui.drawerOpen = true; render(); } }, 'More'),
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
    const conn = document.getElementById('topConnection');
    if (conn) conn.replaceChildren(connectionPill());
    const veh = document.getElementById('topVehicle');
    if (veh) veh.textContent = session.state.vehicle && session.state.vehicle.vin ? 'VIN ' + maskVin(session.state.vehicle.vin) : (session.state.vehicle ? 'ECU identity read' : 'No vehicle');
    document.querySelectorAll('#railNav .nav-item').forEach((btn, i) => btn.setAttribute('aria-current', SCREENS[i].id === ui.activeScreen ? 'page' : 'false'));
    document.querySelectorAll('.mobile-nav button').forEach((btn) => {
      const txt = btn.textContent.toLowerCase();
      const id = txt === 'home' ? 'home' : txt === 'live' ? 'live' : txt === 'ai' ? 'ai' : txt === 'recheck' ? 'recheck' : txt === 'report' ? 'report' : null;
      if (id) btn.setAttribute('aria-current', ui.activeScreen === id ? 'page' : 'false');
    });
  }

  // --- Home ---------------------------------------------------------------
  function renderHome() {
    const st = session.state;
    const connected = st.status === 'connected';
    const transports = discoverTransports();
    const knowledge = session.getKnowledge ? session.getKnowledge() : null;
    const browserNote = transports.filter((t) => !t.isSupported).map((t) => t.label + ' is not available in this browser').join(' · ');
    const errorAlert = st.lastError ? h('div', { class: 'alert err' }, h('strong', { text: st.lastError.code + ': ' }), st.lastError.message) : null;
    const disconnectAlert = st.lastDisconnect ? h('div', { class: 'alert ' + (st.lastDisconnect.savedWithConsent ? 'ok' : 'info') }, (st.lastDisconnect.reason || 'Disconnected') + '. ' + (st.lastDisconnect.ephemeralCleared ? 'Ephemeral vehicle and live data were cleared.' : '') + (st.lastDisconnect.savedWithConsent ? ' A snapshot was saved locally because save consent was on.' : ' Nothing was saved.')) : null;
    const reconnectNode = !connected && st.lastDisconnect && st.lastDisconnect.canReconnect
      ? h('div', { class: 'alert info' }, 'The adapter disconnected unexpectedly. ', h('button', { type: 'button', class: 'btn small primary', disabled: Boolean(ui.busy), onclick: () => runAction('Reconnecting adapter', () => session.reconnect()) }, 'Reconnect adapter'), ' A fresh ECU read rebuilds the ephemeral session; it is not restored from a stored vehicle profile.')
      : null;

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

    const transportCards = transports.map((t) => {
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
      case 'home': return renderHome();
      case 'vehicle': return renderVehicle();
      case 'live': return renderLive();
      case 'ai': return renderAi();
      case 'rootcause': return renderRootCause();
      case 'visual': return renderVisual();
      case 'repair': return renderRepair();
      case 'commands': return renderCommands();
      case 'recheck': return renderRecheck();
      case 'report': return renderReport();
      default: return renderHome();
    }
  }

  function render() {
    if (!root) return;
    if (!document.getElementById('view')) buildShell();
    updateShell();
    const main = document.getElementById('view');
    if (!main) return;
    const s = SCREENS.find((x) => x.id === ui.activeScreen) || SCREENS[0];
    const head = h('div', { class: 'screen-head' }, h('div', {}, h('div', { class: 'eyebrow', text: 'Screen ' + s.num + ' of 10' }), h('h2', { text: s.title }), h('p', { text: s.desc })));
    let body;
    try { body = renderScreen(); } catch (err) {
      console.error('screen render failed', err);
      body = [h('div', { class: 'alert err' }, 'This screen could not be rendered: ' + (err && err.message ? err.message : String(err)))];
    }
    main.replaceChildren(head, ...body.flat(Infinity).filter(Boolean));
    if (ui.drawerOpen) { buildShell(); updateShell(); }
  }

  function scheduleRender() {
    if (renderQueued) return;
    renderQueued = true;
    requestAnimationFrame(() => { renderQueued = false; render(); });
  }

  session.subscribe((state, type) => {
    if (type === 'live' && ui.activeScreen !== 'live') return;
    if (type === 'init' && ui.activeScreen !== 'home') return;
    scheduleRender();
  });

  const initial = (() => {
    const raw = String(location.hash || '').replace(/^#\/?/, '').split('/')[0];
    return SCREENS.some((s) => s.id === raw) ? raw : 'home';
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
