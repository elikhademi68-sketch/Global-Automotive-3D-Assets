// Boot the OBD-II Online AI Diagnostics product.
import { DiagnosticSession } from './core/session.mjs';
import { mountUi } from './ui.mjs';

function safeStorage() {
  try { return window.localStorage; } catch (err) { return null; }
}

const session = new DiagnosticSession({
  storage: safeStorage(),
  isHidden: () => (typeof document !== 'undefined' ? Boolean(document.hidden) : false),
});

const ui = mountUi(session);

// Read-only supporting state. The reference files are generic DTC knowledge
// and stored visual assets; they are not a vehicle profile.
session.refreshServerHealth().catch(() => {});
session.loadReferenceData().catch((err) => {
  if (ui && ui.toast) ui.toast('Generic references could not be loaded: ' + (err && err.message ? err.message : String(err)), 'err');
});

window.__obdApp = { session, ui };
