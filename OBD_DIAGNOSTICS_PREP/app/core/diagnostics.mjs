// Phase 4 diagnostic-engine enhancements.
//
// These are deterministic, generic evidence rules. They preserve the existing
// 454-record generic DTC knowledge base and never turn a possible cause into a
// confirmed failure. A cause is CONFIRMED only from a user-recorded measured
// test with a service limit (the browser/session enforces that rule).
// Severity and confidence here are explicitly triage/evidence scores, not OEM
// ratings or vehicle-specific measurements.

export const DIAGNOSTIC_MODELS = {
  classification: 'dtc-range-v1',
  severity: 'triage-severity-v1',
  confidence: 'evidence-weighted-v1',
  decisionTree: 'generic-decision-tree-v1',
  correlation: 'related-code-cluster-v1',
};

const SYSTEM_NAMES = {
  P: 'Powertrain', C: 'Chassis', B: 'Body', U: 'Network / communication',
};

const CLASSIFICATION_SCORE = {
  CONFIRMED: 0.95,
  STRONGLY_SUPPORTED: 0.75,
  POSSIBLE: 0.45,
  INSUFFICIENT_EVIDENCE: 0.2,
};

function round2(n) { return Number(Number(n).toFixed(2)); }

export function normalizeDtcCode(code) {
  const value = String(code == null ? '' : code).trim().toUpperCase();
  return /^[PCBU][0-3][0-9A-F]{3}$/.test(value) ? value : null;
}

// SAE J2012-style generic vs manufacturer-specific classification by the
// DTC's code range. This is a range rule only; it is not an OEM definition.
export function classifyDtcCode(code) {
  const value = normalizeDtcCode(code);
  if (!value) {
    return {
      valid: false, code: null, system: null, systemName: null,
      identification: 'unrecognised', generic: null, manufacturerSpecific: null,
      basis: 'The code does not match [PCBU][0-3][hex][hex][hex].',
      sourceRefs: ['src-sae-j2012-secondary', 'src-wikipedia-obd'],
      note: 'Unrecognised DTC format; no generic definition is invented.',
    };
  }
  const system = value[0];
  const generic = value[1] === '0';
  return {
    valid: true,
    code: value,
    system,
    systemName: SYSTEM_NAMES[system],
    codeFamily: value.slice(0, 3),
    identification: generic ? 'generic_range' : 'manufacturer_specific_range',
    generic,
    manufacturerSpecific: !generic,
    basis: generic
      ? 'Second character 0 is the generic SAE J2012 code range.'
      : 'Second character 1–3 is the manufacturer-specific code range; exact definition requires the OEM service information.',
    sourceRefs: ['src-sae-j2012-secondary', 'src-wikipedia-obd'],
    note: 'Range classification only; it is not an OEM definition and not a confirmed fault.',
  };
}

// Generic triage severity, not an OEM severity rating or a diagnosis. The
// safety-related systems and a high attention threshold prompt inspection.
export function assessDtcSeverity(code, { attention = null, multipleCodes = false } = {}) {
  const cls = classifyDtcCode(code);
  if (!cls.valid) {
    return {
      severity: 'info', professionalInspectionRecommended: false,
      basis: ['Unrecognised code format; no severity is inferred.'],
      safetyWarnings: [], model: DIAGNOSTIC_MODELS.severity,
      note: 'Triage severity only; not an OEM rating.',
    };
  }
  const warnings = [];
  let severity = 'info';
  const basis = [];
  if (attention === 'high') { severity = 'high'; basis.push('A high attention threshold is active.'); }
  else if (attention === 'caution') { severity = 'caution'; basis.push('A caution attention threshold is active.'); }
  if (cls.system === 'C') {
    severity = severity === 'info' ? 'caution' : severity;
    basis.push('Chassis (C) code — safety-related system; follow OEM safety data and check wheel-speed/ABS evidence.');
    warnings.push('Chassis/ABS or stability code: use OEM safety precautions; do not probe airbag/pyrotechnic circuits without the OEM procedure.');
  } else if (cls.system === 'B') {
    severity = severity === 'info' ? 'caution' : severity;
    basis.push('Body (B) code — body/restraint system; follow OEM safety data.');
    warnings.push('Body/restraint code: follow OEM safety precautions before inspecting restraint circuits.');
  } else if (cls.system === 'U') {
    severity = severity === 'info' ? 'caution' : severity;
    basis.push('Network (U) code — module communication issue; check battery/CAN/bus evidence.');
    warnings.push('Network code: a module may not be communicating; do not assume a module has failed from a U code alone.');
  } else if (cls.code.startsWith('P03')) {
    severity = severity === 'info' ? 'caution' : severity;
    basis.push('P03 misfire range — generic attention; misfire can affect the catalyst and emissions.');
  }
  if (multipleCodes) {
    severity = severity === 'info' ? 'caution' : severity;
    basis.push('Multiple active codes — correlated-code review is recommended.');
    warnings.push('Multiple DTCs are reported; treat them as possible related areas, not a confirmed single failure.');
  }
  const professionalInspectionRecommended = severity === 'high' || cls.system === 'C' || cls.system === 'B' || cls.system === 'U' || multipleCodes;
  return {
    severity,
    professionalInspectionRecommended,
    basis,
    safetyWarnings: warnings,
    model: DIAGNOSTIC_MODELS.severity,
    note: 'Triage severity only; not an OEM severity rating or a confirmed failure.',
  };
}

export function evidenceConfidence({
  classification = 'INSUFFICIENT_EVIDENCE',
  supportingEvidence = [],
  contradictingEvidence = [],
  confirmed = false,
  freezeFrame = false,
  liveSamples = 0,
  anomalies = 0,
} = {}) {
  let score = CLASSIFICATION_SCORE[classification] ?? CLASSIFICATION_SCORE.INSUFFICIENT_EVIDENCE;
  const supporting = Array.isArray(supportingEvidence) ? supportingEvidence.length : 0;
  const contradicting = Array.isArray(contradictingEvidence) ? contradictingEvidence.length : 0;
  score += Math.min(0.08, supporting * 0.02);
  if (freezeFrame) score += 0.03;
  score += Math.min(0.06, Math.max(0, Number(liveSamples) || 0) * 0.01);
  if (anomalies > 0) score += 0.02;
  score -= Math.min(0.2, contradicting * 0.05);
  if (confirmed) score = Math.max(score, 0.95);
  else score = Math.min(score, 0.85);
  score = Math.max(0.05, Math.min(confirmed ? 1 : 0.85, round2(score)));
  return {
    score,
    model: DIAGNOSTIC_MODELS.confidence,
    basis: {
      classification,
      supportingEvidenceCount: supporting,
      contradictingEvidenceCount: contradicting,
      userConfirmed: Boolean(confirmed),
      freezeFrameAvailable: Boolean(freezeFrame),
      liveSampleCount: Math.max(0, Number(liveSamples) || 0),
      anomalyCount: Math.max(0, Number(anomalies) || 0),
    },
    note: 'Deterministic evidence-weighted confidence; not an OEM probability and not a substitute for a measured test.',
  };
}

function relatedComponentNames(rec) {
  return ((rec && rec.related_components) || []).map((c) => c && c.name).filter((n) => typeof n === 'string' && n.trim());
}

// Correlate codes by system/related component/KB-related-code links. Clusters
// are possible shared diagnostic areas, never confirmed faults.
export function correlateDtcCodes(codes = [], knowledge = null, { attentionById = {} } = {}) {
  const byCode = knowledge && knowledge.byCode ? knowledge.byCode : new Map();
  const unique = [...new Set((codes || []).map(normalizeDtcCode).filter(Boolean))];
  const items = unique.map((code) => {
    const cls = classifyDtcCode(code);
    const rec = byCode.get(code) || null;
    const severity = assessDtcSeverity(code, { attention: attentionById[code] || null, multipleCodes: unique.length > 1 });
    return {
      code,
      system: cls.system,
      systemName: cls.systemName,
      identification: cls.identification,
      generic: cls.generic,
      manufacturerSpecific: cls.manufacturerSpecific,
      description: rec ? rec.description : null,
      subsystem: rec && rec.subsystem ? rec.subsystem : null,
      knownInGenericKb: Boolean(rec),
      severity: severity.severity,
      professionalInspectionRecommended: severity.professionalInspectionRecommended,
      safetyWarnings: severity.safetyWarnings,
      note: cls.note,
    };
  });
  const clusters = [];
  const bySystem = new Map();
  for (const item of items) {
    if (!bySystem.has(item.system)) bySystem.set(item.system, []);
    bySystem.get(item.system).push(item.code);
  }
  for (const [system, list] of bySystem) {
    if (list.length < 2) continue;
    clusters.push({
      id: 'cluster-system-' + system,
      system,
      systemName: SYSTEM_NAMES[system] || system,
      codes: list,
      relationship: 'same_system',
      classification: 'POSSIBLE',
      confirmed: false,
      note: 'Codes are in the same system; this is a possible shared diagnostic area, not proof of one failed component.',
    });
  }
  const relatedPairs = [];
  for (const code of unique) {
    const rec = byCode.get(code);
    const related = (rec && rec.obdex && Array.isArray(rec.obdex.related_codes)) ? rec.obdex.related_codes.map(normalizeDtcCode).filter(Boolean) : [];
    for (const other of unique) {
      if (other === code) continue;
      if (related.includes(other) && !relatedPairs.some((p) => (p.a === code && p.b === other) || (p.a === other && p.b === code))) {
        relatedPairs.push({ a: code, b: other, relationship: 'obdex_related_code', source: 'generic DTC knowledge base (OBDex-reviewed relation)', classification: 'POSSIBLE', confirmed: false, note: 'A generic related-code link, not a diagnosis.' });
      }
    }
  }
  for (let i = 0; i < items.length; i += 1) {
    for (let j = i + 1; j < items.length; j += 1) {
      const a = items[i];
      const b = items[j];
      if (a.system !== b.system) continue;
      if (a.subsystem && b.subsystem && a.subsystem === b.subsystem) {
        clusters.push({
          id: 'cluster-subsystem-' + a.subsystem,
          system: a.system,
          subsystem: a.subsystem,
          codes: [a.code, b.code],
          relationship: 'same_subsystem',
          classification: 'POSSIBLE',
          confirmed: false,
          note: 'Generic KB lists the same subsystem; this is a possible related area, not a confirmed fault.',
        });
      }
      const recA = byCode.get(a.code);
      const recB = byCode.get(b.code);
      const namesA = relatedComponentNames(recA);
      const namesB = relatedComponentNames(recB);
      const shared = namesA.filter((n) => namesB.includes(n));
      if (shared.length) {
        clusters.push({
          id: 'cluster-component-' + a.code + '-' + b.code,
          system: a.system,
          codes: [a.code, b.code],
          relationship: 'shared_generic_component',
          sharedComponents: shared,
          classification: 'POSSIBLE',
          confirmed: false,
          note: 'Both generic records list this component as related; inspect and verify it, but do not treat the component as failed.',
        });
      }
    }
  }
  return {
    model: DIAGNOSTIC_MODELS.correlation,
    codes: items,
    clusters,
    relatedPairs,
    note: 'Related-code correlation is a generic diagnostic aid; every cause remains possible unless a user-recorded measured test confirms it.',
  };
}

export function interpretFreezeFrames(frames = [], live = {}, { dtcs = [] } = {}) {
  const out = [];
  for (const frame of Array.isArray(frames) ? frames : []) {
    if (!frame || typeof frame !== 'object') continue;
    const readings = (Array.isArray(frame.readings) ? frame.readings : []).map((r) => ({
      pid: r && r.pid ? String(r.pid).toUpperCase() : null,
      name: r && r.name ? r.name : null,
      value: r && r.value != null && Number.isFinite(Number(r.value)) ? Number(r.value) : null,
      unit: r && r.unit ? r.unit : null,
      ok: Boolean(r && r.ok),
      observed: Boolean(r && r.ok && r.value != null && Number.isFinite(Number(r.value))),
    }));
    const missing = readings.filter((r) => !r.observed).map((r) => r.pid || r.name || 'reading');
    out.push({
      dtc: frame.requestedFor || frame.dtc || null,
      ok: Boolean(frame.ok),
      at: frame.at || null,
      readings,
      missingReadings: missing,
      note: frame.ok
        ? (readings.length ? 'Values are ECU-reported freeze-frame snapshot values; they are not a live reading and do not confirm a fault.' : 'The freeze frame answered but contained no readable PID value.')
        : 'No freeze-frame data was returned; this is not a zero reading and not a fault by itself.',
    });
  }
  return {
    model: 'freeze-frame-evidence-v1',
    frames: out,
    summary: {
      frames: out.length,
      okFrames: out.filter((f) => f.ok).length,
      readings: out.reduce((n, f) => n + f.readings.length, 0),
      observedReadings: out.reduce((n, f) => n + f.readings.filter((r) => r.observed).length, 0),
    },
    relatedDtcCodes: (dtcs || []).map(normalizeDtcCode).filter(Boolean),
    liveSampleCount: Object.values(live || {}).reduce((n, s) => n + (Array.isArray(s && s.samples) ? s.samples.length : 0), 0),
    note: 'Freeze-frame interpretation is limited to the ECU-reported snapshot; it does not infer a cause or a sensor reading that was not returned.',
  };
}

function liveValue(live, pid) {
  const s = live && live[pid];
  if (!s) return null;
  const samples = Array.isArray(s.samples) ? s.samples : [];
  const last = samples.length ? samples[samples.length - 1] : null;
  const n = Number(last ? last.value : s.value);
  return Number.isFinite(n) ? n : null;
}

export function sensorPlausibilityChecks(live = {}, { anomalies = [] } = {}) {
  const checks = [];
  const add = (id, title, attention, detail, basis, pids) => {
    checks.push({ id, title, attention, detail, basis, evidenceIds: pids.map((p) => 'ev-live-' + String(p).toUpperCase()), note: 'Generic plausibility heuristic, not a diagnosis; verify with the OEM data and a guided test.' });
  };
  if (!Object.keys(live || {}).some((pid) => Array.isArray(live[pid] && live[pid].samples) && live[pid].samples.length > 0)) {
    return { model: 'sensor-plausibility-v1', checks: [], note: 'No live numeric samples are available; no plausibility check is invented.' };
  }
  const coolant = liveValue(live, '05');
  if (coolant != null && (coolant < -40 || coolant > 150)) add('plaus-coolant-range', 'Coolant temperature is outside a broad generic range', 'caution', `Reported coolant temperature is ${coolant} °C; outside the broad -40…150 °C generic range. Check sensor/wiring and compare with ambient/engine state.`, 'Broad generic range only; not an OEM limit.', ['05']);
  const intake = liveValue(live, '0F');
  if (intake != null && (intake < -40 || intake > 120)) add('plaus-intake-range', 'Intake air temperature is outside a broad generic range', 'caution', `Reported intake air temperature is ${intake} °C; outside the broad -40…120 °C generic range.`, 'Broad generic range only; not an OEM limit.', ['0F']);
  const rpm = liveValue(live, '0C');
  const speed = liveValue(live, '0D');
  if (rpm != null && speed != null && rpm >= 6000 && speed < 2) add('plaus-high-rpm-stationary', 'High RPM with near-zero vehicle speed', 'caution', `Reported ${rpm} rpm with ${speed} km/h. This can be a stationary rev or a speed/clutch/transmission signal question; it is not a diagnosis.`, 'Generic plausibility heuristic; confirm with a safe guided test and OEM data.', ['0C', '0D']);
  const maf = liveValue(live, '10');
  if (rpm != null && rpm >= 1500 && maf != null && maf < 2) add('plaus-low-maf-at-rpm', 'MAF is low for the reported engine speed', 'caution', `Reported ${maf} g/s at ${rpm} rpm. Check intake/MAF/MAP evidence and OEM data.`, 'Generic heuristic; not an OEM threshold.', ['10', '0C']);
  const trims = [['06', 'Short-term fuel trim bank 1'], ['07', 'Long-term fuel trim bank 1'], ['08', 'Short-term fuel trim bank 2'], ['09', 'Long-term fuel trim bank 2']];
  for (const [pid, name] of trims) {
    const v = liveValue(live, pid);
    if (v != null && Math.abs(v) >= 15) add('plaus-trim-' + pid, name + ' is outside a generic range', Math.abs(v) >= 25 ? 'high' : 'caution', `Reported ${v} %. Check air/fuel metering, intake leaks and fuel pressure; a trim can be a clue, not proof of a failed part.`, '|trim| >= 15 % generic attention heuristic.', [pid]);
  }
  const bank1 = liveValue(live, '06');
  const bank2 = liveValue(live, '08');
  if (bank1 != null && bank2 != null && Math.abs(bank1 - bank2) >= 10) add('plaus-trim-bank-difference', 'Fuel-trim banks differ', 'caution', `Bank 1 short-term trim ${bank1} % vs bank 2 ${bank2} %. Check bank-specific intake/exhaust/oxygen-sensor evidence.`, 'A generic bank-difference heuristic; not a diagnosis.', ['06', '08']);
  const voltage = liveValue(live, '42');
  if (voltage != null && voltage < 12) add('plaus-voltage-low', 'Control-module voltage is below 12 V', voltage < 11.5 ? 'high' : 'caution', `Reported ${voltage} V. Check battery/charging and voltage drop; Mode 04 clear is blocked below 12.0 V.`, 'Generic 12 V clear threshold; not an OEM charging specification.', ['42']);
  for (const pid of ['14', '15', '16', '17', '18', '19', '1A', '1B']) {
    const s = live && live[pid];
    const vals = ((s && s.samples) || []).map((x) => Number(x.value)).filter(Number.isFinite);
    if (vals.length >= 5 && Math.max(...vals) - Math.min(...vals) < 0.05) add('plaus-o2-flat-' + pid, 'Oxygen-sensor signal ' + pid + ' is nearly flat', 'info', `Range ${round2(Math.max(...vals) - Math.min(...vals))} V over ${vals.length} samples. A flat signal can be normal at idle or a sensor/response clue.`, 'Range < 0.05 V over >= 5 samples; generic heuristic.', [pid]);
  }
  const anomalyIds = (anomalies || []).map((a) => a.id).filter(Boolean);
  return {
    model: 'sensor-plausibility-v1',
    checks,
    existingAnomalyIds: anomalyIds,
    note: 'Plausibility checks use only returned live samples and broad generic heuristics; missing/unsupported PIDs are not treated as zero.',
  };
}

export function buildDecisionTree(hypothesis) {
  const h = hypothesis || {};
  return {
    model: DIAGNOSTIC_MODELS.decisionTree,
    dtcCode: h.dtcCode || null,
    title: h.title || 'Possible cause',
    confirmed: Boolean(h.confirmed),
    classification: h.classification || 'INSUFFICIENT_EVIDENCE',
    steps: [
      { id: 'review-evidence', title: 'Review the supplied evidence', action: 'Check the DTC status, freeze frame (if any), live samples and source references listed for this hypothesis.', status: h.classification || 'INSUFFICIENT_EVIDENCE', requiresUserRecordedTest: false, evidence: h.supportingEvidence || h.evidence || [] },
      { id: 'confirming-test', title: h.confirmingTest || 'Run a measured guided test', action: 'Record the measured value and the vehicle-specific service limit. The app does not measure it and does not invent it.', status: h.confirmed ? 'CONFIRMED' : 'NOT CONFIRMED', requiresUserRecordedTest: true, evidence: h.supportingEvidence || h.evidence || [] },
      { id: 'repair-recheck', title: 'Repair and post-repair recheck', action: 'If the measured test confirms a fault, follow the OEM repair procedure and recheck the ECU. Clearing codes alone is not a repair.', status: 'PENDING USER TEST', requiresUserRecordedTest: true, evidence: h.supportingEvidence || h.evidence || [] },
    ],
    safetyWarnings: h.safetyWarnings || [],
    note: 'Generic decision tree only. A probable cause is not a confirmed failure; confirmed status needs a user-recorded measured test and a service limit.',
  };
}

export function enhanceLocalAnalysis(result, evidence = {}, knowledge = null, { attentionById = {} } = {}) {
  if (!result || typeof result !== 'object') return result;
  const dtcs = [];
  for (const mode of ['stored', 'pending', 'permanent']) {
    const m = evidence.dtcs && evidence.dtcs[mode];
    if (m && Array.isArray(m.codes)) dtcs.push(...m.codes);
  }
  const uniqueCodes = [...new Set(dtcs.map(normalizeDtcCode).filter(Boolean))];
  const anomalies = result.abnormalities || [];
  const freezeFrames = interpretFreezeFrames((evidence.freezeFrames && evidence.freezeFrames.frames) || [], evidence.live || {}, { dtcs: uniqueCodes });
  const plausibility = sensorPlausibilityChecks(evidence.live || {}, { anomalies });
  const correlation = correlateDtcCodes(uniqueCodes, knowledge, { attentionById });
  const severityOrder = { info: 0, caution: 1, high: 2 };
  const hypotheses = (result.hypotheses || []).map((h) => {
    const supporting = h.supportingEvidence || h.evidence || [];
    const contradicting = h.contradictingEvidence || [];
    const liveSamples = Object.values(evidence.live || {}).reduce((n, s) => n + (Array.isArray(s && s.samples) ? s.samples.length : 0), 0);
    const hasFreeze = Boolean((evidence.freezeFrames && evidence.freezeFrames.frames || []).some((f) => f && f.ok));
    const confidence = evidenceConfidence({
      classification: h.classification || (h.confirmed ? 'CONFIRMED' : 'INSUFFICIENT_EVIDENCE'),
      supportingEvidence: supporting,
      contradictingEvidence: contradicting,
      confirmed: Boolean(h.confirmed),
      freezeFrame: hasFreeze,
      liveSamples,
      anomalies: anomalies.length,
    });
    const severity = assessDtcSeverity(h.dtcCode || uniqueCodes[0] || '', { attention: h.attention || attentionById[h.dtcCode] || null, multipleCodes: uniqueCodes.length > 1 });
    const related = h.dtcCode && knowledge && knowledge.byCode ? (knowledge.byCode.get(h.dtcCode) || {}).related_components || [] : [];
    return {
      ...h,
      confidenceScore: confidence.score,
      confidenceModel: confidence.model,
      confidenceBasis: confidence.basis,
      severity: h.severity || severity.severity,
      severityBasis: severity.basis,
      professionalInspectionRecommended: Boolean(severity.professionalInspectionRecommended),
      safetyWarnings: [...new Set([...(h.safetyWarnings || []), ...severity.safetyWarnings])],
      relatedComponents: (h.relatedComponents || related.map((c) => c && c.name).filter(Boolean)),
      decisionTree: buildDecisionTree({ ...h, safetyWarnings: severity.safetyWarnings }),
    };
  });
  const maxSeverity = [...hypotheses.map((h) => h.severity || 'info'), ...plausibility.checks.map((c) => c.attention === 'high' ? 'high' : c.attention === 'caution' ? 'caution' : 'info')].sort((a, b) => severityOrder[b] - severityOrder[a])[0] || 'info';
  const bestConfidence = hypotheses.reduce((n, h) => Math.max(n, Number(h.confidenceScore) || 0), 0);
  const confirmedFacts = hypotheses.filter((h) => h.confirmed).map((h) => ({ dtcCode: h.dtcCode || null, title: h.title, confirmingTest: h.confirmingTest || null, basis: 'user-recorded measured test in this session' }));
  return {
    ...result,
    hypotheses,
    classificationModel: result.classificationModel || DIAGNOSTIC_MODELS.classification,
    confidenceModel: DIAGNOSTIC_MODELS.confidence,
    confidenceScore: round2(bestConfidence),
    confidenceMax: round2(bestConfidence),
    severity: maxSeverity,
    severityModel: DIAGNOSTIC_MODELS.severity,
    professionalInspectionRecommended: hypotheses.some((h) => h.professionalInspectionRecommended) || maxSeverity === 'high',
    safetyWarnings: [...new Set(hypotheses.flatMap((h) => h.safetyWarnings || []))],
    confirmedFacts,
    probableCauses: hypotheses.filter((h) => h.classification === 'STRONGLY_SUPPORTED' || h.classification === 'POSSIBLE').map((h) => ({ dtcCode: h.dtcCode || null, title: h.title, classification: h.classification, confidenceScore: h.confidenceScore })),
    unverifiedHypotheses: hypotheses.filter((h) => h.classification === 'INSUFFICIENT_EVIDENCE').map((h) => ({ dtcCode: h.dtcCode || null, title: h.title, classification: h.classification, confidenceScore: h.confidenceScore })),
    codeCorrelation: correlation,
    freezeFrameInterpretation: freezeFrames,
    plausibilityChecks: plausibility,
  };
}
