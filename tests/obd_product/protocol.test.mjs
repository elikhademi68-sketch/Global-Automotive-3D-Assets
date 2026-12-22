import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  parseSupportedBitmap, buildSupportedBitmap, decodePid, decodeDtcPair, encodeDtcPair, PID_DEFS,
} from '../../OBD_DIAGNOSTICS_PREP/app/core/pids.mjs';
import {
  parseElmResponse, parseObdResponse, parseVoltage, describeProtocol, reassembleCanFrames, Elm327Client,
} from '../../OBD_DIAGNOSTICS_PREP/app/core/elm327.mjs';
import {
  readSupportedPids, readPid, readAllDtcs, identifyFromEcu, readStoredFreezeFrames, clearGuard,
  clearDtcsWithConfirm, readFreezeFrame,
} from '../../OBD_DIAGNOSTICS_PREP/app/core/obd2.mjs';
import { encodeIsoTp, decodeUdsResponse, parseUdsVINResponse, parseUdsDtc, encodeReadDataByIdentifier, encodeReadDtcInformation, parseReadDtcInformation } from '../../OBD_DIAGNOSTICS_PREP/app/core/uds.mjs';
import { SimulatorTransport } from '../../OBD_DIAGNOSTICS_PREP/app/core/transports.mjs';

test('PID decoders use the public OBD-II formulas and do not invent values', () => {
  assert.equal(decodePid('0C', [0x0D, 0x48]).value, 850);
  assert.equal(decodePid('05', [0x80]).value, 88);
  assert.equal(decodePid('0D', [0x64]).value, 100);
  assert.equal(decodePid('06', [0x80]).value, 0);
  assert.ok(Math.abs(decodePid('06', [0x84]).value - 3.125) < 0.001);
  assert.ok(Math.abs(decodePid('10', [0x01, 0x40]).value - 3.2) < 0.001);
  assert.ok(Math.abs(decodePid('42', [0x35, 0xE8]).value - 13.8) < 0.001);
  const tooShort = decodePid('0C', [0x0D]);
  assert.equal(tooShort.value, null);
  assert.match(tooShort.display, /too short/i);
  assert.equal(PID_DEFS['0C'].unit, 'rpm');
  assert.equal(decodeDtcPair(0x03, 0x00), 'P0300');
  assert.equal(decodeDtcPair(0x41, 0x23), 'C0123');
  assert.deepEqual(encodeDtcPair('P0300'), [0x03, 0x00]);
});

test('supported PID bitmaps round-trip and use the documented bit order', () => {
  const pids = ['0C', '0D', '05', '42', '5C'];
  const bits = buildSupportedBitmap('40', pids);
  assert.deepEqual(parseSupportedBitmap('40', bits), ['42', '5C']);
  assert.deepEqual(parseSupportedBitmap('00', buildSupportedBitmap('00', ['01', '0C', '0D', '1F', '20'])), ['01', '0C', '0D', '1F', '20']);
  assert.deepEqual(parseSupportedBitmap('20', buildSupportedBitmap('20', ['21', '2F', '33', '40'])), ['21', '2F', '33', '40']);
});

test('ELM327 text parser distinguishes data, NO DATA, errors and protocol metadata', () => {
  const ok = parseElmResponse('41 0C 0D 48\r\r>', { command: '010C' });
  assert.equal(ok.status, 'ok');
  assert.deepEqual(ok.dataLines, ['41 0C 0D 48']);
  const noData = parseElmResponse('NO DATA\r\r>', { command: '0120' });
  assert.equal(noData.status, 'noData');
  const unable = parseElmResponse('SEARCHING...\rUNABLE TO CONNECT\r\r>', { command: '0100' });
  assert.equal(unable.status, 'unable_to_connect');
  assert.equal(parseVoltage('13.8V'), 13.8);
  assert.equal(parseVoltage('no voltage'), null);
  const proto = describeProtocol('A6');
  assert.equal(proto.id, '6');
  assert.equal(proto.auto, true);
  assert.match(proto.name, /15765-4 CAN/);
  assert.equal(describeProtocol('A0').detected, false);
});

test('multi-frame Mode 09 VIN and CAN framed payloads reassemble without inventing bytes', () => {
  const vin = 'S1MULAT0R00000017';
  const bytes = [0x49, 0x02, 0x01, ...vin.split('').map((c) => c.charCodeAt(0))];
  const text = '014\r' + bytes.map((b) => b.toString(16).toUpperCase().padStart(2, '0')).join(' ') + '\r\r>';
  const parsed = parseObdResponse(text, { command: '0902' });
  assert.equal(parsed.status, 'ok');
  const payload = parsed.payloads[0].bytes;
  assert.deepEqual(payload, bytes);
  const canFrames = [
    '7E8 10 14 49 02 01 53 31 4D 55 4C 41 54',
    '7E8 21 30 52 30 30 30 30 30 30 31 37',
  ];
  const reassembled = reassembleCanFrames(canFrames);
  assert.equal(reassembled.length, 1);
  assert.equal(reassembled[0].bytes.length, 20);
  assert.deepEqual(reassembled[0].bytes.slice(0, 3), [0x49, 0x02, 0x01]);
  const multiEcu = reassembleCanFrames(['7E8 04 41 0C 0D 48', '7E9 03 43 03 00']);
  assert.equal(multiEcu.length, 2);
  assert.deepEqual(multiEcu.map((p) => p.header), ['7E8', '7E9']);
  assert.deepEqual(multiEcu[0].bytes, [0x41, 0x0C, 0x0D, 0x48]);
  assert.deepEqual(multiEcu[1].bytes, [0x43, 0x03, 0x00]);
});

test('ISO-TP / UDS codecs encode and decode single and multi-frame payloads', () => {
  const single = encodeIsoTp([0x22, 0xF1, 0x90]);
  assert.deepEqual(single, [[0x03, 0x22, 0xF1, 0x90]]);
  const multi = encodeIsoTp(Array.from({ length: 20 }, (_, i) => i));
  assert.equal(multi.length, 3);
  assert.equal(multi[0][0] >> 4, 1);
  assert.equal(multi[1][0] >> 4, 2);
  assert.deepEqual(encodeReadDataByIdentifier('F190'), [0x22, 0xF1, 0x90]);
  const ok = decodeUdsResponse([0x62, 0xF1, 0x90, 0x53, 0x31]);
  assert.equal(ok.ok, true);
  const neg = decodeUdsResponse([0x7F, 0x22, 0x31]);
  assert.equal(neg.ok, false);
  assert.equal(neg.nrc, 0x31);
  const vin = parseUdsVINResponse([0x62, 0xF1, 0x90, ...'S1MULAT0R00000017'.split('').map((c) => c.charCodeAt(0))]);
  assert.equal(vin.vin, 'S1MULAT0R00000017');
  const dtc = parseUdsDtc([0x03, 0x00, 0x00, 0x09]);
  assert.equal(typeof dtc.code, 'string');
  assert.equal(dtc.statusFlags.confirmedDtc, true);
  assert.equal(dtc.confirmed, true);
  assert.deepEqual(encodeReadDtcInformation(), [0x19, 0x02, 0xff]);
  const info = parseReadDtcInformation([0x59, 0x02, 0xff, 0x03, 0x00, 0x00, 0x09]);
  assert.equal(info.ok, true);
  assert.equal(info.statusAvailabilityMask, 0xff);
  assert.equal(info.dtcs.length, 1);
  assert.equal(info.dtcs[0].statusFlags.confirmedDtc, true);
  assert.match(info.note, /read-only/i);
});

test('simulator adapter speaks ELM327 and OBD-II end to end', async () => {
  const transport = new SimulatorTransport();
  const elm = new Elm327Client({ defaultTimeoutMs: 1200, initTimeoutMs: 2000 });
  const info = await transport.connect();
  assert.equal(info.isSimulator, true);
  elm.attach(transport);
  const init = await elm.init();
  assert.equal(init.protocol.id, '6');
  assert.equal(init.voltage, 13.8);
  assert.match(init.adapterIdentity, /SIMULATOR/);
  const supported = await readSupportedPids(elm);
  assert.ok(supported.supported.includes('0C'));
  assert.ok(supported.supported.includes('42'));
  const rpm = await readPid(elm, '0C');
  assert.equal(rpm.ok, true);
  assert.ok(rpm.value > 700 && rpm.value < 1200);
  const unsupported = await readPid(elm, '99');
  assert.equal(unsupported.ok, false);
  assert.equal(unsupported.noData, true);
  const dtcs = await readAllDtcs(elm);
  assert.equal(dtcs.stored.ok, true);
  assert.deepEqual(dtcs.stored.codes, ['P0300']);
  assert.equal(dtcs.pending.ok, true);
  assert.deepEqual(dtcs.pending.codes, []);
  assert.equal(dtcs.permanent.ok, true);
  assert.deepEqual(dtcs.permanent.codes, ['P0300']);
  const id = await identifyFromEcu(elm);
  assert.equal(id.vin, 'S1MULAT0R00000017');
  assert.equal(id.calid, 'SIMCALID00000001');
  const frames = await readStoredFreezeFrames(elm, dtcs.stored.codes, { limit: 1 });
  assert.equal(frames.frames.length, 1);
  assert.equal(frames.frames[0].ok, true);
  assert.ok(frames.frames[0].readings.some((r) => r.pid === '0C' && r.ok));
  await transport.disconnect();
  elm.detach();
});

test('ELM327 reports an ECU timeout explicitly and keeps malformed responses distinguishable', async () => {
  const noResponse = {
    connected: true, kind: 'fake', label: 'No-response transport', isSimulator: false,
    onData() { return () => {}; }, onState() { return () => {}; }, async write() {}, async disconnect() { this.connected = false; },
  };
  const elm = new Elm327Client({ defaultTimeoutMs: 20 });
  elm.attach(noResponse);
  await assert.rejects(() => elm.send('ATZ', { timeoutMs: 20 }), (err) => err.code === 'TIMEOUT' && /within 20 ms/.test(err.message));
  elm.detach();
  const partial = parseObdResponse('41 0C 0D\r\r>', { command: '010C' });
  assert.equal(partial.status, 'ok');
  assert.equal(partial.payloads[0].bytes.length, 3);
  assert.equal(decodePid('0C', partial.payloads[0].bytes.slice(2)).value, null);
  const malformed = parseElmResponse('41 0C XY\r\r>', { command: '010C' });
  assert.ok(Array.isArray(malformed.dataLines));
  const unsupported = parseElmResponse('61 00\r\r>', { command: '0600' });
  assert.equal(unsupported.status, 'ok');
});

test('clear guard blocks low voltage, missing confirmation and empty DTC lists', async () => {
  const blocked = clearGuard({ connected: true, voltage: 11.4, storedCodes: ['P0300'], pendingCodes: [], confirmed: true });
  assert.equal(blocked.allowed, false);
  assert.ok(blocked.reasons.some((r) => r.includes('below')));
  const noConfirm = clearGuard({ connected: true, voltage: 13.8, storedCodes: ['P0300'], pendingCodes: [], confirmed: false });
  assert.equal(noConfirm.allowed, false);
  assert.ok(noConfirm.reasons.some((r) => r.includes('Explicit user confirmation')));
  const noCodes = clearGuard({ connected: true, voltage: 13.8, storedCodes: [], pendingCodes: [], confirmed: true });
  assert.equal(noCodes.allowed, false);
  const fake = { obdRequest: async (req) => ({ status: 'ok', raw: '44\r\r>', payloads: [{ bytes: [0x44] }], request: req, at: new Date().toISOString() }) };
  const ok = await clearDtcsWithConfirm(fake, { connected: true, voltage: 13.8, storedCodes: ['P0300'], pendingCodes: [], confirmed: true });
  assert.equal(ok.ok, true);
  assert.match(ok.message, /does not prove a repair/i);
});
