import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { DiagnosticSession } from '../../OBD_DIAGNOSTICS_PREP/app/core/session.mjs';
import { OnlineError } from '../../OBD_DIAGNOSTICS_PREP/app/core/online.mjs';
import { clearDatasetCache } from '../../OBD_DIAGNOSTICS_PREP/app/core/datasets.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const APP_DIR = path.resolve(HERE, '../../OBD_DIAGNOSTICS_PREP/app');

class MemoryStorage {
  constructor() { this.map = new Map(); }
  getItem(k) { return this.map.has(k) ? this.map.get(k) : null; }
  setItem(k, v) { this.map.set(k, String(v)); }
  removeItem(k) { this.map.delete(k); }
}

const localFetch = async (url) => {
  const file = path.resolve(APP_DIR, String(url));
  const text = await readFile(file, 'utf8');
  return { ok: true, status: 200, text: async () => text, json: async () => JSON.parse(text) };
};

function makeOnline(overrides = {}) {
  return {
    health: async () => ({ ok: true, ai: { configuredOnServer: false } }),
    decodeVin: async () => ({
      ok: true,
      decoded: { Make: 'Honda', Model: 'Accord', ModelYear: '2003', ErrorCode: '0' },
      source: { id: 'nhtsa-vpic', title: 'NHTSA vPIC VIN decode', url: 'https://vpic.nhtsa.dot.gov/api/vehicles/DecodeVinValuesExtended/TEST?format=json', provider: 'NHTSA vPIC', retrievedAt: new Date().toISOString() },
      retrievedAt: new Date().toISOString(),
      note: null,
    }),
    analyze: async () => { throw new OnlineError('AI_KEY_MISSING', 'Online AI is not configured.'); },
    retrieveKnowledge: async (payload) => ({
      ok: true, online: true, query: payload.query, retrievedAt: new Date().toISOString(),
      providers: [{ id: 'mock', status: 'ok', note: 'mock retrieval for unit test only' }],
      sources: [{ id: 'mock-source', title: 'Mock online source', url: 'https://example.org/obd', provider: 'Mock provider', retrievedAt: new Date().toISOString(), snippet: 'Mock test source', licence: 'Test fixture' }],
      warnings: [], note: 'Mock retrieval for this unit test only, not a live provider result.',
    }),
    ...overrides,
  };
}

async function connectedSession(online = makeOnline(), storage = new MemoryStorage()) {
  clearDatasetCache();
  const session = new DiagnosticSession({ storage, fetchImpl: localFetch, online, isHidden: () => false });
  await session.loadReferenceData();
  await session.connect({ transportId: 'simulator' });
  return session;
}

test('session reads identity, DTCs, live data and freeze frames from the labelled simulator', async () => {
  const storage = new MemoryStorage();
  const session = await connectedSession(makeOnline(), storage);
  try {
    const st = session.getState();
    assert.equal(st.status, 'connected');
    assert.equal(st.transport.isSimulator, true);
    assert.match(st.transport.label, /not a vehicle/i);
    assert.equal(st.vehicle.vin, 'S1MULAT0R00000017');
    assert.equal(st.vehicle.vinSource, 'ecu_mode09_pid02');
    assert.equal(st.vehicle.calid, 'SIMCALID00000001');
    assert.ok(st.supportedPids.includes('0C'));
    assert.deepEqual(st.dtcs.stored.codes, ['P0300']);
    assert.deepEqual(st.dtcs.pending.codes, []);
    assert.ok(st.freezeFrames.frames.some((f) => f.ok && f.readings.some((r) => r.pid === '0C')));
    assert.ok(Object.values(st.live).some((r) => r.samples.length > 0));
    assert.ok(st.localAnalysis);
    assert.ok(st.localAnalysis.hypotheses.length > 0);
    assert.ok(st.localAnalysis.hypotheses.every((h) => h.confirmed === false));
    assert.equal(st.localAnalysis.summary.confirmedFaults, 0);
    const report = session.buildReport();
    assert.equal(report.hardwareValidation.status, 'simulator_only');
    assert.equal(report.hardwareValidation.performed, false);
    assert.ok(report.limitations.some((l) => /simulator/i.test(l)));
    assert.equal(report.vehicleIdentity.vin, 'S1MULAT0R00000017');
  } finally {
    await session.disconnect();
  }
});

test('disconnect clears ephemeral vehicle identity and live data; nothing is saved without consent', async () => {
  const storage = new MemoryStorage();
  const session = await connectedSession(makeOnline(), storage);
  await session.disconnect();
  const st = session.getState();
  assert.equal(st.status, 'disconnected');
  assert.equal(st.vehicle, null);
  assert.equal(st.dtcs, null);
  assert.deepEqual(st.live, {});
  assert.equal(st.localAnalysis, null);
  assert.equal(st.transport, null);
  assert.equal(session.listSavedSessions().length, 0);
  assert.equal(storage.map.size, 0);
  assert.equal(st.lastDisconnect.ephemeralCleared, true);
  assert.equal(st.lastDisconnect.savedWithConsent, false);
});

test('explicit save consent stores a local snapshot and never stores an AI key', async () => {
  const storage = new MemoryStorage();
  const session = await connectedSession(makeOnline(), storage);
  session.setConsent(true);
  session.setAiToken({ apiKey: 'sk-test-secret-value', baseUrl: 'https://api.openai.com/v1', model: 'test-model' });
  assert.equal(storage.map.size, 0);
  await session.disconnect();
  const list = session.listSavedSessions();
  assert.equal(list.length, 1);
  assert.equal(list[0].consent, true);
  assert.equal(list[0].auto, true);
  assert.equal(list[0].report.vehicleIdentity.vin, 'S1MULAT0R00000017');
  assert.equal(list[0].report.hardwareValidation.status, 'simulator_only');
  assert.equal(JSON.stringify(list).includes('sk-test-secret-value'), false, 'AI key must not be written to saved history');
  assert.equal(session.getState().vehicle, null);
  const id = list[0].id;
  session.deleteSavedSession(id);
  assert.equal(session.listSavedSessions().length, 0);
});

test('online AI failure is explicit, keeps local triage, and invalid confirmed=true requires a recorded test', async () => {
  const online = makeOnline();
  const session = await connectedSession(online, new MemoryStorage());
  try {
    await assert.rejects(() => session.analyzeOnline(), (err) => err.code === 'AI_KEY_MISSING');
    assert.equal(session.getState().ai.status, 'key_missing');
    assert.equal(session.getState().ai.analysis, null);
    assert.ok(session.getState().localAnalysis);

    session.online = makeOnline({
      analyze: async () => ({
        analysis: {
          summary: 'P0300 is reported; a coil or ignition test is suggested.',
          abnormalities: [],
          hypotheses: [{ title: 'Ignition misfire possibility', dtcCode: 'P0300', cause: 'Ignition coil misfire possible', confidence: 0.5, confirmed: true, evidence: ['ev-dtc-stored-P0300'] }],
          nextTests: [], repairPlan: [], knowledgeGaps: [], sourcesUsed: [{ id: 'not-a-supplied-source', url: 'https://invented.example/x' }], limitations: [],
        },
        provider: { mode: 'mock', host: 'mock.test' }, model: 'mock-model', generatedAt: new Date().toISOString(),
      }),
    });
    await session.analyzeOnline();
    const ai = session.getState().ai;
    assert.equal(ai.status, 'ok');
    assert.equal(ai.analysis.hypotheses[0].confirmed, false, 'AI must not self-confirm without a measured user test');
    assert.ok(ai.warnings.some((w) => /confirmed without a user-recorded/i.test(w)));
    assert.ok(ai.warnings.some((w) => /source not supplied/i.test(w)));
    assert.equal(ai.analysis.sourcesUsed[0].unverified, true);

    const rec = session.recordConfirmation({ testTitle: 'Compression test', value: 8, unit: 'bar', serviceLimit: '>= 10 bar', confirmsFault: true, dtcCode: 'P0300' });
    assert.equal(rec.by, 'user_recorded');
    assert.ok(session.getState().localAnalysis.hypotheses.filter((h) => h.dtcCode === 'P0300').some((h) => h.confirmed === true));
    assert.ok(session.buildReport().confirmations.length === 1);
  } finally {
    await session.disconnect();
  }
});

test('Mode 04 clear requires typed CLEAR, records pre-clear codes and never marks the vehicle repaired', async () => {
  const session = await connectedSession(makeOnline(), new MemoryStorage());
  try {
    const blocked = await session.clearDtcs({ confirmed: true, typedText: 'NOPE' });
    assert.equal(blocked.ok, false);
    assert.equal(blocked.status, 'BLOCKED');
    assert.deepEqual(session.getState().dtcs.stored.codes, ['P0300']);
    const cleared = await session.clearDtcs({ confirmed: true, typedText: 'CLEAR' });
    assert.equal(cleared.ok, true);
    assert.deepEqual(session.getState().dtcs.stored.codes, []);
    assert.deepEqual(session.getState().dtcs.permanent.codes, ['P0300']);
    assert.equal(session.getState().lastClear.repaired, false);
    assert.deepEqual(session.getState().lastClear.pre.storedCodes, ['P0300']);
    assert.ok(session.getState().actions.some((a) => a.command === '04' && a.confirmedByUser === true));
    const rc = await session.recheck();
    assert.equal(rc.repairedClaim, false);
    assert.equal(rc.storedReturned, false);
    assert.ok(rc.after.permanentCodes.includes('P0300'));
  } finally {
    await session.disconnect();
  }
});

test('live polling stays bounded over repeated cycles and an abrupt transport loss clears ephemeral data', async () => {
  const session = await connectedSession(makeOnline(), new MemoryStorage());
  try {
    session.stopPolling();
    for (let i = 0; i < 130; i += 1) await session.pollOnce();
    const live = session.getState().live;
    assert.ok(live['0C'], 'engine RPM should have samples after the stability cycles');
    assert.ok(live['0C'].samples.length <= 120, 'live history must stay bounded to 120 samples');
    assert.equal(live['0C'].samples.length, 120);
    assert.ok(session.getState().localAnalysis, 'local triage remains available during polling stability cycles');
    // Simulate the OBD adapter being unplugged by the transport event.
    session.transport._emitState({ state: 'disconnected', reason: 'Adapter unplugged' });
    await new Promise((resolve) => setImmediate(resolve));
    await new Promise((resolve) => setImmediate(resolve));
    const st = session.getState();
    assert.equal(st.status, 'disconnected');
    assert.equal(st.vehicle, null);
    assert.equal(st.dtcs, null);
    assert.deepEqual(st.live, {});
    assert.match(st.lastDisconnect.reason, /Adapter unplugged/);
    assert.equal(st.lastDisconnect.ephemeralCleared, true);
  } finally {
    await session.disconnect();
  }
});

test('adapter can reconnect after an abrupt loss but not after an explicit user disconnect', async () => {
  const session = await connectedSession(makeOnline(), new MemoryStorage());
  try {
    session.transport._emitState({ state: 'disconnected', reason: 'Adapter unplugged' });
    await new Promise((resolve) => setImmediate(resolve));
    await new Promise((resolve) => setImmediate(resolve));
    assert.equal(session.getState().status, 'disconnected');
    assert.equal(session.getState().lastDisconnect.canReconnect, true);
    const state = await session.reconnect({ attempts: 2, delayMs: 1 });
    assert.equal(state.status, 'connected');
    assert.equal(state.lastReconnect.status, 'ok');
    assert.equal(state.lastReconnect.attempt, 1);
    assert.equal(state.transport.isSimulator, true);
    assert.equal(state.vehicle.vin, 'S1MULAT0R00000017');
    assert.ok(Object.values(state.live).some((r) => r.samples.length > 0));
    await session.disconnect();
    assert.equal(session.getState().lastDisconnect.canReconnect, false);
    await assert.rejects(() => session.reconnect({ attempts: 1, delayMs: 1 }), /No previous connection is available/);
  } finally {
    await session.disconnect();
  }
});

test('online VIN decode and online knowledge retrieval are only used on request and are labelled', async () => {
  const session = await connectedSession(makeOnline(), new MemoryStorage());
  try {
    const before = session.getState().vehicle;
    assert.equal(before.vinDecoded, null);
    await session.decodeVinOnline();
    assert.equal(session.getState().vehicle.vinDecoded.Make, 'Honda');
    assert.ok(session.getState().vehicle.vinDecodeSource.url.includes('vpic'));
    await session.retrieveKnowledgeOnline();
    const k = session.getState().knowledge;
    assert.equal(k.status, 'ok');
    assert.equal(k.sources.length, 1);
    assert.ok(k.sources[0].retrievedAt);
    assert.equal(k.sources[0].url, 'https://example.org/obd');
    const report = session.buildReport();
    assert.equal(report.onlineKnowledge.sources[0].provider, 'Mock provider');
    assert.equal(report.onlineKnowledge.sources[0].retrievedAt, k.sources[0].retrievedAt);
  } finally {
    await session.disconnect();
  }
});

test('automatic reconnect runs after an unexpected loss and an explicit user disconnect cancels it', async () => {
  const session = await connectedSession(makeOnline(), new MemoryStorage());
  try {
    session.setAutoReconnect({ enabled: true, attempts: 1, delayMs: 5 });
    session.transport._emitState({ state: 'disconnected', reason: 'Adapter unplugged' });
    await new Promise((resolve) => setImmediate(resolve));
    assert.equal(session.getState().status, 'disconnected');
    assert.equal(session.getState().lastDisconnect.canReconnect, true);
    assert.equal(session.getState().autoReconnect.status, 'waiting');
    for (let i = 0; i < 100 && session.getState().status !== 'connected'; i += 1) {
      await new Promise((resolve) => setTimeout(resolve, 10));
    }
    const reconnected = session.getState();
    assert.equal(reconnected.status, 'connected');
    assert.equal(reconnected.lastReconnect.status, 'ok');
    assert.equal(reconnected.autoReconnect.status, 'reconnected');
    assert.equal(reconnected.vehicle.vin, 'S1MULAT0R00000017');
    assert.equal(reconnected.transport.isSimulator, true);

    session.setAutoReconnect({ enabled: true, attempts: 1, delayMs: 5 });
    await session.disconnect();
    assert.equal(session.getState().status, 'disconnected');
    assert.equal(session.getState().lastDisconnect.userInitiated, true);
    assert.equal(session.getState().lastDisconnect.canReconnect, false);
    assert.equal(session.getState().autoReconnect.status, 'idle');
    await new Promise((resolve) => setTimeout(resolve, 40));
    assert.equal(session.getState().status, 'disconnected', 'no automatic reconnect after an explicit user disconnect');
    await assert.rejects(() => session.reconnect({ attempts: 1, delayMs: 1 }), /No previous connection is available/);
  } finally {
    await session.disconnect();
  }
});
