// Session report assembly and Markdown export. The report contains only data
// observed in this session, the local triage and/or online AI output, and the
// retrieved source list. It never contains a stored API key.

import { buildEvidence } from './analysis.mjs';

export function buildSessionReport(session, localAnalysis, aiAnalysis, onlineMeta) {
  const evidence = buildEvidence(session);
  const liveSampleCount = Object.values(evidence.live || {}).reduce((n, s) => n + (s.samples || 0), 0);
  const storedStatus = evidence.dtcs && evidence.dtcs.stored ? evidence.dtcs.stored.status : 'not read';
  const transport = evidence.transport;
  const isSimulator = Boolean(transport && transport.isSimulator);
  const realTransport = Boolean(transport && !isSimulator && ['webserial', 'bluetooth', 'wsbridge'].includes(transport.kind));
  let hardware;
  if (isSimulator) {
    hardware = {
      performed: false,
      status: 'simulator_only',
      reason: 'This session used the explicitly labelled simulator. It is not a real vehicle or adapter read and must not be used as hardware validation.',
      evidence: { transportKind: transport.kind, isSimulator: true, liveSamples: liveSampleCount, dtcsReadAt: evidence.dtcs ? evidence.dtcs.readAt : null },
    };
  } else if (!realTransport) {
    hardware = { performed: false, status: 'no_real_connection', reason: 'No real adapter session has been recorded.', evidence: null };
  } else if (evidence.connection.status !== 'connected' && !session.closedAt) {
    hardware = { performed: false, status: 'not_connected', reason: 'No active real adapter connection.', evidence: { transportKind: transport.kind } };
  } else if (liveSampleCount > 0 && storedStatus === 'OK') {
    hardware = {
      performed: true,
      status: 'recorded_in_this_session',
      reason: 'A real transport answered the ECU and live PID reads in this session. This is the app\'s own recorded session, not independent verification and not a vehicle-specific compatibility claim.',
      evidence: {
        transportKind: transport.kind,
        adapterIdentity: transport.adapterIdentity,
        protocol: evidence.connection.protocol ? evidence.connection.protocol.name : null,
        voltage: evidence.connection.voltage,
        vinReadFromEcu: Boolean(evidence.vehicle && evidence.vehicle.vin),
        liveSamples: liveSampleCount,
        dtcsReadAt: evidence.dtcs ? evidence.dtcs.readAt : null,
        connectedAt: session.connectedAt || null,
        disconnectedAt: session.disconnectedAt || null,
      },
    };
  } else {
    hardware = {
      performed: false,
      status: 'incomplete_real_session',
      reason: 'A real transport connected, but a complete ECU DTC read and live PID sample were not both recorded. This is not a completed hardware validation.',
      evidence: { transportKind: transport.kind, liveSamples: liveSampleCount, storedDtcReadStatus: storedStatus },
    };
  }
  return {
    schemaVersion: '2.0',
    product: 'OBD-II Online AI Diagnostics',
    generatedAt: new Date().toISOString(),
    session: {
      id: session.id,
      createdAt: session.createdAt,
      closedAt: session.closedAt || null,
      status: session.status,
      ephemeralDataPolicy: 'Vehicle identity, live samples and DTC reads are held in memory for this session. On disconnect they are cleared unless the user explicitly consented to save this session. Saved sessions are stored on this device only.',
    },
    adapter: transport,
    connection: evidence.connection,
    vehicleIdentity: evidence.vehicle || { vin: null, note: 'No ECU identity from a connected vehicle; nothing is loaded from a fixed vehicle database.' },
    dtcs: evidence.dtcs,
    freezeFrames: evidence.freezeFrames,
    liveData: evidence.live,
    liveMeta: evidence.liveMeta,
    supportedPids: evidence.supportedPids,
    localTriage: localAnalysis || null,
    onlineAI: aiAnalysis ? {
      status: onlineMeta && onlineMeta.status ? onlineMeta.status : 'ok',
      provider: onlineMeta && onlineMeta.provider ? onlineMeta.provider : null,
      model: onlineMeta && onlineMeta.model ? onlineMeta.model : null,
      generatedAt: onlineMeta && onlineMeta.generatedAt ? onlineMeta.generatedAt : null,
      analysis: aiAnalysis,
      note: onlineMeta && onlineMeta.note ? onlineMeta.note : 'Online AI analysis is a hypothesis aid, not a confirmed diagnosis.',
    } : {
      status: session.ai ? session.ai.status : 'not_run',
      provider: session.ai ? session.ai.provider || null : null,
      model: session.ai ? session.ai.model || null : null,
      generatedAt: session.ai ? session.ai.generatedAt || null : null,
      analysis: null,
      note: session.ai && session.ai.note ? session.ai.note : 'Online AI has not produced an analysis in this session.',
    },
    onlineKnowledge: session.knowledge ? {
      status: session.knowledge.status,
      retrievedAt: session.knowledge.retrievedAt || null,
      providers: session.knowledge.providers || [],
      warnings: session.knowledge.warnings || [],
      sources: session.knowledge.sources || [],
    } : { status: 'not_run', sources: [], providers: [], warnings: [] },
    actions: session.actions || [],
    confirmations: session.confirmations || [],
    rechecks: session.rechecks || [],
    hardwareValidation: hardware,
    consent: session.consent || { persist: false },
    limitations: [
      'This report records what was read in this session; it does not prove a vehicle is OBD-compatible or that a component failed.',
      'Generic DTC knowledge and procedures are secondary references unless an online source is listed with its retrieval date.',
      'Confirmations require a user-recorded measured value compared with a service limit; the app never creates one itself.',
      'Online AI and web retrieval require network access and, for AI, an API key. If unavailable, the report says so.',
      'Hardware validation is only recorded when a real transport session answered ECU and live reads; a simulator run is labelled as such.',
      ...(isSimulator ? ['This session used the simulator. No real vehicle or adapter was read.'] : []),
    ],
    evidenceIndex: localAnalysis ? localAnalysis.evidenceIndex : [],
  };
}

function line(label, value) {
  if (value == null || value === '') return '';
  return '- **' + label + ':** ' + String(value).replace(/\r?\n/g, ' ') + '\n';
}

export function reportToMarkdown(report) {
  let md = '# OBD-II Online AI Diagnostics — Session Report\n\n';
  md += 'Generated: ' + report.generatedAt + '\n\n';
  md += 'Session: `' + report.session.id + '` · status: **' + report.session.status + '**\n\n';
  md += '> ' + report.session.ephemeralDataPolicy + '\n\n';
  md += '## Adapter and connection\n\n';
  if (report.adapter) {
    md += line('Transport', report.adapter.label + (report.adapter.isSimulator ? ' — SIMULATOR, NOT A VEHICLE' : ''));
    md += line('Kind', report.adapter.kind);
    md += line('Adapter identity', report.adapter.adapterIdentity);
    if (report.adapter.portInfo) md += line('Port info', JSON.stringify(report.adapter.portInfo));
  } else md += '- No adapter connected.\n';
  md += line('Voltage', report.connection && report.connection.voltage != null ? report.connection.voltage + ' V' : 'not read');
  md += line('Protocol', report.connection && report.connection.protocol ? report.connection.protocol.name + ' (raw ' + (report.connection.protocol.raw || '—') + ')' : 'not detected');
  md += '\n## Vehicle identity (from ECU, not a fixed database)\n\n';
  const v = report.vehicleIdentity || {};
  md += line('VIN from ECU', v.vin || 'not returned');
  md += line('VIN source', v.vinSource || 'none');
  md += line('Online VIN decode', v.vinDecoded ? JSON.stringify(v.vinDecoded) : 'not requested or unavailable');
  md += line('Decode source', v.vinDecodeSource || 'none');
  md += line('CALID', v.calid || 'not returned');
  md += line('CVN', v.cvn || 'not returned');
  md += line('ECU name', v.ecuName || 'not returned');
  md += '\n## DTCs read from the ECU\n\n';
  for (const [mode, label] of [['stored', 'Stored (Mode 03)'], ['pending', 'Pending (Mode 07)'], ['permanent', 'Permanent (Mode 0A)']]) {
    const m = report.dtcs && report.dtcs[mode];
    if (!m) { md += '- **' + label + ':** not read\n'; continue; }
    md += '- **' + label + ':** ' + m.status + (m.codes && m.codes.length ? ' — ' + m.codes.join(', ') : ' — no codes in the answered response') + (m.note ? ' (' + m.note + ')' : '') + '\n';
  }
  md += '\n## Live sensor evidence\n\n';
  const liveEntries = Object.values(report.liveData || {}).filter((s) => s.samples > 0);
  if (!liveEntries.length) md += '- No live PID samples recorded.\n';
  else {
    md += '| PID | Sensor | Latest | Samples | Range | Age / state |\n| --- | --- | --- | ---: | --- | --- |\n';
    for (const s of liveEntries) md += '| ' + s.pid + ' | ' + s.name + ' | ' + s.latest + (s.unit ? ' ' + s.unit : '') + ' | ' + s.samples + ' | ' + s.min + '–' + s.max + ' | ' + (s.stale ? 'stale' : 'fresh') + ' |\n';
  }
  md += '\n## Local triage (rule-based, not online AI)\n\n';
  const local = report.localTriage;
  if (!local) md += '- Local triage has not run.\n';
  else {
    md += '- Status: ' + local.rootCause.status + '. ' + local.rootCause.summary + '\n';
    md += '- Anomalies: ' + (local.abnormalities.length ? local.abnormalities.map((a) => a.title + ' (' + a.attention + ')').join('; ') : 'none triggered') + '\n';
    md += '- Active DTCs: ' + (local.summary.activeDtcCodes.length ? local.summary.activeDtcCodes.join(', ') : 'none in answered modes') + '\n';
    md += '- Hypotheses (possible causes, not confirmed):\n';
    if (!local.hypotheses.length) md += '  - None formed.\n';
    for (const h of local.hypotheses) md += '  ' + h.rank + '. **' + h.title + '** — ' + h.cause + ' (evidence: ' + (h.classification || (h.confirmed ? 'CONFIRMED' : 'POSSIBLE')) + ', ' + (h.confirmed ? 'confirmed by user test' : 'possible — not confirmed') + '; supporting ' + ((h.supportingEvidence || h.evidence || []).join(', ') || 'none') + '; contradicting ' + ((h.contradictingEvidence || []).join(', ') || 'none recorded') + ')\n';
  }
  md += '\n## Online AI analysis\n\n';
  const ai = report.onlineAI;
  md += line('Status', ai.status);
  md += line('Provider / model', [ai.provider, ai.model].filter(Boolean).join(' / ') || 'not configured');
  if (!ai.analysis) md += '- ' + (ai.note || 'No online AI analysis.') + '\n';
  else {
    md += '- Summary: ' + ai.analysis.summary + '\n';
    md += '- Abnormalities:\n';
    for (const a of ai.analysis.abnormalities) md += '  - ' + a.title + ' (' + a.attention + '): ' + a.detail + '\n';
    md += '- Hypotheses (possible, unless a user test confirmed one):\n';
    for (const h of ai.analysis.hypotheses) md += '  ' + h.rank + '. **' + h.title + '** — ' + h.cause + ' (' + (h.confirmed ? 'confirmed by user test' : 'possible — not confirmed') + ', evidence: ' + (h.classification || 'INSUFFICIENT_EVIDENCE') + '; supporting ' + ((h.supportingEvidence || h.evidence || []).join(', ') || 'none') + '; contradicting ' + ((h.contradictingEvidence || []).join(', ') || 'none recorded') + ')\n';
    md += '- Next tests:\n';
    for (const t of ai.analysis.nextTests) md += '  - ' + t.title + ': ' + t.how + ' Expected: ' + t.expected + (t.requiresConfirmation ? ' (active test — confirmation required)' : '') + '\n';
    md += '- Limitations: ' + ai.analysis.limitations.join(' ') + '\n';
  }
  md += '\n## Repair guidance\n\n';
  const plans = (ai.analysis && ai.analysis.repairPlan && ai.analysis.repairPlan.length ? ai.analysis.repairPlan : (local ? local.repairPlan : []));
  if (!plans.length) md += '- No repair guidance recorded yet.\n';
  for (const p of plans) {
    md += '### ' + p.title + '\n\n';
    md += line('Component', p.component || 'not named');
    md += line('Confirming test', p.confirmingTest);
    md += line('Tools / skills', (p.toolsSkills || []).join('; '));
    md += line('Repair method', p.repairMethod || (p.steps || []).join(' '));
    md += line('Driving risk', p.drivingRisk + (p.drivingRiskReason ? ' — ' + p.drivingRiskReason : ''));
    md += line('Expected result', p.expectedResult);
    md += line('Source', p.source || 'generic guidance');
    md += '\n';
  }
  md += '\n## Online knowledge sources\n\n';
  const sources = (report.onlineKnowledge && report.onlineKnowledge.sources) || [];
  if (!sources.length) md += '- No online technical sources retrieved in this session.\n';
  else {
    md += '- Retrieved: ' + (report.onlineKnowledge.retrievedAt || 'unknown') + '\n';
    for (const s of sources) md += '- [' + (s.title || s.id) + '](' + (s.url || '') + ') — ' + s.provider + ' — retrieved ' + (s.retrievedAt || 'unknown') + '\n';
  }
  md += '\n## Actions and confirmations\n\n';
  if (!(report.actions || []).length) md += '- No actions sent.\n';
  for (const a of report.actions || []) md += '- ' + a.at + ' — ' + a.command + ' — ' + a.status + (a.confirmedByUser ? ' (user-confirmed)' : '') + '\n';
  if (!(report.confirmations || []).length) md += '- No user-recorded confirmation tests.\n';
  for (const c of report.confirmations || []) md += '- ' + c.at + ' — ' + (c.testTitle || 'test') + ' — measured ' + c.value + ' ' + (c.unit || '') + ' vs limit ' + c.serviceLimit + ' — ' + (c.confirmsFault ? 'confirms hypothesis' : 'does not confirm') + '\n';
  md += '\n## Hardware validation evidence\n\n';
  md += line('Performed', report.hardwareValidation.performed ? 'yes — ' + report.hardwareValidation.status : 'no — ' + report.hardwareValidation.status);
  md += line('Reason', report.hardwareValidation.reason);
  md += '\n## Limitations\n\n';
  for (const l of report.limitations) md += '- ' + l + '\n';
  return md;
}
