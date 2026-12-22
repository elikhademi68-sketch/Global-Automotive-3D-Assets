// Connected diagnostic session. This is the integration point for the native
// OBD communication layer, ECU identification, DTC/freeze-frame reads, live
// polling, local evidence triage, online retrieval, online AI analysis and
// the post-repair recheck. Ephemeral vehicle data is cleared on disconnect.

import { Elm327Client, Elm327Error } from './elm327.mjs';
import { createTransport, TransportError } from './transports.mjs';
import {
  clearDtcsWithConfirm, clearGuard, identifyFromEcu, readAllDtcs, readDtcMode,
  readLiveBatch, readPid, readStoredFreezeFrames, readSupportedPids, MIN_CLEAR_VOLTAGE,
} from './obd2.mjs';
import { DEFAULT_LIVE_PIDS, PID_DEFS, pidName } from './pids.mjs';
import { buildAssetIndex, buildKnowledgeIndex, loadDataset, validateDtcKnowledge } from './datasets.mjs';
import { buildEvidence, liveSummary, runLocalAnalysis, validateAiAnalysis } from './analysis.mjs';
import { OnlineClient, OnlineError } from './online.mjs';
import { buildSessionReport, reportToMarkdown } from './report.mjs';
import { normalizeApiBase } from './preferences.mjs';

const STORAGE_KEY = 'g3d.obd.ai.diagnostics.saved.v2';

function nowIso() { return new Date().toISOString(); }
function cloneJson(value) { return JSON.parse(JSON.stringify(value)); }
function sessionId() { return 'OBD-' + Date.now().toString(36).toUpperCase() + '-' + Math.random().toString(36).slice(2, 6).toUpperCase(); }
function asNumber(value) { const n = Number(value); return Number.isFinite(n) ? n : null; }

function initialLive() { return {}; }

export class DiagnosticSession {
  constructor({ storage = null, fetchImpl = globalThis.fetch, online = null, isHidden = null, autoReconnect = true, reconnectAttempts = 2, reconnectDelayMs = 350 } = {}) {
    this.storage = storage || (typeof localStorage !== 'undefined' ? localStorage : null);
    this.fetchImpl = fetchImpl;
    this.online = online || new OnlineClient({});
    this.isHidden = typeof isHidden === 'function' ? isHidden : () => false;
    this.elm = new Elm327Client();
    this.transport = null;
    this._listeners = new Set();
    this._knowledge = null;
    this._assets = null;
    this._aiToken = { apiKey: '', baseUrl: '', model: '', provider: 'keyless' };
    this._pollTimer = null;
    this._polling = false;
    this._pollBusy = false;
    this._generation = 0;
    this._closed = false;
    this._lastConnection = null;
    this._autoReconnectTimer = null;
    this._autoReconnectConfig = {
      enabled: autoReconnect !== false,
      attempts: Math.max(1, Math.min(5, Number(reconnectAttempts) || 2)),
      delayMs: Math.max(0, Math.min(5000, Number(reconnectDelayMs) || 350)),
    };
    this.state = this._blankState();
    this.state.autoReconnect = {
      enabled: this._autoReconnectConfig.enabled,
      status: this._autoReconnectConfig.enabled ? 'idle' : 'disabled',
      attempt: 0,
      attempts: this._autoReconnectConfig.attempts,
      delayMs: this._autoReconnectConfig.delayMs,
      nextAttemptAt: null,
      error: null,
    };
  }

  _blankState() {
    return {
      autoReconnect: { enabled: true, status: 'idle', attempt: 0, attempts: 2, delayMs: 350, nextAttemptAt: null, error: null },
      providerHealth: { status: 'not_run', checkedAt: null, ai: null, knowledge: null, error: null },
      id: sessionId(),
      createdAt: nowIso(),
      status: 'idle',
      connectedAt: null,
      disconnectedAt: null,
      closedAt: null,
      transport: null,
      adapter: null,
      protocol: null,
      protocolRaw: null,
      voltage: null,
      voltageRaw: null,
      initSteps: [],
      supportedPids: [],
      supportReads: [],
      supportNotes: [],
      vehicle: null,
      dtcs: null,
      freezeFrames: { frames: [] },
      live: initialLive(),
      liveMeta: { polling: false, intervalMs: 1200, lastPollAt: null, errorCount: 0, consecutiveErrors: 0, sequence: 0, lastError: null },
      localAnalysis: null,
      ai: { status: 'not_run', provider: null, model: null, generatedAt: null, error: null, analysis: null, note: null },
      knowledge: { status: 'not_run', retrievedAt: null, providers: [], sources: [], warnings: [], error: null, query: null },
      confirmations: [],
      actions: [],
      rechecks: [],
      lastClear: null,
      baseline: null,
      liveBaseline: null,
      consent: { persist: false },
      savedStatus: null,
      referenceError: null,
      server: { status: 'unknown', aiConfiguredOnServer: null, note: null },
      lastError: null,
      lastDisconnect: null,
      lastSavedAt: null,
      logs: [],
    };
  }

  subscribe(fn) { this._listeners.add(fn); return () => this._listeners.delete(fn); }
  _emit(type = 'change', detail = null) {
    for (const fn of [...this._listeners]) {
      try { fn(this.state, type, detail); } catch (err) { console.error('session listener failed', err); }
    }
  }
  _log(message) {
    this.state.logs.push({ at: nowIso(), message: String(message).slice(0, 400) });
    if (this.state.logs.length > 120) this.state.logs.shift();
  }

  getState() { return this.state; }
  get elmLog() { return this.elm ? this.elm.log || [] : []; }

  async loadReferenceData({ force = false } = {}) {
    if (this._knowledge && !force) return this._knowledge;
    try {
      const [kb, rel, sources] = await Promise.all([
        loadDataset('dtcKb', { reload: force, fetchImpl: this.fetchImpl }),
        loadDataset('relationships', { reload: force, fetchImpl: this.fetchImpl }),
        loadDataset('sources', { reload: force, fetchImpl: this.fetchImpl }),
      ]);
      validateDtcKnowledge(kb);
      this._knowledge = buildKnowledgeIndex(kb, rel, sources);
      this.state.referenceError = null;
      this._log('Generic DTC knowledge and relationship references loaded (' + kb.records.length + ' generic codes).');
      this._emit('reference');
      return this._knowledge;
    } catch (err) {
      this.state.referenceError = { code: 'REFERENCE_LOAD_FAILED', message: err && err.message ? err.message : String(err) };
      this._emit('reference');
      throw err;
    }
  }

  async loadAssetData({ force = false } = {}) {
    if (this._assets && !force) return this._assets;
    try {
      const [assets, repoIndex] = await Promise.all([
        loadDataset('assets', { reload: force, fetchImpl: this.fetchImpl }),
        loadDataset('repoIndex', { reload: force, fetchImpl: this.fetchImpl }),
      ]);
      this._assets = buildAssetIndex(assets, repoIndex);
      this._log('Generic visual asset reference index loaded; it is a visual reference, not a fitment claim.');
      this._emit('assets');
      return this._assets;
    } catch (err) {
      this.state.referenceError = { code: 'ASSET_LOAD_FAILED', message: err && err.message ? err.message : String(err) };
      this._emit('assets');
      throw err;
    }
  }

  getKnowledge() { return this._knowledge; }
  getAssets() { return this._assets; }

  async refreshServerHealth() {
    try {
      const health = await this.online.health();
      this.state.server = { status: 'ok', aiConfiguredOnServer: Boolean(health.ai && health.ai.configuredOnServer), note: health.ai ? health.ai.keyEntry : null, raw: health };
      this._emit('server');
      return health;
    } catch (err) {
      this.state.server = { status: 'unreachable', aiConfiguredOnServer: null, note: err && err.message ? err.message : String(err), code: err && err.code ? err.code : 'SERVER_UNREACHABLE' };
      this._emit('server');
      return null;
    }
  }

  setAiToken({ apiKey = '', baseUrl = '', model = '', provider = 'keyless' } = {}) {
    this._aiToken = {
      apiKey: String(apiKey || '').trim(),
      baseUrl: String(baseUrl || '').trim(),
      model: String(model || '').trim(),
      provider: String(provider || 'keyless').trim().toLowerCase() || 'keyless',
    };
    this._log('Online AI settings updated for this tab: provider ' + this._aiToken.provider + ' (key not stored in history).');
    this._emit('settings');
  }

  setApiBase(apiBase = '') {
    this.online.apiBase = normalizeApiBase(apiBase);
    this._log('Product server API base: ' + (this.online.apiBase || 'same origin') + '.');
    this._emit('settings');
    return this.online.apiBase;
  }

  setApiToken(apiToken = '') {
    this.online.setApiToken(apiToken);
    this._log('Product server API access token updated for this tab (memory only; never in saved history).');
    this._emit('settings');
    return Boolean(this.online.apiToken);
  }

  hasApiToken() { return Boolean(this.online.apiToken); }

  setAutoReconnect({ enabled, attempts, delayMs } = {}) {
    const current = this._autoReconnectConfig;
    const next = {
      enabled: enabled === undefined ? current.enabled : Boolean(enabled),
      attempts: attempts === undefined ? current.attempts : Math.max(1, Math.min(5, Number(attempts) || current.attempts)),
      delayMs: delayMs === undefined ? current.delayMs : Math.max(0, Math.min(5000, Number(delayMs) || 0)),
    };
    this._autoReconnectConfig = next;
    if (!next.enabled) this._clearAutoReconnectTimer();
    this.state.autoReconnect = {
      ...this.state.autoReconnect,
      enabled: next.enabled,
      attempts: next.attempts,
      delayMs: next.delayMs,
      status: next.enabled ? (this._autoReconnectTimer ? 'waiting' : (this.state.status === 'connected' ? 'idle' : this.state.autoReconnect.status === 'disabled' ? 'idle' : this.state.autoReconnect.status)) : 'disabled',
      nextAttemptAt: next.enabled ? this.state.autoReconnect.nextAttemptAt : null,
    };
    this._log('Automatic reconnect after unexpected loss: ' + (next.enabled ? 'on (' + next.attempts + ' attempt(s), ' + next.delayMs + ' ms delay)' : 'off') + '.');
    this._emit('auto-reconnect');
    return { ...next };
  }

  async refreshProviderHealth({ probe = '' } = {}) {
    try {
      const health = await this.online.providerHealth({ probe });
      this.state.providerHealth = {
        status: health && health.ok ? 'checked' : 'error',
        checkedAt: health && health.checkedAt ? health.checkedAt : nowIso(),
        ai: health && health.ai ? health.ai : [],
        keyed: health && health.keyed ? health.keyed : [],
        knowledge: health && health.knowledge ? health.knowledge : [],
        summary: health && health.summary ? health.summary : null,
        warning: health && health.warning ? health.warning : null,
        error: null,
        raw: health || null,
      };
      this._log('AI and online knowledge provider health checked (real provider responses; no result claimed).');
      this._emit('providers');
      return this.state.providerHealth;
    } catch (err) {
      this.state.providerHealth = {
        status: 'error',
        checkedAt: nowIso(),
        ai: null,
        keyed: null,
        knowledge: null,
        summary: null,
        error: { code: err && err.code ? err.code : 'PROVIDER_HEALTH_FAILED', message: err && err.message ? err.message : String(err) },
      };
      this._emit('providers');
      return this.state.providerHealth;
    }
  }

  getAiSettings() {
    return { ...this._aiToken };
  }

  setConsent(persist) {
    this.state.consent.persist = Boolean(persist);
    this._log('Save-on-disconnect consent: ' + (this.state.consent.persist ? 'on' : 'off'));
    this._emit('consent');
  }

  _onTransportState(state) {
    if (!state) return;
    if (state.state === 'disconnected' && this.state.status === 'connected') {
      this._handleUnexpectedDisconnect(state.reason || 'Transport disconnected');
    } else if (state.state === 'error') {
      this.state.liveMeta.lastError = state.reason || 'Transport error';
      this._emit('transport');
    }
  }

  async connect({ transportId, options = {}, poll = true } = {}) {
    if (this.state.status === 'connecting' || this.state.status === 'connected') {
      throw new Error('A session is already ' + this.state.status + '. Disconnect before connecting again.');
    }
    const generation = ++this._generation;
    this._clearAutoReconnectTimer();
    this.state.autoReconnect = {
      ...this.state.autoReconnect,
      enabled: this._autoReconnectConfig.enabled,
      attempts: this._autoReconnectConfig.attempts,
      delayMs: this._autoReconnectConfig.delayMs,
      status: this._autoReconnectConfig.enabled ? 'idle' : 'disabled',
      attempt: 0,
      nextAttemptAt: null,
      error: null,
    };
    this._lastConnection = { transportId, options: { ...(options || {}) }, poll: poll !== false };
    this.state.status = 'connecting';
    this.state.lastError = null;
    this.state.lastDisconnect = null;
    this.state.lastClear = null;
    this.state.rechecks = [];
    this.state.confirmations = [];
    this.state.actions = [];
    this.state.ai = { status: 'not_run', provider: null, model: null, generatedAt: null, error: null, analysis: null, note: null };
    this.state.knowledge = { status: 'not_run', retrievedAt: null, providers: [], sources: [], warnings: [], error: null, query: null };
    this.state.vehicle = null;
    this.state.dtcs = null;
    this.state.freezeFrames = { frames: [] };
    this.state.live = initialLive();
    this.state.localAnalysis = null;
    this.state.baseline = null;
    this.state.liveBaseline = null;
    this.state.savedStatus = null;
    this._emit('connecting');

    let transport = null;
    try {
      transport = createTransport(transportId, options);
      this.transport = transport;
      transport.onState((s) => this._onTransportState(s));
      const info = await transport.connect();
      if (generation !== this._generation) return this.state;
      this.elm.attach(transport);
      this.state.transport = {
        kind: info.kind || transport.kind,
        label: info.label || transport.label,
        isSimulator: Boolean(info.isSimulator || transport.isSimulator),
        adapterIdentity: null,
        baudRate: info.baudRate || null,
        portInfo: info.portInfo || null,
        deviceName: info.deviceName || null,
        service: info.service || null,
      };
      this.state.connectedAt = nowIso();
      this.state.initSteps = [];
      this._log('Transport connected: ' + this.state.transport.label + (this.state.transport.isSimulator ? ' (SIMULATOR — not a real vehicle)' : ''));
      this._emit('transport');

      const init = await this.elm.init((step) => {
        if (!step) return;
        if (step.state === 'running') {
          this.state.initSteps = this.state.initSteps.some((s) => s.label === step.label)
            ? this.state.initSteps.map((s) => s.label === step.label ? { ...s, state: 'running' } : s)
            : [...this.state.initSteps, { label: step.label, state: 'running', detail: null }];
          this._emit('init');
        } else {
          this.state.initSteps = this.state.initSteps.map((s) => s.label === step.label ? { ...s, state: step.state, detail: step.detail || null } : s);
          this._emit('init');
        }
      });
      this.state.adapter = init;
      this.state.voltage = init.voltage;
      this.state.voltageRaw = init.voltageRaw;
      this.state.protocol = init.protocol;
      this.state.protocolRaw = init.protocolRaw;
      this.state.transport.adapterIdentity = init.adapterIdentity;
      this._log('Adapter identity: ' + init.adapterIdentity + ' · protocol: ' + (init.protocol && init.protocol.name ? init.protocol.name : 'not detected') + ' · voltage: ' + (init.voltage == null ? 'not read' : init.voltage + ' V'));
      if (!init.initialised) {
        this.state.lastError = { code: 'INIT_PARTIAL', message: 'The adapter connected, but one or more initialisation commands failed. Read the init log before trusting readings.' };
      }
      this._emit('init');

      const supported = await readSupportedPids(this.elm);
      if (generation !== this._generation) return this.state;
      this.state.supportedPids = supported.supported;
      this.state.supportReads = supported.reads;
      this.state.supportNotes = supported.notes;
      this._log('Supported PIDs read: ' + supported.supported.length + ' PID(s).' + (supported.notes.length ? ' Notes: ' + supported.notes.map((n) => n.status).join(', ') : ''));
      this._emit('support');

      const identity = await identifyFromEcu(this.elm);
      if (generation !== this._generation) return this.state;
      this.state.vehicle = {
        vin: identity.vin,
        vinSource: identity.vin ? 'ecu_mode09_pid02' : 'unavailable',
        vinDecoded: null,
        vinDecodeSource: null,
        vinDecodeError: null,
        calid: identity.calid,
        cvn: identity.cvn,
        ecuName: identity.ecuName,
        ecuIdentitySources: identity.sources,
        readAt: identity.readAt,
        note: identity.note || 'Identity was read from the ECU over Mode 09. No stored vehicle profile was loaded.',
      };
      this._log('ECU identity read: VIN ' + (identity.vin ? 'returned' : 'not returned') + ', CALID ' + (identity.calid ? 'returned' : 'not returned') + ', ECU name ' + (identity.ecuName ? identity.ecuName : 'not returned') + '.');
      this._emit('vehicle');

      const dtcs = await readAllDtcs(this.elm);
      this.state.dtcs = dtcs;
      if (dtcs.stored && dtcs.stored.codes && dtcs.stored.codes.length) {
        this.state.freezeFrames = await readStoredFreezeFrames(this.elm, dtcs.stored.codes, { limit: 3 });
      } else this.state.freezeFrames = { frames: [], note: 'No stored code was present to request a freeze frame for.' };
      this.state.baseline = {
        at: nowIso(),
        dtcs: cloneJson(dtcs),
        storedCodes: dtcs.stored ? [...dtcs.stored.codes] : [],
        pendingCodes: dtcs.pending ? [...dtcs.pending.codes] : [],
        permanentCodes: dtcs.permanent ? [...dtcs.permanent.codes] : [],
      };
      this._log('DTC read complete: stored ' + (dtcs.stored ? dtcs.stored.codes.length + ' (' + dtcs.stored.status + ')' : 'not read') + ', pending ' + (dtcs.pending ? dtcs.pending.codes.length + ' (' + dtcs.pending.status + ')' : 'not read') + ', permanent ' + (dtcs.permanent ? dtcs.permanent.codes.length + ' (' + dtcs.permanent.status + ')' : 'not read') + '.');
      this._emit('dtcs');

      this.state.status = 'connected';
      this._log('Session is live. Vehicle identity and live data are held in memory only.');
      this._emit('connected');

      if (this._knowledge) {
        this.state.localAnalysis = runLocalAnalysis(this.state, this._knowledge, this._assets, buildEvidence(this.state));
      }
      if (poll) await this.startPolling({ intervalMs: this.state.liveMeta.intervalMs });
      this._emit('connected');
      return this.state;
    } catch (err) {
      if (generation !== this._generation) return this.state;
      this.state.status = 'error';
      const code = err && err.code ? err.code : 'CONNECT_FAILED';
      const message = err && err.message ? err.message : String(err);
      this.state.lastError = { code, message };
      this._log('Connection failed [' + code + ']: ' + message);
      try { if (this.transport) this.elm.detach(); } catch (e) { /* ignore */ }
      try { if (this.transport) await this.transport.disconnect(); } catch (e) { /* ignore */ }
      this.transport = null;
      this.state.transport = null;
      this.state.status = 'error';
      this._emit('error');
      throw err;
    }
  }

  async _handleUnexpectedDisconnect(reason) {
    if (this.state.status !== 'connected') return;
    await this._endConnection({ reason, userInitiated: false });
    this._scheduleAutoReconnect(reason);
  }

  async _endConnection({ reason = 'Disconnected', userInitiated = false } = {}) {
    this._stopPolling();
    this._generation += 1;
    if (userInitiated) this._clearAutoReconnectTimer();
    const wasConnected = this.state.status === 'connected';
    let saved = null;
    if (this.state.consent.persist && wasConnected) {
      try { saved = this.saveCurrentSession({ auto: true }); } catch (err) { this._log('Auto-save failed: ' + (err && err.message ? err.message : String(err))); }
    }
    this.state.status = 'disconnecting';
    try { this.elm.detach(); } catch (err) { /* ignore */ }
    try { if (this.transport) await this.transport.disconnect(); } catch (err) { /* ignore */ }
    this.transport = null;
    const hadEphemeral = Boolean(this.state.vehicle || this.state.dtcs || Object.keys(this.state.live || {}).length);
    this.state.closedAt = nowIso();
    this.state.disconnectedAt = nowIso();
    const canReconnect = !userInitiated && Boolean(this._lastConnection);
    if (userInitiated) this._lastConnection = null;
    this.state.lastDisconnect = { at: nowIso(), reason, userInitiated, ephemeralCleared: hadEphemeral, savedWithConsent: Boolean(saved), canReconnect };
    this.state.autoReconnect = {
      ...this.state.autoReconnect,
      enabled: this._autoReconnectConfig.enabled,
      attempts: this._autoReconnectConfig.attempts,
      delayMs: this._autoReconnectConfig.delayMs,
      status: !this._autoReconnectConfig.enabled ? 'disabled' : 'idle',
      attempt: 0,
      nextAttemptAt: null,
      error: null,
    };
    // Ephemeral vehicle/live/DTC evidence is cleared on disconnect. A saved
    // snapshot, when consent was given, lives only in the local saved list.
    this.state.transport = null;
    this.state.adapter = null;
    this.state.protocol = null;
    this.state.protocolRaw = null;
    this.state.voltage = null;
    this.state.voltageRaw = null;
    this.state.initSteps = [];
    this.state.supportedPids = [];
    this.state.supportReads = [];
    this.state.supportNotes = [];
    this.state.vehicle = null;
    this.state.dtcs = null;
    this.state.freezeFrames = { frames: [] };
    this.state.live = {};
    this.state.liveMeta = { polling: false, intervalMs: this.state.liveMeta.intervalMs || 1200, lastPollAt: null, errorCount: 0, consecutiveErrors: 0, sequence: 0, lastError: null };
    this.state.localAnalysis = null;
    this.state.ai = { status: 'not_run', provider: null, model: null, generatedAt: null, error: null, analysis: null, note: null };
    this.state.knowledge = { status: 'not_run', retrievedAt: null, providers: [], sources: [], warnings: [], error: null, query: null };
    this.state.baseline = null;
    this.state.liveBaseline = null;
    this.state.lastClear = null;
    this.state.rechecks = [];
    this.state.confirmations = [];
    this.state.actions = [];
    this.state.status = 'disconnected';
    this.state.savedStatus = saved ? { at: nowIso(), auto: true } : (this.state.consent.persist ? this.state.savedStatus : null);
    this._log(reason + '. ' + (hadEphemeral ? 'Ephemeral vehicle and live data cleared.' : 'No ephemeral data remained.') + (saved ? ' Session saved locally with consent.' : ' Nothing was saved.'));
    this._emit('disconnected');
  }

  async disconnect() {
    this._clearAutoReconnectTimer();
    if (this.state.status === 'idle' || this.state.status === 'disconnected') {
      if (this._lastConnection || (this.state.lastDisconnect && this.state.lastDisconnect.canReconnect)) {
        this._lastConnection = null;
        if (this.state.lastDisconnect) {
          this.state.lastDisconnect = { ...this.state.lastDisconnect, userInitiated: true, canReconnect: false, reason: 'Disconnected by user' };
        }
        this.state.autoReconnect = {
          ...this.state.autoReconnect,
          enabled: this._autoReconnectConfig.enabled,
          status: this._autoReconnectConfig.enabled ? 'idle' : 'disabled',
          nextAttemptAt: null,
          error: null,
        };
        this._log('Explicit user disconnect: the automatic reconnect target was cleared.');
        this._emit('disconnected');
      }
      return this.state;
    }
    await this._endConnection({ reason: 'Disconnected by user', userInitiated: true });
    return this.state;
  }

  async reconnect({ attempts = 2, delayMs = 350 } = {}) {
    if (this.state.status === 'connected' || this.state.status === 'connecting') return this.state;
    if (!this._lastConnection) throw new Error('No previous connection is available to reconnect. Connect an adapter first; an explicit user disconnect clears the reconnect target.');
    this._clearAutoReconnectTimer();
    const maxAttempts = Math.max(1, Math.min(5, Number(attempts) || 2));
    const waitMs = Math.max(0, Math.min(5000, Number(delayMs) || 350));
    let lastError = null;
    for (let attempt = 1; attempt <= maxAttempts; attempt += 1) {
      try {
        await this.connect({ ...this._lastConnection, poll: this._lastConnection.poll !== false });
        this.state.lastReconnect = { at: nowIso(), status: 'ok', attempt, attempts: maxAttempts, transportId: this._lastConnection ? this._lastConnection.transportId : null };
        this.state.autoReconnect = { ...this.state.autoReconnect, enabled: this._autoReconnectConfig.enabled, attempts: this._autoReconnectConfig.attempts, delayMs: this._autoReconnectConfig.delayMs, status: 'reconnected', attempt, nextAttemptAt: null, error: null };
        this._log('Reconnect succeeded on attempt ' + attempt + ' of ' + maxAttempts + '. The ephemeral session was rebuilt from a fresh ECU read; it was not restored from a stored vehicle profile.');
        this._emit('reconnected');
        return this.state;
      } catch (err) {
        lastError = err;
        this.state.autoReconnect = { ...this.state.autoReconnect, enabled: this._autoReconnectConfig.enabled, attempts: this._autoReconnectConfig.attempts, delayMs: this._autoReconnectConfig.delayMs, status: 'reconnecting', attempt, nextAttemptAt: null, error: { code: err && err.code ? err.code : 'RECONNECT_FAILED', message: err && err.message ? err.message : String(err) } };
        this._emit('auto-reconnect');
        this._log('Reconnect attempt ' + attempt + ' of ' + maxAttempts + ' failed: ' + (err && err.message ? err.message : String(err)));
        if (attempt < maxAttempts && waitMs) await new Promise((resolve) => setTimeout(resolve, waitMs));
      }
    }
    this.state.lastReconnect = { at: nowIso(), status: 'failed', attempt: maxAttempts, attempts: maxAttempts, error: lastError && lastError.code ? lastError.code : 'RECONNECT_FAILED' };
    this.state.autoReconnect = { ...this.state.autoReconnect, enabled: this._autoReconnectConfig.enabled, attempts: this._autoReconnectConfig.attempts, delayMs: this._autoReconnectConfig.delayMs, status: 'failed', attempt: maxAttempts, nextAttemptAt: null, error: { code: lastError && lastError.code ? lastError.code : 'RECONNECT_FAILED', message: lastError && lastError.message ? lastError.message : 'Could not reconnect.' } };
    this._emit('reconnect-failed');
    this._emit('auto-reconnect');
    throw lastError || new Error('Could not reconnect the adapter after ' + maxAttempts + ' attempt(s).');
  }

  _clearAutoReconnectTimer() {
    if (this._autoReconnectTimer) {
      clearTimeout(this._autoReconnectTimer);
      this._autoReconnectTimer = null;
    }
  }

  _scheduleAutoReconnect(reason = 'Adapter lost') {
    this._clearAutoReconnectTimer();
    const config = this._autoReconnectConfig;
    if (!config.enabled) {
      this.state.autoReconnect = { ...this.state.autoReconnect, enabled: false, status: 'disabled', nextAttemptAt: null, error: null };
      this._emit('auto-reconnect');
      return;
    }
    if (!this._lastConnection || !this.state.lastDisconnect || !this.state.lastDisconnect.canReconnect) {
      this.state.autoReconnect = { ...this.state.autoReconnect, enabled: true, status: 'no_target', nextAttemptAt: null, error: null };
      this._emit('auto-reconnect');
      return;
    }
    const delayMs = config.delayMs;
    const nextAttemptAt = new Date(Date.now() + delayMs).toISOString();
    this.state.autoReconnect = {
      ...this.state.autoReconnect,
      enabled: true,
      status: 'waiting',
      attempt: 0,
      attempts: config.attempts,
      delayMs,
      nextAttemptAt,
      error: null,
      reason,
    };
    this._log('Unexpected adapter loss. Automatic reconnect is waiting ' + delayMs + ' ms (' + config.attempts + ' attempt(s)); ephemeral vehicle data stays cleared until the fresh ECU read.');
    this._emit('auto-reconnect');
    this._autoReconnectTimer = setTimeout(async () => {
      this._autoReconnectTimer = null;
      if (this.state.status === 'connected' || this.state.status === 'connecting') return;
      if (!this._lastConnection) return;
      this.state.autoReconnect = { ...this.state.autoReconnect, status: 'reconnecting', nextAttemptAt: null };
      this._emit('auto-reconnect');
      try {
        await this.reconnect({ attempts: config.attempts, delayMs: config.delayMs });
        if (this.state.status === 'connected') {
          this.state.autoReconnect = { ...this.state.autoReconnect, status: 'reconnected', nextAttemptAt: null, error: null };
        }
        this._emit('auto-reconnect');
      } catch (err) {
        if (!this._lastConnection && this.state.status !== 'connected') {
          this.state.autoReconnect = { ...this.state.autoReconnect, status: 'idle', nextAttemptAt: null, error: null };
        } else {
          this.state.autoReconnect = { ...this.state.autoReconnect, status: 'failed', nextAttemptAt: null, error: { code: err && err.code ? err.code : 'RECONNECT_FAILED', message: err && err.message ? err.message : String(err) } };
        }
        this._emit('auto-reconnect');
      }
    }, delayMs);
    if (this._autoReconnectTimer && typeof this._autoReconnectTimer.unref === 'function') this._autoReconnectTimer.unref();
  }

  _stopPolling() {
    this._polling = false;
    if (this._pollTimer) { clearTimeout(this._pollTimer); this._pollTimer = null; }
    this.state.liveMeta.polling = false;
  }

  async startPolling({ intervalMs = this.state.liveMeta.intervalMs || 1200 } = {}) {
    if (this.state.status !== 'connected' || !this.transport) return;
    const ms = Math.max(300, Math.min(10000, Number(intervalMs) || 1200));
    this.state.liveMeta.intervalMs = ms;
    if (this._polling) return;
    this._polling = true;
    this.state.liveMeta.polling = true;
    this._pollGeneration = this._generation;
    this._log('Live polling started at ' + ms + ' ms.');
    this._emit('polling');
    await this.pollOnce();
    this._schedulePoll();
  }

  stopPolling() {
    this._stopPolling();
    this._log('Live polling stopped.');
    this._emit('polling');
  }

  setPollInterval(ms) {
    this.state.liveMeta.intervalMs = Math.max(300, Math.min(10000, Number(ms) || 1200));
    this._emit('polling');
  }

  _schedulePoll() {
    if (!this._polling || this.state.status !== 'connected') return;
    if (this._pollTimer) clearTimeout(this._pollTimer);
    const gen = this._generation;
    this._pollTimer = setTimeout(async () => {
      if (!this._polling || this.state.status !== 'connected' || gen !== this._generation) return;
      if (!this.isHidden()) {
        try { await this.pollOnce(); } catch (err) { this._log('Poll cycle error: ' + (err && err.message ? err.message : String(err))); }
      }
      this._schedulePoll();
    }, this.state.liveMeta.intervalMs);
  }

  _activeLivePids() {
    const supported = new Set(this.state.supportedPids || []);
    const wanted = DEFAULT_LIVE_PIDS.filter((pid) => supported.has(pid));
    if (wanted.length) return wanted;
    // A support bitmap may not have been readable. Try only the generic
    // defaults and keep "NO DATA" explicit; never insert a value of zero.
    return supported.size ? [] : DEFAULT_LIVE_PIDS.slice(0, 8);
  }

  async pollOnce() {
    if (this.state.status !== 'connected' || !this.transport) return [];
    if (this._pollBusy) return [];
    this._pollBusy = true;
    try { return await this._pollOnceCore(); }
    finally { this._pollBusy = false; }
  }

  async _pollOnceCore() {
    if (this.state.status !== 'connected' || !this.transport) return [];
    const gen = this._generation;
    const pids = this._activeLivePids();
    if (!pids.length) {
      this.state.liveMeta.lastPollAt = nowIso();
      this._log('No supported live PID was listed by the support bitmap; live polling has nothing to request.');
      this._emit('live');
      return [];
    }
    const readings = [];
    for (const pid of pids) {
      if (gen !== this._generation || this.state.status !== 'connected') break;
      const reading = await readPid(this.elm, pid);
      readings.push(reading);
      if (reading.ok && reading.value != null && Number.isFinite(Number(reading.value))) {
        const prev = this.state.live[pid] || { samples: [] };
        const samples = Array.isArray(prev.samples) ? prev.samples.slice(-119) : [];
        samples.push({ value: Number(reading.value), at: reading.at || nowIso() });
        this.state.live[pid] = {
          pid,
          name: reading.name || (PID_DEFS[pid] ? PID_DEFS[pid].name : pidName(pid)),
          unit: reading.unit || (PID_DEFS[pid] ? PID_DEFS[pid].unit : null),
          value: Number(reading.value),
          display: reading.display,
          raw: reading.raw,
          extra: reading.extra || null,
          supported: true,
          stale: false,
          at: reading.at || nowIso(),
          samples,
          note: null,
        };
      } else if (this.state.live[pid]) {
        this.state.live[pid] = { ...this.state.live[pid], stale: true, lastStatus: reading.status || 'NO DATA', note: reading.error || 'No data in the last poll' };
      } else {
        this.state.live[pid] = {
          pid, name: reading.name || pidName(pid), unit: reading.unit || null, value: null, display: reading.display || 'No data',
          supported: false, stale: true, at: reading.at || nowIso(), samples: [], raw: reading.raw || null, extra: null,
          lastStatus: reading.status || 'NO DATA', note: reading.error || 'No data in the last poll',
        };
      }
    }
    if (gen !== this._generation) return readings;
    this.state.liveMeta.lastPollAt = nowIso();
    this.state.liveMeta.sequence += 1;
    this.state.liveMeta.consecutiveErrors = 0;
    this.state.liveMeta.lastError = null;
    const failed = readings.filter((r) => !r.ok).length;
    if (failed) {
      this.state.liveMeta.errorCount += failed;
      this.state.liveMeta.lastError = failed + ' live PID request(s) did not answer in the last cycle.';
    }
    const now = Date.now();
    for (const rec of Object.values(this.state.live)) {
      if (!rec.at) continue;
      const age = now - new Date(rec.at).getTime();
      rec.stale = !(age <= Math.max(this.state.liveMeta.intervalMs * 3, 3000)) || rec.supported === false;
      rec.ageMs = age;
    }
    if (!this.state.liveBaseline) {
      const live = liveSummary(this.state.live);
      if (Object.values(live).some((s) => s.samples > 0)) this.state.liveBaseline = { at: nowIso(), summary: live };
    }
    if (this._knowledge) {
      const evidence = buildEvidence(this.state);
      this.state.localAnalysis = runLocalAnalysis(this.state, this._knowledge, this._assets, evidence);
    }
    this._emit('live');
    return readings;
  }

  async readDtcsNow() {
    if (this.state.status !== 'connected' || !this.transport) return null;
    const dtcs = await readAllDtcs(this.elm);
    this.state.dtcs = dtcs;
    if (dtcs.stored && dtcs.stored.codes && dtcs.stored.codes.length) {
      this.state.freezeFrames = await readStoredFreezeFrames(this.elm, dtcs.stored.codes, { limit: 3 });
    } else this.state.freezeFrames = { frames: [], note: 'No stored code was present to request a freeze frame for.' };
    this._log('DTC list refreshed from the ECU.');
    if (this._knowledge) this.state.localAnalysis = runLocalAnalysis(this.state, this._knowledge, this._assets, buildEvidence(this.state));
    this._emit('dtcs');
    return dtcs;
  }

  async decodeVinOnline() {
    if (!this.state.vehicle || !this.state.vehicle.vin) throw new OnlineError('VIN_UNAVAILABLE', 'No VIN was returned by the ECU. Connect and read Mode 09 PID 02 first; no VIN is guessed.');
    const vin = this.state.vehicle.vin;
    this.state.vehicle.vinDecodeError = null;
    this._log('Requesting online VIN decode from NHTSA vPIC.');
    this._emit('vehicle');
    try {
      const result = await this.online.decodeVin(vin);
      this.state.vehicle.vinDecoded = result.decoded || null;
      this.state.vehicle.vinDecodeSource = result.source || null;
      this.state.vehicle.vinDecodeNote = result.note || null;
      this.state.vehicle.vinDecodeError = result.note ? { code: 'VIN_PARTIAL_DECODE', message: result.note } : null;
      this.state.vehicle.vinDecodeAt = result.retrievedAt || nowIso();
      this._log('Online VIN decode ' + (result.decoded ? 'returned values' : 'did not return decoded values') + '.');
      this._emit('vehicle');
      return result;
    } catch (err) {
      this.state.vehicle.vinDecodeError = { code: err && err.code ? err.code : 'VIN_DECODE_FAILED', message: err && err.message ? err.message : String(err) };
      this._log('Online VIN decode failed: ' + this.state.vehicle.vinDecodeError.message);
      this._emit('vehicle');
      throw err;
    }
  }

  _knowledgePayload() {
    const active = [];
    if (this.state.dtcs) for (const mode of ['stored', 'pending', 'permanent']) {
      const m = this.state.dtcs[mode];
      if (m && Array.isArray(m.codes)) active.push(...m.codes);
    }
    const codes = [...new Set(active)];
    const decoded = this.state.vehicle && this.state.vehicle.vinDecoded ? this.state.vehicle.vinDecoded : null;
    const vehicle = decoded ? { make: decoded.Make || null, model: decoded.Model || null, modelYear: decoded.ModelYear || null } : null;
    const parts = [];
    if (codes.length) parts.push('OBD-II ' + codes.join(' ') + ' possible causes diagnostic test repair');
    if (vehicle && vehicle.make && vehicle.model) parts.push([vehicle.make, vehicle.model, vehicle.modelYear].filter(Boolean).join(' ') + ' OBD diagnostic trouble code service information');
    if (!parts.length && this.state.vehicle && this.state.vehicle.vin) {
      return { query: 'VIN vehicle OBD-II diagnostic information', vin: this.state.vehicle.vin, dtcs: codes, vehicle: null };
    }
    return { query: parts.join(' · ') || '', dtcs: codes, vehicle };
  }

  async retrieveKnowledgeOnline() {
    const payload = this._knowledgePayload();
    if (!payload.query && !payload.vin && !(payload.vehicle && payload.vehicle.make && payload.vehicle.model)) {
      const err = new OnlineError('NOTHING_TO_SEARCH', 'There are no DTCs, decoded vehicle values or VIN evidence to search for yet. Connect and read the ECU first.');
      this.state.knowledge = { ...this.state.knowledge, status: 'error', error: { code: err.code, message: err.message } };
      this._emit('knowledge');
      throw err;
    }
    this.state.knowledge = { ...this.state.knowledge, status: 'loading', error: null, query: payload.query || null };
    this._emit('knowledge');
    try {
      const result = await this.online.retrieveKnowledge(payload);
      this.state.knowledge = {
        status: result.online ? 'ok' : 'empty',
        retrievedAt: result.retrievedAt || nowIso(),
        providers: result.providers || [],
        sources: result.sources || [],
        warnings: result.warnings || [],
        error: null,
        query: result.query || payload.query || null,
        note: result.note || null,
      };
      this._log('Online knowledge retrieval: ' + this.state.knowledge.sources.length + ' source(s) with retrieval time and provider.');
      this._emit('knowledge');
      return result;
    } catch (err) {
      this.state.knowledge = {
        ...this.state.knowledge,
        status: 'error',
        error: { code: err && err.code ? err.code : 'KNOWLEDGE_FAILED', message: err && err.message ? err.message : String(err) },
        sources: [],
        providers: [],
        warnings: [],
      };
      this._log('Online knowledge retrieval failed: ' + this.state.knowledge.error.message);
      this._emit('knowledge');
      throw err;
    }
  }

  async ensureLocalAnalysis() {
    if (!this._knowledge) await this.loadReferenceData();
    if (!this._knowledge) return null;
    const evidence = buildEvidence(this.state);
    this.state.localAnalysis = runLocalAnalysis(this.state, this._knowledge, this._assets, evidence);
    this._emit('analysis');
    return this.state.localAnalysis;
  }

  async analyzeOnline() {
    if (!this._knowledge) await this.loadReferenceData().catch(() => null);
    if (this.state.status !== 'connected' && !this.state.vehicle && !this.state.dtcs) {
      throw new OnlineError('NO_EVIDENCE', 'Connect an adapter and read the ECU before asking the online AI to analyse a session.');
    }
    const evidence = buildEvidence(this.state);
    const local = this._knowledge ? runLocalAnalysis(this.state, this._knowledge, this._assets, evidence) : null;
    if (local) this.state.localAnalysis = local;
    evidence.localTriage = local;
    this.state.ai = { ...this.state.ai, status: 'loading', error: null, note: 'Sending session evidence to the online AI provider…' };
    this._emit('ai');
    try {
      const result = await this.online.analyze(evidence, this._aiToken);
      const checked = validateAiAnalysis(result.analysis, evidence);
      if (!checked.ok) throw new OnlineError('AI_INVALID_RESPONSE', checked.error || 'The AI response did not have the required shape.');
      const merged = this._applyConfirmationsToAnalysis(checked.analysis);
      this.state.ai = {
        status: 'ok',
        provider: result.provider ? result.provider.mode + ' · ' + result.provider.host : 'online AI',
        model: result.model || this._aiToken.model || null,
        generatedAt: result.generatedAt || nowIso(),
        error: null,
        analysis: merged,
        warnings: checked.warnings || [],
        usage: result.usage || null,
        note: result.note || 'Online AI analysis is a hypothesis aid; confirmed causes require a user-recorded measured test.',
      };
      this._log('Online AI analysis returned (' + (merged.hypotheses || []).length + ' hypotheses).');
      this._emit('ai');
      return this.state.ai;
    } catch (err) {
      const code = err && err.code ? err.code : 'AI_FAILED';
      const message = err && err.message ? err.message : String(err);
      const status = code === 'AI_KEY_MISSING' ? 'key_missing' : code === 'AI_RATE_LIMITED' ? 'rate_limited' : code === 'SERVER_UNREACHABLE' ? 'unavailable' : 'error';
      this.state.ai = { ...this.state.ai, status, error: { code, message }, note: message };
      this._log('Online AI analysis unavailable [' + code + ']: ' + message);
      this._emit('ai');
      throw err;
    }
  }

  _applyConfirmationsToAnalysis(analysis) {
    if (!analysis) return analysis;
    const confirmations = this.state.confirmations || [];
    const hypotheses = (analysis.hypotheses || []).map((h) => {
      const match = confirmations.find((c) => c.confirmsFault === true && Number.isFinite(Number(c.value)) && c.serviceLimit != null && String(c.serviceLimit).trim() !== '' && (!c.dtcCode || !h.dtcCode || c.dtcCode === h.dtcCode));
      return {
        ...h,
        confirmed: Boolean(match),
        classification: match ? 'CONFIRMED' : h.classification,
        confirmationNote: match ? 'Confirmed by a user-recorded test in this session.' : 'Possible cause — not confirmed.',
      };
    });
    return { ...analysis, hypotheses };
  }

  recordConfirmation({ testTitle, value, unit = '', serviceLimit = '', confirmsFault = false, dtcCode = '', note = '' } = {}) {
    const title = String(testTitle || '').trim();
    const n = asNumber(value);
    const limitText = String(serviceLimit == null ? '' : serviceLimit).trim();
    if (!title) throw new Error('A confirmation needs a test title.');
    if (n == null) throw new Error('A confirmation needs a measured numeric value.');
    if (!limitText) throw new Error('A confirmation needs a service limit or reference range.');
    const dtc = String(dtcCode || '').trim().toUpperCase();
    if (dtc && !/^[PCBU][0-9A-F]{4}$/.test(dtc)) throw new Error('The DTC must be a 5-character code such as P0300, or blank.');
    const record = {
      id: 'CNF-' + Date.now().toString(36).toUpperCase(),
      at: nowIso(),
      by: 'user_recorded',
      testTitle: title,
      value: n,
      unit: String(unit || '').trim(),
      serviceLimit: limitText,
      confirmsFault: Boolean(confirmsFault),
      dtcCode: dtc || null,
      note: String(note || '').trim(),
      source: 'User-recorded measured test — the app did not measure this value.',
    };
    this.state.confirmations.push(record);
    if (this._knowledge) this.state.localAnalysis = runLocalAnalysis(this.state, this._knowledge, this._assets, buildEvidence(this.state));
    if (this.state.ai && this.state.ai.analysis) this.state.ai.analysis = this._applyConfirmationsToAnalysis(this.state.ai.analysis);
    this._log('User confirmation recorded: ' + title + ' — ' + n + (record.unit ? ' ' + record.unit : '') + ' vs ' + limitText + (record.confirmsFault ? ' (confirms hypothesis)' : ' (does not confirm fault)') + '.');
    this._emit('confirmation');
    return record;
  }

  canClear() {
    const stored = this.state.dtcs && this.state.dtcs.stored ? this.state.dtcs.stored.codes : [];
    const pending = this.state.dtcs && this.state.dtcs.pending ? this.state.dtcs.pending.codes : [];
    return clearGuard({ connected: this.state.status === 'connected', voltage: this.state.voltage, storedCodes: stored, pendingCodes: pending, confirmed: true });
  }

  async clearDtcs({ confirmed = false, typedText = '', note = '' } = {}) {
    if (this.state.status !== 'connected' || !this.transport) {
      const guard = clearGuard({ connected: false, voltage: this.state.voltage, storedCodes: [], pendingCodes: [], confirmed: false });
      return { ok: false, status: 'NOT_CONNECTED', reasons: guard.reasons, guard };
    }
    const storedCodes = this.state.dtcs && this.state.dtcs.stored ? [...this.state.dtcs.stored.codes] : [];
    const pendingCodes = this.state.dtcs && this.state.dtcs.pending ? [...this.state.dtcs.pending.codes] : [];
    const explicit = confirmed === true && String(typedText || '').trim().toUpperCase() === 'CLEAR';
    const guard = clearGuard({ connected: true, voltage: this.state.voltage, storedCodes, pendingCodes, confirmed: explicit });
    if (!guard.allowed) {
      return { ok: false, status: 'BLOCKED', reasons: guard.reasons, guard };
    }
    const pre = { at: nowIso(), storedCodes, pendingCodes, permanentCodes: this.state.dtcs && this.state.dtcs.permanent ? [...this.state.dtcs.permanent.codes] : [], voltage: this.state.voltage, note: String(note || '').trim() };
    const result = await clearDtcsWithConfirm(this.elm, { connected: true, voltage: this.state.voltage, storedCodes, pendingCodes, confirmed: explicit });
    const action = {
      at: nowIso(),
      type: 'clear_dtcs',
      command: '04',
      status: result.ok ? 'OK' : result.status,
      confirmedByUser: true,
      summary: result.ok ? 'Mode 04 clear sent after typing CLEAR; pre-clear codes recorded.' : 'Mode 04 blocked or failed: ' + (result.reasons ? result.reasons.join(' ') : result.error || result.status),
      reasons: result.reasons || null,
    };
    this.state.actions.push(action);
    if (!result.ok) {
      this._log('DTC clear blocked/failed: ' + action.summary);
      this._emit('dtcs');
      return result;
    }
    const post = await readAllDtcs(this.elm);
    this.state.dtcs = post;
    if (post.stored && post.stored.codes && post.stored.codes.length) this.state.freezeFrames = await readStoredFreezeFrames(this.elm, post.stored.codes, { limit: 3 });
    else this.state.freezeFrames = { frames: [], note: 'No stored code was present after the clear to request a freeze frame for.' };
    this.state.lastClear = {
      at: nowIso(),
      pre,
      post: { at: nowIso(), storedCodes: post.stored ? post.stored.codes : [], pendingCodes: post.pending ? post.pending.codes : [], permanentCodes: post.permanent ? post.permanent.codes : [] },
      response: result.response,
      message: result.message,
      repaired: false,
      note: 'A Mode 04 clear is not a repair. Permanent codes may remain until the ECU verifies the fault is gone.',
    };
    this._log('DTC clear acknowledged. Pre-clear codes recorded; post-clear read completed. Clearing is not proof of a repair.');
    if (this._knowledge) this.state.localAnalysis = runLocalAnalysis(this.state, this._knowledge, this._assets, buildEvidence(this.state));
    this._emit('dtcs');
    return { ...result, pre, post: this.state.lastClear.post };
  }

  async recheck({ note = '' } = {}) {
    if (this.state.status !== 'connected' || !this.transport) throw new Error('Connect an adapter before running a post-repair recheck.');
    await this.readDtcsNow();
    await this.pollOnce();
    const baseline = this.state.baseline;
    const now = {
      at: nowIso(),
      storedCodes: this.state.dtcs && this.state.dtcs.stored ? [...this.state.dtcs.stored.codes] : [],
      pendingCodes: this.state.dtcs && this.state.dtcs.pending ? [...this.state.dtcs.pending.codes] : [],
      permanentCodes: this.state.dtcs && this.state.dtcs.permanent ? [...this.state.dtcs.permanent.codes] : [],
      live: liveSummary(this.state.live),
    };
    const before = baseline ? baseline : { at: null, storedCodes: [], pendingCodes: [], permanentCodes: [] };
    const allBefore = new Set([...(before.storedCodes || []), ...(before.pendingCodes || []), ...(before.permanentCodes || [])]);
    const allNow = new Set([...now.storedCodes, ...now.pendingCodes, ...now.permanentCodes]);
    const returned = [...allNow].filter((c) => allBefore.has(c));
    const newCodes = [...allNow].filter((c) => !allBefore.has(c));
    const notReturned = [...allBefore].filter((c) => !allNow.has(c));
    const record = {
      id: 'RCHK-' + Date.now().toString(36).toUpperCase(),
      at: nowIso(),
      note: String(note || '').trim(),
      before: { at: before.at || null, storedCodes: before.storedCodes || [], pendingCodes: before.pendingCodes || [], permanentCodes: before.permanentCodes || [] },
      after: now,
      returnedCodes: returned,
      newCodes,
      notReturnedCodes: notReturned,
      storedReturned: now.storedCodes.length > 0,
      repairedClaim: false,
      notePolicy: 'This is a post-repair ECU re-read. It does not by itself confirm a repair. A clear does not prove a repair; a permanent code may remain until the ECU confirms it.',
    };
    this.state.rechecks.push(record);
    if (this.state.liveBaseline) record.liveComparison = { beforeAt: this.state.liveBaseline.at, before: this.state.liveBaseline.summary, afterAt: now.at };
    this._log('Post-repair recheck recorded: stored ' + now.storedCodes.length + ', pending ' + now.pendingCodes.length + ', permanent ' + now.permanentCodes.length + '. No repair confirmation is inferred.');
    this._emit('recheck');
    return record;
  }

  saveCurrentSession({ auto = false } = {}) {
    if (!this.state.consent.persist) throw new Error('Saving is allowed only after explicit consent. Turn on the save-on-disconnect consent checkbox first.');
    if (!this.storage) throw new Error('No local storage is available in this browser.');
    if (this._knowledge && !this.state.localAnalysis) this.state.localAnalysis = runLocalAnalysis(this.state, this._knowledge, this._assets, buildEvidence(this.state));
    const report = this.buildReport();
    const saved = { id: this.state.id, savedAt: nowIso(), auto: Boolean(auto), consent: true, report };
    let list = [];
    try { const raw = this.storage.getItem(STORAGE_KEY); list = raw ? JSON.parse(raw) : []; } catch (err) { list = []; }
    if (!Array.isArray(list)) list = [];
    list = list.filter((s) => s && s.id !== saved.id).slice(-9);
    list.push(saved);
    this.storage.setItem(STORAGE_KEY, JSON.stringify(list));
    this.state.savedStatus = { at: saved.savedAt, auto: Boolean(auto) };
    this.state.lastSavedAt = saved.savedAt;
    this._log('Session saved locally with explicit consent' + (auto ? ' on disconnect.' : '.'));
    this._emit('saved');
    return saved;
  }

  listSavedSessions() {
    if (!this.storage) return [];
    try { const raw = this.storage.getItem(STORAGE_KEY); const list = raw ? JSON.parse(raw) : []; return Array.isArray(list) ? list : []; } catch (err) { return []; }
  }

  deleteSavedSession(id) {
    if (!this.storage) return [];
    const list = this.listSavedSessions().filter((s) => s && s.id !== id);
    this.storage.setItem(STORAGE_KEY, JSON.stringify(list));
    this._emit('saved');
    return list;
  }

  clearSavedSessions() {
    if (this.storage) this.storage.removeItem(STORAGE_KEY);
    this._emit('saved');
  }

  buildReport() {
    const local = this.state.localAnalysis || (this._knowledge ? runLocalAnalysis(this.state, this._knowledge, this._assets, buildEvidence(this.state)) : null);
    return buildSessionReport(this.state, local, this.state.ai && this.state.ai.analysis ? this.state.ai.analysis : null, this.state.ai ? {
      status: this.state.ai.status, provider: this.state.ai.provider, model: this.state.ai.model, generatedAt: this.state.ai.generatedAt, note: this.state.ai.note,
    } : null);
  }

  reportMarkdown() {
    return reportToMarkdown(this.buildReport());
  }

  close() {
    this._stopPolling();
    this.elm.detach();
    this._clients = null;
  }
}

export { STORAGE_KEY, MIN_CLEAR_VOLTAGE };
