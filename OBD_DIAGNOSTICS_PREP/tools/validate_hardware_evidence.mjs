// Validator for real OBD adapter/vehicle hardware-validation evidence.
// It NEVER creates evidence and never treats a simulator run as hardware
// validation. The evidence template under OBD_DIAGNOSTICS_PREP/validation/ is
// not evidence until a real run replaces its fields.

export function validateHardwareEvidence(e) {
  if (!e || typeof e !== 'object' || Array.isArray(e)) {
    return { status: 'INVALID', passed: false, missing: ['Evidence object is missing or not an object.'] };
  }
  const transport = e.transport && typeof e.transport === 'object' ? e.transport : null;
  const isSimulator = e.is_simulator === true || Boolean(transport && (transport.isSimulator === true || transport.kind === 'simulator'));
  if (isSimulator) {
    return {
      status: 'INVALID_SIMULATOR', passed: false,
      missing: ['Real adapter/vehicle evidence is required; a simulator run is not hardware validation.'],
      reason: 'Evidence is marked simulator (or uses the simulator transport).',
    };
  }
  const missing = [];
  const required = (cond, message) => { if (!cond) missing.push(message); };
  required(e.performed === true, 'A real hardware run must have performed=true.');
  required(e.performed_at, 'performed_at timestamp is missing.');
  required(e.tester, 'tester is missing.');
  required(e.browser, 'browser is missing.');
  const kinds = ['webserial', 'bluetooth', 'wsbridge'];
  required(transport && kinds.includes(transport.kind), 'A real transport kind (webserial/bluetooth/wsbridge) is missing.');
  required(e.adapter_identity && String(e.adapter_identity).trim(), 'adapter_identity from ATI is missing.');
  required(e.protocol_raw && String(e.protocol_raw).trim(), 'ATDPN protocol_raw is missing.');
  required(e.protocol_name && String(e.protocol_name).trim(), 'Decoded protocol_name is missing.');
  required(typeof e.battery_voltage_v === 'number' && Number.isFinite(e.battery_voltage_v), 'battery_voltage_v (ATRV) is missing.');
  required(e.ecu_identity_read === true, 'ECU Mode 09 identity read is missing.');
  const vin = e.vin_from_ecu;
  required(vin == null || /^[A-HJ-NPR-Z0-9]{17}$/.test(String(vin)), 'vin_from_ecu must be null (with an explicit note) or a 17-character VIN.');
  if (vin == null) required(e.vin_from_ecu_note && String(e.vin_from_ecu_note).trim(), 'vin_from_ecu is null and its note is missing.');
  const modes = e.dtc_modes && typeof e.dtc_modes === 'object' ? e.dtc_modes : {};
  for (const mode of ['stored', 'pending', 'permanent']) {
    const m = modes[mode];
    required(m && typeof m === 'object' && m.status && String(m.status).trim(), 'dtc_modes.' + mode + '.status is missing.');
    required(m && Array.isArray(m.codes), 'dtc_modes.' + mode + '.codes must be an array (an empty answered list is different from NO DATA).');
  }
  required(e.freeze_frame_returned != null, 'freeze_frame_returned boolean/result is missing.');
  required(typeof e.live_samples === 'number' && e.live_samples > 0, 'live_samples must record at least one real sample.');
  required(e.online_retrieval && e.online_retrieval.status, 'online_retrieval.status is missing.');
  required(e.online_ai && e.online_ai.status, 'online_ai.status is missing.');
  required(e.clear && typeof e.clear.executed === 'boolean', 'clear.executed is missing.');
  required(e.recheck && typeof e.recheck.run === 'boolean', 'recheck.run is missing.');
  required(e.report_files && Array.isArray(e.report_files) && e.report_files.length > 0, 'report_files is missing (export the real session report).');
  required(e.status === 'passed', 'Evidence status is not passed (currently ' + (e.status || 'unknown') + ').');
  if (e.online_ai && e.online_ai.status === 'ok') {
    required(e.online_ai.provider && e.online_ai.model, 'online_ai status is ok but provider/model is missing.');
  }
  if (missing.length) {
    return { status: 'INCOMPLETE', passed: false, missing, reason: 'The real hardware evidence is incomplete; it cannot validate the hardware yet.' };
  }
  return {
    status: 'PASSED', passed: true, missing: [],
    real_transport: transport.kind !== 'simulator',
    note: 'Validation of this evidence file passes. This is the app\'s evidence checker, not proof of vehicle compatibility or confirmed faults.',
  };
}
