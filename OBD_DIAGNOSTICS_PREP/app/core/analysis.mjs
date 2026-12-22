// Local, deterministic evidence triage. This is NOT the online AI model.
// It runs entirely in the browser on observed ECU/live evidence and the generic
// DTC knowledge base. Every cause stays possible unless the user records a
// confirmation test with a measured value and service limit.

import { DEFAULT_LIVE_PIDS, PID_DEFS, pidName } from './pids.mjs';
import { enhanceLocalAnalysis, evidenceConfidence, assessDtcSeverity, buildDecisionTree } from './diagnostics.mjs';

function round(n, places = 2) {
  if (!Number.isFinite(n)) return n;
  const f = 10 ** places;
  return Math.round(n * f) / f;
}

export function liveSummary(live) {
  const out = {};
  for (const [pid, rec] of Object.entries(live || {})) {
    const values = Array.isArray(rec.samples) ? rec.samples.filter((s) => s && Number.isFinite(s.value)).map((s) => s.value) : [];
    if (!values.length) {
      out[pid] = { pid, name: pidName(pid), supported: rec.supported !== false, samples: 0, latest: null, stale: true, at: rec.at || null, note: 'No numeric samples yet' };
      continue;
    }
    const latest = values[values.length - 1];
    const min = Math.min(...values);
    const max = Math.max(...values);
    const avg = values.reduce((a, b) => a + b, 0) / values.length;
    out[pid] = {
      pid,
      name: rec.name || pidName(pid),
      unit: rec.unit || null,
      supported: rec.supported !== false,
      samples: values.length,
      latest: round(latest, 3),
      min: round(min, 3),
      max: round(max, 3),
      avg: round(avg, 3),
      range: round(max - min, 3),
      trend: values.length >= 2 ? (values[values.length - 1] - values[values.length - 2] > 0 ? 'rising' : values[values.length - 1] - values[values.length - 2] < 0 ? 'falling' : 'flat') : 'unknown',
      stale: rec.stale === true,
      at: rec.at || null,
      raw: rec.raw || null,
      display: rec.display || null,
      extra: rec.extra || null,
      lastStatus: rec.lastStatus || null,
      note: rec.note || null,
    };
  }
  return out;
}

export function buildEvidence(session) {
  const live = liveSummary(session.live || {});
  const evidence = {
    sessionId: session.id,
    createdAt: session.createdAt,
    now: new Date().toISOString(),
    transport: session.transport ? {
      kind: session.transport.kind,
      label: session.transport.label,
      isSimulator: Boolean(session.transport.isSimulator),
      adapterIdentity: session.transport.adapterIdentity || null,
      baudRate: session.transport.baudRate || null,
      deviceName: session.transport.deviceName || session.transport.portInfo ? (session.transport.deviceName || session.transport.portInfo) : null,
    } : null,
    connection: {
      status: session.status,
      voltage: session.voltage ?? null,
      protocol: session.protocol || null,
      protocolRaw: session.protocolRaw || null,
      initSteps: session.initSteps || [],
    },
    vehicle: session.vehicle ? {
      vin: session.vehicle.vin || null,
      vinSource: session.vehicle.vinSource || 'unavailable',
      vinDecoded: session.vehicle.vinDecoded || null,
      vinDecodeSource: session.vehicle.vinDecodeSource || null,
      calid: session.vehicle.calid || null,
      cvn: session.vehicle.cvn || null,
      ecuName: session.vehicle.ecuName || null,
      ecuIdentitySources: session.vehicle.ecuIdentitySources || [],
      userNote: session.vehicle.userNote || null,
      note: session.vehicle.note || null,
    } : null,
    supportedPids: session.supportedPids || [],
    modes: session.modes || null,
    dtcs: session.dtcs ? {
      readAt: session.dtcs.readAt,
      stored: session.dtcs.stored,
      pending: session.dtcs.pending,
      permanent: session.dtcs.permanent,
    } : null,
    freezeFrames: session.freezeFrames || { frames: [] },
    live,
    liveMeta: session.liveMeta || null,
    knowledgeSources: session.knowledge && Array.isArray(session.knowledge.sources) ? session.knowledge.sources : [],
    confirmations: session.confirmations || [],
    actions: (session.actions || []).map((a) => ({ at: a.at, type: a.type, command: a.command, status: a.status, confirmedByUser: a.confirmedByUser, summary: a.summary })),
    rechecks: session.rechecks || [],
    limitations: [
      'Only evidence observed from the connected ECU and live PIDs is listed as ECU evidence.',
      'Generic DTC definitions and generic tests come from the repository generic knowledge base; they are not OEM service information.',
      'No cause is confirmed unless a user-recorded test with a measured value and a service limit is present.',
      'Clearing a DTC is not a repair. A permanent code may remain until the ECU confirms the repair.',
    ],
  };
  return evidence;
}

export function flattenEvidenceIndex(evidence) {
  const index = [];
  const add = (id, type, summary, at = null) => index.push({ id, type, summary, at });
  add('ev-connection', 'connection', 'Adapter, protocol and voltage session record', evidence.now);
  if (evidence.vehicle) add('ev-vehicle', 'vehicle', evidence.vehicle.vin ? 'VIN/CALID/CVN/ECU name read from ECU' : 'ECU identity read; VIN not available', evidence.vehicle.readAt || null);
  for (const [pid, s] of Object.entries(evidence.live || {})) {
    if (s.samples > 0) add('ev-live-' + pid, 'live', `PID 0x${pid} ${s.name}: latest ${s.latest}${s.unit ? ' ' + s.unit : ''}, ${s.samples} samples, range ${s.range}${s.unit ? ' ' + s.unit : ''}`, s.at);
  }
  for (const [mode, label] of [['stored', 'stored DTCs'], ['pending', 'pending DTCs'], ['permanent', 'permanent DTCs']]) {
    const m = evidence.dtcs && evidence.dtcs[mode];
    if (m && Array.isArray(m.codes)) {
      for (const code of m.codes) add('ev-dtc-' + mode + '-' + code, 'dtc', `Mode ${m.mode} ${label}: ${code}`, m.at || evidence.dtcs.readAt);
    }
  }
  for (const frame of (evidence.freezeFrames && evidence.freezeFrames.frames) || []) {
    if (frame && frame.ok) add('ev-freeze-' + (frame.requestedFor || frame.dtc || 'frame'), 'freeze', `Freeze frame for ${frame.requestedFor || frame.dtc}: ${(frame.readings || []).filter((r) => r.ok).length} readings`, frame.at);
  }
  if (evidence.confirmations && evidence.confirmations.length) {
    add('ev-confirmation', 'confirmation', `${evidence.confirmations.length} user-recorded measured test(s) with a service limit`, evidence.confirmations[evidence.confirmations.length - 1].at);
  }
  return index;
}

function addSafe(list, item) { if (item) list.push(item); }

function hasPid(live, pid) { return !!(live[pid] && live[pid].samples > 0); }

function findAnomalies(live, pic) {
  const out = [];
  const v = (pid) => (hasPid(live, pid) ? live[pid].latest : null);
  const coolant = v('05');
  if (coolant != null && coolant >= 105) {
    out.push({ id: 'att-coolant-high', title: 'Coolant temperature is high', pid: '05', value: coolant, unit: '°C', attention: coolant >= 115 ? 'high' : 'caution', threshold: '>= 105 °C attention threshold (generic)', note: 'Stop adding load if it climbs; this is an attention threshold, not a diagnosis. Compare with the OEM service data for this engine.' });
  }
  const voltage = v('42') ?? (pic ? pic.voltage : null);
  if (voltage != null && voltage < 12.0) {
    out.push({ id: 'att-voltage-low', title: 'Control module voltage is below the clear threshold', pid: '42', value: voltage, unit: 'V', attention: voltage < 11.5 ? 'high' : 'caution', threshold: '< 12.0 V attention threshold (generic)', note: 'Check charging/battery condition. DTC clear is blocked below 12.0 V so a low-voltage clear does not erase codes by accident. Not a diagnosis.' });
  }
  for (const [pid, label] of [['06', 'Short term fuel trim bank 1'], ['07', 'Long term fuel trim bank 1'], ['08', 'Short term fuel trim bank 2'], ['09', 'Long term fuel trim bank 2']]) {
    const value = v(pid);
    if (value != null && Math.abs(value) >= 15) {
      out.push({ id: 'att-trim-' + pid, title: label + ' is outside a generic range', pid, value, unit: '%', attention: Math.abs(value) >= 25 ? 'high' : 'caution', threshold: '|trim| >= 15 % attention threshold (generic)', note: 'A fuel-trim reading is a clue to check air/fuel metering, not proof of a component failure. Confirm with the vehicle OEM data and a guided test.' });
    }
  }
  const rpm = v('0C');
  const maf = v('10');
  if (rpm != null && maf != null && rpm >= 1500 && maf < 2.0) {
    out.push({ id: 'att-maf-low', title: 'MAF reading is low for the reported engine speed', pid: '10', value: maf, unit: 'g/s', attention: 'caution', threshold: 'RPM >= 1500 and MAF < 2.0 g/s heuristic', note: 'A generic heuristic to prompt inspection, not a diagnosis. Verify against OEM data and an intake/MAP check.' });
  }
  for (const pid of ['14', '15', '16', '17', '18', '19', '1A', '1B']) {
    const s = live[pid];
    if (s && s.samples >= 5 && s.supported && s.range != null && s.range < 0.05) {
      out.push({ id: 'att-o2-flat-' + pid, title: 'O2 signal ' + pid + ' has been nearly flat', pid, value: s.latest, unit: 'V', attention: 'info', threshold: 'range < 0.05 V over >= 5 samples', note: 'A stationary O2 signal can be normal at idle or a sensor/response clue. This is an observation for a guided test, not a diagnosis.' });
    }
  }
  if (pic && pic.dtcCount != null && pic.mil) {
    out.push({ id: 'att-mil-on', title: 'MIL reported on by PID 01', pid: '01', value: pic.dtcCount, unit: 'stored DTC count', attention: 'caution', threshold: 'PID 01 monitor-status byte', note: 'MIL status is reported by the ECU; it does not identify a failed component.' });
  }
  return out;
}

function procedureTests(rel, procedures) {
  const tests = [];
  const ids = (rel && rel.procedure_ids) || [];
  for (const id of ids) {
    const p = procedures.get(id);
    if (!p) continue;
    for (const t of p.tests || []) {
      tests.push({
        title: t.test || 'Guided test',
        procedureId: p.procedure_id,
        how: (p.steps || []).join(' '),
        obdRequest: t.obd_services && t.obd_services.length ? t.obd_services.map((svc) => 'Mode ' + svc).join(', ') + (t.pids && t.pids.length ? ' / PID ' + t.pids.join(', ') : '') : 'No OBD request specified in the generic procedure.',
        expected: t.expected || 'Record the measured value and compare with the service limit.',
        pids: t.pids || [],
        services: t.obd_services || [],
        requiresConfirmation: false,
        source: 'generic KB procedure ' + p.procedure_id,
      });
    }
  }
  return tests;
}

function runLocalAnalysisCore(session, knowledge, assetIndex, evidence = buildEvidence(session)) {
  const live = evidence.live || {};
  const picPid = live['01'];
  const pic = picPid && picPid.samples > 0 ? { mil: Boolean(picPid.extra && picPid.extra.mil), dtcCount: picPid.extra ? picPid.extra.dtcCount : null } : null;
  const anomalies = findAnomalies(live, pic);
  const active = [];
  const addMode = (mode, label) => {
    const m = evidence.dtcs && evidence.dtcs[mode];
    if (m && Array.isArray(m.codes)) for (const code of m.codes) active.push({ code, mode, label });
  };
  addMode('stored', 'stored'); addMode('pending', 'pending'); addMode('permanent', 'permanent');
  const uniqueCodes = [...new Map(active.map((a) => [a.code, { code: a.code, statuses: active.filter((x) => x.code === a.code) }])).values()];
  const hypotheses = [];
  const nextTests = [];
  const repairPlan = [];
  const observations = [];

  for (const item of active) {
    observations.push({ id: 'obs-dtc-' + item.mode + '-' + item.code, type: 'ecu', code: item.code, text: 'Mode ' + (item.mode === 'stored' ? '03' : item.mode === 'pending' ? '07' : '0A') + ' reported ' + item.code + ' as ' + item.label + '.', at: evidence.dtcs ? evidence.dtcs.readAt : null });
  }
  for (const a of anomalies) observations.push({ id: 'obs-' + a.id, type: 'attention', pid: a.pid, text: a.title + ' (' + a.value + (a.unit ? ' ' + a.unit : '') + '). ' + a.note, at: new Date().toISOString() });
  for (const c of evidence.confirmations || []) observations.push({ id: 'obs-confirm-' + (c.id || c.at), type: 'confirmation', text: 'User-recorded test: ' + (c.testTitle || 'test') + ' — measured ' + c.value + (c.unit ? ' ' + c.unit : '') + ' vs limit ' + c.serviceLimit + ' — ' + (c.confirmsFault ? 'confirms hypothesis' : 'does not confirm fault'), at: c.at });

  let rank = 0;
  for (const item of uniqueCodes) {
    const primary = item.statuses.find((s) => s.mode === 'stored') || item.statuses[0];
    const dtcEvidenceIds = item.statuses.map((s) => 'ev-dtc-' + s.mode + '-' + item.code);
    const dtcStatusText = item.statuses.map((s) => s.label).join(', ');
    const rec = knowledge.byCode.get(item.code);
    const rel = knowledge.relByCode.get(item.code);
    const relatedPids = (rel && rel.sensor_pids) || [];
    const relatedLive = relatedPids.filter((p) => hasPid(live, p));
    const freeze = ((evidence.freezeFrames && evidence.freezeFrames.frames) || []).find((f) => f && (f.requestedFor === item.code || f.dtc === item.code || f.frameDtc === item.code));
    if (!rec) {
      hypotheses.push({
        rank: ++rank,
        title: item.code + ' — no generic knowledge-base record',
        dtcCode: item.code,
        dtcStatus: dtcStatusText,
        system: rel ? rel.system : null,
        component: null,
        cause: 'The generic knowledge base has no record for this code. No cause is invented here.',
        likelihood: 'possible',
        classification: 'INSUFFICIENT_EVIDENCE',
        classificationModel: 'local-evidence-v2',
        classificationBasis: { dtcStatuses: dtcStatusText, freezeFrameAvailable: Boolean(freeze && freeze.ok), relatedLivePidSamples: relatedLive.length, corroboratingAnomaly: false, userConfirmationTest: false, contradictingEvidenceCount: 0, note: 'No generic cause is recorded and no user measured test is recorded.' },
        supportingEvidence: dtcEvidenceIds,
        contradictingEvidence: [],
        evidence: dtcEvidenceIds,
        confirmingTest: 'Check the OEM definition for this code and record a measured test before assigning a cause.',
        evidenceGaps: ['No generic DTC definition recorded', 'No vehicle-specific measured test recorded'],
        confirmed: false,
        sourceReferences: [],
        source: 'local triage',
      });
      continue;
    }
    const causes = (rec.possible_causes || []).slice(0, 5);
    if (!causes.length) {
      hypotheses.push({
        rank: ++rank,
        title: rec.description + ' (' + item.code + ')',
        dtcCode: item.code,
        dtcStatus: dtcStatusText,
        system: rec.system || null,
        subsystem: rec.subsystem || null,
        component: (rec.related_components || [])[0] ? rec.related_components[0].name : null,
        cause: 'The generic record lists no causes; a guided test is needed before a cause can be named.',
        likelihood: 'possible',
        classification: 'INSUFFICIENT_EVIDENCE',
        classificationModel: 'local-evidence-v2',
        classificationBasis: { dtcStatuses: dtcStatusText, freezeFrameAvailable: Boolean(freeze && freeze.ok), relatedLivePidSamples: relatedLive.length, corroboratingAnomaly: false, userConfirmationTest: false, contradictingEvidenceCount: 0, note: 'The generic record lists no cause and no user measured test is recorded.' },
        supportingEvidence: dtcEvidenceIds,
        contradictingEvidence: [],
        evidence: dtcEvidenceIds,
        confirmingTest: 'Use the generic procedure and record a measured value against a service limit.',
        evidenceGaps: ['No generic cause recorded'],
        confirmed: false,
        sourceReferences: (rec.source_refs || rec.source_ids || []).slice(0, 6),
        source: 'local triage / ' + rec.code,
      });
    }
    for (const cause of causes) {
      const evidenceIds = [...dtcEvidenceIds];
      if (freeze && freeze.ok) evidenceIds.push('ev-freeze-' + (freeze.requestedFor || item.code));
      for (const p of relatedLive) evidenceIds.push('ev-live-' + p);
      const match = (evidence.confirmations || []).find((c) => c && c.confirmsFault === true && Number.isFinite(Number(c.value)) && c.serviceLimit != null && String(c.serviceLimit).trim() !== '' && (!c.dtcCode || c.dtcCode === item.code));
      const correlatedAnomaly = anomalies.some((a) => relatedPids.includes(a.pid));
      const classificationBasis = {
        dtcStatuses: dtcStatusText,
        freezeFrameAvailable: Boolean(freeze && freeze.ok),
        relatedLivePidSamples: relatedLive.length,
        corroboratingAnomaly: correlatedAnomaly,
        userConfirmationTest: Boolean(match),
        contradictingEvidenceCount: 0,
        note: 'Evidence classification is based on the observed DTC status, freeze-frame/live/related evidence and any user-recorded measured test. It is not a numerical confidence percentage.',
      };
      let classification = 'INSUFFICIENT_EVIDENCE';
      if (match) classification = 'CONFIRMED';
      else if (freeze && freeze.ok && relatedLive.length >= 2) classification = 'STRONGLY_SUPPORTED';
      else if ((freeze && freeze.ok) || relatedLive.length > 0 || correlatedAnomaly) classification = 'POSSIBLE';
      const supportingEvidence = match ? [...evidenceIds, 'ev-confirmation'] : evidenceIds;
      const contradictingEvidence = [];
      const gaps = [];
      if (!freeze || !freeze.ok) gaps.push('No freeze frame was captured for this code.');
      if (!relatedLive.length) gaps.push('No related live PID was sampled.');
      if (!match) gaps.push('No user-recorded test with a measured value and service limit yet.');
      hypotheses.push({
        rank: ++rank,
        title: rec.description + ' — ' + item.code,
        dtcCode: item.code,
        dtcStatus: dtcStatusText,
        system: rec.system || null,
        subsystem: rec.subsystem || null,
        component: (rec.related_components || []).find((c) => (cause.cause || '').toLowerCase().split(/\s+/).some((w) => w.length > 4 && String(c.name || '').toLowerCase().includes(w)))?.name || (rec.related_components || [])[0]?.name || null,
        cause: cause.cause,
        likelihood: match ? 'likely' : 'possible',
        classification,
        classificationModel: 'local-evidence-v2',
        classificationBasis,
        supportingEvidence,
        contradictingEvidence,
        evidence: supportingEvidence,
        confirmingTest: match ? match.testTitle + ' — measured ' + match.value + (match.unit ? ' ' + match.unit : '') + ' vs ' + match.serviceLimit : (cause.note || 'Perform a guided test and record the measured value against the service limit.'),
        evidenceGaps: gaps,
        confirmed: Boolean(match),
        confirmationNote: match ? 'Confirmed by a user-recorded measured test in this session.' : 'Possible cause — not confirmed.',
        sourceReferences: (rec.source_refs || rec.source_ids || []).slice(0, 6),
        source: 'generic KB ' + rec.code + '; local triage',
      });
    }
    const tests = procedureTests(rel, knowledge.procedures);
    for (const t of tests.slice(0, 4)) {
      nextTests.push({ ...t, forCode: item.code, requiresConfirmation: false });
    }
    nextTests.push({
      title: 'Record a confirmation test for ' + item.code,
      forCode: item.code,
      how: (rec.possible_causes || [])[0]?.note || 'Run the guided test named by the generic procedure and the OEM service data.',
      obdRequest: relatedPids.length ? 'Mode 01 / Mode 02 for PID ' + relatedPids.join(', ') : 'Use the generic procedure; no PID is named for this code.',
      expected: 'Measured value compared with the vehicle-specific service limit. A pass/fail decision must be recorded by the user, not inferred by the app.',
      requiresConfirmation: true,
      source: 'local triage',
    });
    const component = (rec.related_components || [])[0];
    const procedure = ((rel && rel.procedure_ids) || []).map((id) => knowledge.procedures.get(id)).find(Boolean);
    if (component || procedure) {
      repairPlan.push({
        forHypothesis: hypotheses.filter((h) => h.dtcCode === item.code).map((h) => h.rank),
        title: 'Inspect and verify: ' + rec.description + ' (' + item.code + ')',
        component: component ? component.name : null,
        componentCategory: component ? component.component_category : null,
        evidence: [...dtcEvidenceIds],
        confirmingTest: procedure && procedure.tests && procedure.tests[0] ? procedure.tests[0].test : 'Record a measured test against the OEM service limit.',
        toolsSkills: procedure && procedure.steps ? procedure.steps : ['Hand tools and the OEM service procedure; no repair is confirmed by this app.'],
        repairMethod: procedure && procedure.steps ? procedure.steps.join(' ') : 'Follow the OEM diagnostic procedure. Clear codes only after the repair and a recheck; clearing alone is not a repair.',
        drivingRisk: anomalies.some((a) => a.attention === 'high') ? 'medium' : 'unknown',
        drivingRiskReason: anomalies.some((a) => a.attention === 'high') ? 'A high attention threshold is active; limit load until checked. This is not a diagnosis.' : 'No driving-risk claim can be made without vehicle-specific data and the OEM procedure.',
        expectedResult: 'Post-repair recheck should show whether the DTC returns and whether the measured value returns to the service limit. A clear alone is not proof.',
        requiresConfirmation: true,
        source: 'generic KB / local triage',
      });
    }
  }

  // If the ECU was read but returned no codes, keep that fact separate from
  // "not supported / no data" and do not invent a fault.
  const dtcReadState = evidence.dtcs ? {
    stored: evidence.dtcs.stored ? evidence.dtcs.stored.status : 'not read',
    pending: evidence.dtcs.pending ? evidence.dtcs.pending.status : 'not read',
    permanent: evidence.dtcs.permanent ? evidence.dtcs.permanent.status : 'not read',
  } : null;
  const missing = [];
  if (!evidence.connection || evidence.connection.status !== 'connected') missing.push('No live adapter session is connected; no ECU evidence exists yet.');
  if (evidence.vehicle && !evidence.vehicle.vin) missing.push('VIN was not returned by the ECU (Mode 09 PID 02).');
  if (evidence.vehicle && !evidence.vehicle.vinDecoded) missing.push('Online VIN decode has not been requested or did not return a result.');
  if (evidence.dtcs && evidence.dtcs.stored && evidence.dtcs.stored.status === 'NO DATA') missing.push('Mode 03 returned NO DATA; stored codes are unknown, not zero.');
  if (evidence.dtcs && evidence.dtcs.pending && evidence.dtcs.pending.supported == null) missing.push('Mode 07 returned ' + evidence.dtcs.pending.status + '; pending codes are unknown or unsupported, not zero.');
  if (evidence.dtcs && evidence.dtcs.permanent && evidence.dtcs.permanent.supported == null) missing.push('Mode 0A returned ' + evidence.dtcs.permanent.status + '; permanent codes are unknown or unsupported, not zero.');
  if (!((evidence.freezeFrames && evidence.freezeFrames.frames) || []).some((f) => f && f.ok)) missing.push('No freeze frame was returned.');
  if (!evidence.knowledgeSources || !evidence.knowledgeSources.length) missing.push('Online technical sources have not been retrieved in this session.');
  if (!evidence.confirmations || !evidence.confirmations.length) missing.push('No user-recorded confirmation test with a measured value and service limit.');

  const classificationOrder = { CONFIRMED: 4, STRONGLY_SUPPORTED: 3, POSSIBLE: 2, INSUFFICIENT_EVIDENCE: 1 };
  hypotheses.sort((a, b) => (classificationOrder[b.classification] - classificationOrder[a.classification]) || ((b.supportingEvidence || []).length - (a.supportingEvidence || []).length) || a.rank - b.rank);
  hypotheses.forEach((h, i) => { h.rank = i + 1; });
  const classificationCounts = { CONFIRMED: 0, STRONGLY_SUPPORTED: 0, POSSIBLE: 0, INSUFFICIENT_EVIDENCE: 0 };
  for (const h of hypotheses) classificationCounts[h.classification] = (classificationCounts[h.classification] || 0) + 1;

  const sorted = [];
  for (const h of hypotheses) {
    // Existing ranks are re-assigned above; repairPlan refers to original ranks
    // only before sorting, so rebuild its references by DTC code below.
    sorted.push(h);
  }
  for (const p of repairPlan) p.forHypothesis = hypotheses.filter((h) => p.title.includes('(' + h.dtcCode + ')') || h.component === p.component).map((h) => h.rank);

  const rootCause = {
    status: classificationCounts.CONFIRMED > 0 ? 'confirmed_by_user_recorded_test' : hypotheses.length ? 'possible_hypotheses_only' : active.length ? 'dtc_present_no_hypothesis' : 'no_confirmed_root_cause',
    summary: hypotheses.length
      ? (classificationCounts.CONFIRMED > 0
        ? 'At least one cause is CONFIRMED by a user-recorded measured test; other causes remain hypotheses with their evidence classification.'
        : 'All causes remain hypotheses; a cause becomes CONFIRMED only when a user-recorded measured test with a service limit is recorded. Classifications use evidence levels, not numerical confidence percentages.')
      : active.length
        ? 'DTC evidence is present but no generic hypothesis could be formed.'
        : evidence.connection && evidence.connection.status === 'connected'
          ? 'The ECU has been read; no DTCs were reported in the answered modes. No fault is invented.'
          : 'No ECU session is connected, so no root cause is claimed.',
    confirmed: classificationCounts.CONFIRMED > 0,
    leadingHypotheses: hypotheses.slice(0, 3).map((h) => ({ rank: h.rank, title: h.title, cause: h.cause, classification: h.classification, supportingEvidence: h.supportingEvidence, contradictingEvidence: h.contradictingEvidence, confirmed: h.confirmed })),
  };

  const abnormalCheck = anomalies.length ? 'attention_threshold_active' : 'no_generic_threshold_triggered';
  const summary = {
    activeDtcCodes: uniqueCodes.map((c) => c.code),
    activeCounts: { stored: active.filter((a) => a.mode === 'stored').length, pending: active.filter((a) => a.mode === 'pending').length, permanent: active.filter((a) => a.mode === 'permanent').length },
    observations: observations.length,
    anomalies: anomalies.length,
    hypotheses: hypotheses.length,
    classificationCounts,
    confirmedFaults: classificationCounts.CONFIRMED,
    rootCauseStatus: rootCause.status,
    dtcReadState,
    liveSampleCount: Object.values(live).reduce((n, s) => n + s.samples, 0),
    abnormalCheck,
  };

  return {
    mode: 'local_rule_based_triage',
    label: 'Local rule-based triage — not the online AI model',
    generatedAt: new Date().toISOString(),
    evidenceIndex: flattenEvidenceIndex(evidence),
    summary,
    observations,
    abnormalities: anomalies.map((a) => ({
      id: a.id,
      title: a.title,
      detail: a.note,
      attention: a.attention,
      evidenceIds: ['ev-live-' + a.pid],
      threshold: a.threshold,
      pid: a.pid,
      value: a.value,
      unit: a.unit,
    })),
    hypotheses,
    nextTests,
    repairPlan,
    rootCause,
    knowledgeGaps: missing,
    dtcRecordsUsed: uniqueCodes.map((c) => ({ code: c.code, found: knowledge.byCode.has(c.code), description: knowledge.byCode.get(c.code)?.description || null })),
    limitations: [
      'This local triage is not the online AI model and does not retrieve new sources.',
      'Generic attention thresholds are not OEM service limits and are not a diagnosis.',
      'Possible causes come from the generic knowledge base; they remain unconfirmed.',
      'No floor or vehicle profile is preloaded; all live evidence above came from the connected ECU or the explicitly labelled simulator.',
    ],
  };
}

const ALLOWED_ATTENTION = new Set(['info', 'caution', 'high']);
const ALLOWED_RISK = new Set(['low', 'medium', 'high', 'unknown']);

function asStringArray(value) { return Array.isArray(value) ? value.filter((x) => typeof x === 'string' && x.trim()).map((x) => x.trim()) : []; }
function asText(value, fallback = '') { return typeof value === 'string' && value.trim() ? value.trim() : fallback; }

function validateAiAnalysisCore(raw, evidence) {
  const warnings = [];
  if (!raw || typeof raw !== 'object' || Array.isArray(raw)) return { ok: false, error: 'AI response was not a JSON object', warnings };
  const evidenceIds = new Set(flattenEvidenceIndex(evidence).map((e) => e.id));
  const sourceRefs = new Map();
  for (const s of evidence.knowledgeSources || []) {
    if (s && (s.id || s.url)) sourceRefs.set(s.id || s.url, s);
    if (s && s.id) sourceRefs.set(s.id, s);
    if (s && s.url) sourceRefs.set(s.url, s);
  }
  const confirmations = evidence.confirmations || [];
  const canConfirm = (h) => confirmations.some((c) => c && c.confirmsFault === true && Number.isFinite(Number(c.value)) && c.serviceLimit != null && String(c.serviceLimit).trim() !== '' && (!h.dtcCode || !c.dtcCode || c.dtcCode === h.dtcCode));
  const evidenceTypeById = new Map(flattenEvidenceIndex(evidence).map((entry) => [entry.id, entry.type]));
  const cleanEvidence = (ids) => {
    const arr = asStringArray(ids);
    const good = arr.filter((id) => evidenceIds.has(id));
    if (good.length !== arr.length) warnings.push('AI referenced ' + (arr.length - good.length) + ' evidence id(s) that were not in the supplied evidence; unused references were removed.');
    return good;
  };
  const classifyHypothesis = (ids, confirmed) => {
    if (confirmed) return 'CONFIRMED';
    const types = ids.map((id) => evidenceTypeById.get(id));
    const liveCount = types.filter((t) => t === 'live').length;
    if (types.includes('freeze') && liveCount >= 2) return 'STRONGLY_SUPPORTED';
    if (ids.some((id) => evidenceTypeById.get(id) && id !== 'ev-connection')) return 'POSSIBLE';
    return 'INSUFFICIENT_EVIDENCE';
  };
  const hypotheses = [];
  for (const h of Array.isArray(raw.hypotheses) ? raw.hypotheses : []) {
    if (!h || typeof h !== 'object') continue;
    const dtcCode = asText(h.dtcCode || h.code, '') || null;
    let confirmed = h.confirmed === true;
    if (confirmed && !canConfirm({ dtcCode })) {
      confirmed = false;
      warnings.push('AI marked a hypothesis confirmed without a user-recorded measured test and service limit; it was kept as possible.');
    }
    const supportingEvidence = cleanEvidence(h.supportingEvidence || h.evidence);
    const contradictingEvidence = cleanEvidence(h.contradictingEvidence || h.contradictions);
    const classification = classifyHypothesis(supportingEvidence, confirmed);
    hypotheses.push({
      rank: hypotheses.length + 1,
      title: asText(h.title, 'AI hypothesis'),
      dtcCode,
      system: asText(h.system, '') || null,
      component: asText(h.component, '') || null,
      cause: asText(h.cause, 'No cause stated'),
      likelihood: ['possible', 'likely', 'unlikely'].includes(h.likelihood) ? h.likelihood : 'possible',
      classification,
      classificationModel: 'evidence-level-v2',
      classificationBasis: {
        evidenceTypes: supportingEvidence.map((id) => evidenceTypeById.get(id)).filter(Boolean),
        userConfirmationTest: confirmed,
        contradictingEvidenceCount: contradictingEvidence.length,
        note: 'Classification is derived from supplied evidence IDs and user confirmation, not from an AI numerical confidence percentage.',
      },
      supportingEvidence,
      contradictingEvidence,
      evidence: supportingEvidence,
      confirmingTest: asText(h.confirmingTest, 'Record a measured test against the service limit.'),
      evidenceGaps: asStringArray(h.evidenceGaps),
      confirmed,
      confirmationNote: confirmed ? 'Confirmed by a user-recorded test in this session.' : 'Possible cause — not confirmed.',
      severity: ['info', 'caution', 'high'].includes(h.severity) ? h.severity : null,
      severityBasis: asText(h.severityBasis, '') || null,
      professionalInspectionRequired: h.professionalInspectionRequired === true,
      safetyWarnings: asStringArray(h.safetyWarnings).slice(0, 8),
      relatedComponents: asStringArray(h.relatedComponents).slice(0, 12),
      repairRecommendations: (Array.isArray(h.repairRecommendations) ? h.repairRecommendations : []).slice(0, 4).map((r, i) => {
        if (typeof r === 'string') return { title: asText(r, 'Repair recommendation ' + (i + 1)), component: null, requiresVerification: true, safetyWarning: null, source: 'online AI' };
        if (!r || typeof r !== 'object') return null;
        return { title: asText(r.title || r.action, 'Repair recommendation ' + (i + 1)), component: asText(r.component, '') || null, requiresVerification: r.requiresVerification !== false, safetyWarning: asText(r.safetyWarning, '') || null, source: 'online AI' };
      }).filter(Boolean),
      source: 'online AI',
    });
  }
  const abnormalities = (Array.isArray(raw.abnormalities) ? raw.abnormalities : []).filter((a) => a && typeof a === 'object').map((a, i) => ({
    id: asText(a.id, 'ai-abn-' + (i + 1)),
    title: asText(a.title || a.finding, 'Observation'),
    detail: asText(a.detail || a.explanation, ''),
    attention: ALLOWED_ATTENTION.has(a.attention) ? a.attention : 'info',
    evidenceIds: cleanEvidence(a.evidenceIds || a.evidence),
    threshold: asText(a.threshold, ''),
  }));
  const nextTests = (Array.isArray(raw.nextTests) ? raw.nextTests : []).filter((t) => t && typeof t === 'object').map((t, i) => ({
    id: asText(t.id, 'ai-test-' + (i + 1)),
    title: asText(t.title, 'Guided test ' + (i + 1)),
    how: asText(t.how, 'Follow the OEM test procedure.'),
    obdRequest: asText(t.obdRequest, 'Record the relevant OBD values.'),
    expected: asText(t.expected, 'Compare with the vehicle-specific service limit.'),
    safety: asText(t.safety, 'Confirm active tests before executing them.'),
    requiresConfirmation: t.requiresConfirmation === true,
    forCode: asText(t.dtcCode || t.forCode, '') || null,
    source: 'online AI',
  }));
  const repairPlan = (Array.isArray(raw.repairPlan) ? raw.repairPlan : []).filter((r) => r && typeof r === 'object').map((r, i) => ({
    forHypothesis: Array.isArray(r.forHypothesis) ? r.forHypothesis.map(Number).filter(Number.isFinite) : [],
    title: asText(r.title, 'Repair guide ' + (i + 1)),
    component: asText(r.component, '') || null,
    evidence: cleanEvidence(r.evidence),
    confirmingTest: asText(r.confirmingTest, 'Record the test result against the service limit.'),
    toolsSkills: asStringArray(r.toolsSkills || r.tools),
    repairMethod: Array.isArray(r.repairMethod) ? r.repairMethod.map((s) => asText(s)).filter(Boolean).join(' ') : asText(r.repairMethod || r.method, ''),
    drivingRisk: ALLOWED_RISK.has(r.drivingRisk) ? r.drivingRisk : 'unknown',
    drivingRiskReason: asText(r.drivingRiskReason, 'No driving-risk claim without the OEM data.'),
    expectedResult: asText(r.expectedResult, 'The recheck should show whether the DTC returns; clearing alone is not proof.'),
    requiresConfirmation: r.requiresConfirmation !== false,
    steps: asStringArray(r.steps),
    source: 'online AI',
  }));
  const sourcesUsed = [];
  for (const s of Array.isArray(raw.sourcesUsed) ? raw.sourcesUsed : []) {
    if (!s || typeof s !== 'object') continue;
    const key = s.id || s.url;
    const known = key ? sourceRefs.get(key) : null;
    if (!known) {
      warnings.push('AI cited a source not supplied in the retrieved knowledge set; it is marked unverified and is not treated as a retrieved source.');
      sourcesUsed.push({ id: asText(s.id, ''), url: asText(s.url, '') || null, title: asText(s.title, 'AI-cited source'), unverified: true });
    } else {
      sourcesUsed.push({ id: known.id || s.id || null, url: known.url || s.url || null, title: known.title || s.title || '', retrievedAt: known.retrievedAt || null, provider: known.provider || null, unverified: false });
    }
  }
  const result = {
    analysisVersion: '1.0',
    summary: asText(raw.summary, 'Online AI returned no summary.'),
    abnormalities,
    hypotheses,
    nextTests,
    repairPlan,
    knowledgeGaps: asStringArray(raw.knowledgeGaps),
    sourcesUsed,
    limitations: asStringArray(raw.limitations).concat(['AI output is a hypothesis aid, not a confirmed fault; only a user-recorded measured test confirms a cause.']),
    aiProvider: raw.aiProvider || null,
    model: raw.model || null,
    generatedAt: raw.generatedAt || new Date().toISOString(),
    validationWarnings: warnings,
    possibleCausePolicy: 'All unconfirmed hypotheses remain possible causes; confirmed=true requires a user-recorded measured test and service limit.',
  };
  return { ok: true, analysis: result, warnings };
}

export function runLocalAnalysis(session, knowledge, assetIndex, evidence = buildEvidence(session)) {
  const base = runLocalAnalysisCore(session, knowledge, assetIndex, evidence);
  return enhanceLocalAnalysis(base, evidence, knowledge);
}

export function validateAiAnalysis(raw, evidence) {
  const base = validateAiAnalysisCore(raw, evidence);
  if (!base || !base.ok || !base.analysis) return base;
  const analysis = base.analysis;
  const warnings = Array.isArray(base.warnings) ? base.warnings.slice() : [];
  const evidenceIds = new Set(flattenEvidenceIndex(evidence).map((e) => e.id));
  const liveSamples = Object.values(evidence.live || {}).reduce((n, s) => n + (Array.isArray(s && s.samples) ? s.samples.length : 0), 0);
  const hasFreezeFrame = Boolean(((evidence.freezeFrames && evidence.freezeFrames.frames) || []).some((f) => f && f.ok));
  const anomalies = ((evidence.localTriage && evidence.localTriage.abnormalities) || []).length;
  const severityOrder = { info: 0, caution: 1, high: 2 };
  const normalizeRepair = (list) => (Array.isArray(list) ? list : []).slice(0, 6).map((r, i) => {
    if (typeof r === 'string') return { title: asText(r, 'Repair recommendation ' + (i + 1)), component: null, requiresVerification: true, safetyWarning: null, source: 'online AI' };
    if (!r || typeof r !== 'object') return null;
    return { title: asText(r.title || r.action || r.recommendation, 'Repair recommendation ' + (i + 1)), component: asText(r.component, '') || null, requiresVerification: r.requiresVerification !== false, safetyWarning: asText(r.safetyWarning, '') || null, source: 'online AI' };
  }).filter(Boolean);
  const hypotheses = (analysis.hypotheses || []).map((h) => {
    const supporting = h.supportingEvidence || h.evidence || [];
    const contradicting = h.contradictingEvidence || [];
    const confidence = evidenceConfidence({
      classification: h.classification,
      supportingEvidence: supporting,
      contradictingEvidence: contradicting,
      confirmed: Boolean(h.confirmed),
      freezeFrame: hasFreezeFrame,
      liveSamples,
      anomalies,
    });
    const derivedSeverity = assessDtcSeverity(h.dtcCode || '', { attention: null, multipleCodes: (analysis.hypotheses || []).length > 1 });
    const severity = ['info', 'caution', 'high'].includes(h.severity) ? h.severity : derivedSeverity.severity;
    const severityBasis = h.severityBasis || (['info', 'caution', 'high'].includes(h.severity)
      ? 'Severity was supplied by the online AI; it is a triage aid, not an OEM rating.'
      : 'Severity was derived by generic DTC triage because the AI supplied no valid severity.');
    const safetyWarnings = [...new Set([...(h.safetyWarnings || []), ...(h.severity ? [] : derivedSeverity.safetyWarnings)])];
    const professionalInspectionRequired = h.professionalInspectionRequired === true || severity === 'high' || derivedSeverity.professionalInspectionRecommended;
    const repairRecommendations = normalizeRepair(h.repairRecommendations);
    const relatedComponents = Array.isArray(h.relatedComponents) ? h.relatedComponents.slice(0, 12) : [];
    if (h.severity == null) warnings.push('AI hypothesis has no valid triage severity; a generic DTC severity was derived and labelled.');
    const enriched = {
      ...h,
      confidenceScore: confidence.score,
      confidenceModel: confidence.model,
      confidenceBasis: confidence.basis,
      severity,
      severityBasis,
      safetyWarnings,
      professionalInspectionRequired,
      relatedComponents,
      repairRecommendations,
      decisionTree: buildDecisionTree({ ...h, severity, safetyWarnings }),
    };
    return enriched;
  });
  const confirmedFacts = hypotheses.filter((h) => h.confirmed).map((h) => ({ dtcCode: h.dtcCode || null, title: h.title, confirmingTest: h.confirmingTest || null, basis: 'user-recorded measured test and service limit in this session' }));
  const probableCauses = hypotheses.filter((h) => h.classification === 'STRONGLY_SUPPORTED' || h.classification === 'POSSIBLE').map((h) => ({ dtcCode: h.dtcCode || null, title: h.title, classification: h.classification, confidenceScore: h.confidenceScore }));
  const unverifiedHypotheses = hypotheses.filter((h) => h.classification === 'INSUFFICIENT_EVIDENCE' || h.classification === 'CONFIRMED' && !h.confirmed).map((h) => ({ dtcCode: h.dtcCode || null, title: h.title, classification: h.classification, confidenceScore: h.confidenceScore }));
  const maxSeverity = [...hypotheses.map((h) => h.severity || 'info')].sort((a, b) => severityOrder[b] - severityOrder[a])[0] || 'info';
  const bestConfidence = hypotheses.reduce((n, h) => Math.max(n, Number(h.confidenceScore) || 0), 0);
  const topSafety = [...new Set([...asStringArray(raw.safetyWarnings).slice(0, 8), ...hypotheses.flatMap((h) => h.safetyWarnings || [])])];
  const topRelated = [...new Set([...asStringArray(raw.relatedComponents).slice(0, 12), ...hypotheses.flatMap((h) => h.relatedComponents || [])])];
  const topRepair = normalizeRepair(raw.repairRecommendations);
  const enrichedAnalysis = {
    ...analysis,
    hypotheses,
    confidenceModel: 'evidence-weighted-v1',
    confidenceScore: bestConfidence,
    confidenceBasis: {
      method: 'derived from supplied evidence IDs and user confirmation, not from an AI score',
      supportingEvidenceCount: hypotheses.reduce((n, h) => n + (h.supportingEvidence || []).length, 0),
      contradictingEvidenceCount: hypotheses.reduce((n, h) => n + (h.contradictingEvidence || []).length, 0),
      confirmedHypotheses: confirmedFacts.length,
      liveSampleCount: liveSamples,
      freezeFrameAvailable: hasFreezeFrame,
    },
    severity: maxSeverity,
    severityModel: 'triage-severity-v1',
    professionalInspectionRequired: topSafety.length > 0 || hypotheses.some((h) => h.professionalInspectionRequired) || maxSeverity === 'high',
    safetyWarnings: topSafety,
    confirmedFacts,
    probableCauses,
    unverifiedHypotheses,
    relatedComponents: topRelated,
    repairRecommendations: topRepair,
    aiAssertedFacts: asStringArray(raw.confirmedFacts).slice(0, 6),
    confidencePolicy: 'Numeric confidence is evidence-weighted and derived by the app; a hypothesis with an AI-claimed confirmed=true but no user-recorded measured test is kept possible.',
    validationWarnings: warnings,
  };
  return { ...base, analysis: enrichedAnalysis, warnings };
}
