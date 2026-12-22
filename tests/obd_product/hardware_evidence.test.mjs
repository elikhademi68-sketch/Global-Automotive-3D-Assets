import { test } from 'node:test';
import assert from 'node:assert/strict';
import { validateHardwareEvidence } from '../../OBD_DIAGNOSTICS_PREP/tools/validate_hardware_evidence.mjs';

function completeEvidence(overrides = {}) {
  return {
    status: 'passed', performed: true, performed_at: '2026-12-22T00:00:00Z', tester: 'fixture', browser: 'fixture browser',
    transport: { kind: 'webserial', isSimulator: false }, adapter_identity: 'ELM327 v2.1 (fixture)', protocol_raw: 'A6',
    protocol_name: 'ISO 15765-4 CAN (11-bit, 500 kbps)', battery_voltage_v: 13.8, ecu_identity_read: true,
    vin_from_ecu: '1HGCM82633A004352', vin_from_ecu_note: null,
    dtc_modes: { stored: { status: 'OK', codes: [] }, pending: { status: 'OK', codes: [] }, permanent: { status: 'OK', codes: [] } },
    freeze_frame_returned: true, live_samples: 20,
    online_retrieval: { status: 'ok', providers: [], sources: [] },
    online_ai: { status: 'ok', provider: 'fixture provider', model: 'fixture-model', confirmed_causes: 0 },
    clear: { executed: false, pre_clear_codes: [], post_clear_stored: [] },
    recheck: { run: true, returned_codes: [], new_codes: [] },
    user_confirmation_tests: [], report_files: ['report.json'], gaps: [], is_simulator: false,
    ...overrides,
  };
}

test('hardware evidence validator rejects simulator evidence as hardware validation', () => {
  const result = validateHardwareEvidence(completeEvidence({ transport: { kind: 'simulator', isSimulator: true }, is_simulator: true }));
  assert.equal(result.passed, false);
  assert.equal(result.status, 'INVALID_SIMULATOR');
  assert.match(result.missing[0], /simulator/i);
});

test('hardware evidence validator lists every missing real-device check', () => {
  const result = validateHardwareEvidence(completeEvidence({
    performed: false, transport: { kind: 'ble-mystery' }, adapter_identity: '', protocol_raw: '', protocol_name: '',
    battery_voltage_v: null, ecu_identity_read: false, vin_from_ecu: null, vin_from_ecu_note: null,
    dtc_modes: { stored: { status: '', codes: [] }, pending: null, permanent: { status: 'NO DATA' } },
    live_samples: 0, report_files: [], status: 'not_run',
  }));
  assert.equal(result.passed, false);
  assert.equal(result.status, 'INCOMPLETE');
  for (const text of ['performed=true', 'transport kind', 'adapter_identity', 'protocol_raw', 'battery_voltage_v', 'ECU Mode 09', 'vin_from_ecu', 'dtc_modes.pending', 'live_samples', 'report_files', 'status is not passed']) {
    assert.ok(result.missing.some((m) => m.includes(text)), 'missing list should include ' + text + ': ' + JSON.stringify(result.missing));
  }
});

test('hardware evidence validator passes a complete real-transport fixture (test fixture, not vehicle proof)', () => {
  const result = validateHardwareEvidence(completeEvidence());
  assert.equal(result.passed, true);
  assert.equal(result.status, 'PASSED');
  assert.equal(result.real_transport, true);
  assert.match(result.note, /not proof of vehicle compatibility/i);
  const noVin = validateHardwareEvidence(completeEvidence({ vin_from_ecu: null, vin_from_ecu_note: 'Mode 09 PID 02 returned NO DATA from this ECU.' }));
  assert.equal(noVin.passed, true);
});
