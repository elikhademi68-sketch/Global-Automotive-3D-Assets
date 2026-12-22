// OBD-II service layer (SAE J1979 modes used by this product).
// Only read requests and the explicit Mode 04 clear are issued here.
// A missing answer is kept as missing; it is never converted to zero or to a
// guessed value.

import {
  DEFAULT_LIVE_PIDS, PID_SUPPORT_BASES, bytesToAscii, bytesToHex, decodeDtcPair, decodePid,
  parseSupportedBitmap,
} from './pids.mjs';

export const MODE_SERVICES = {
  '01': { response: 0x41, name: 'Current data' },
  '02': { response: 0x42, name: 'Freeze frame data' },
  '03': { response: 0x43, name: 'Stored DTCs' },
  '04': { response: 0x44, name: 'Clear DTCs and reset monitors' },
  '07': { response: 0x47, name: 'Pending DTCs' },
  '09': { response: 0x49, name: 'Vehicle information' },
  '0A': { response: 0x4A, name: 'Permanent DTCs' },
};

export function payloadBytes(payload) {
  if (!payload) return null;
  if (Array.isArray(payload)) return payload;
  if (Array.isArray(payload.bytes)) return payload.bytes;
  return null;
}

export function findServicePayload(result, service) {
  if (!result || !Array.isArray(result.payloads)) return null;
  for (const p of result.payloads) {
    const bytes = payloadBytes(p);
    if (bytes && bytes.length && bytes[0] === service) return bytes;
  }
  return null;
}

export async function readSupportedPids(elm, mode = '01', { baseList = PID_SUPPORT_BASES } = {}) {
  const reads = [];
  const supported = [];
  const notes = [];
  for (const base of baseList) {
    const request = mode + base;
    let result;
    try {
      result = await elm.obdRequest(request);
    } catch (err) {
      notes.push({ request, status: 'error', message: err && err.message ? err.message : String(err) });
      reads.push({ request, status: 'error', error: err && err.message ? err.message : String(err) });
      break;
    }
    const service = MODE_SERVICES[mode] ? MODE_SERVICES[mode].response : 0x40 + parseInt(mode, 16);
    const bytes = findServicePayload(result, service);
    if (result.status !== 'ok' || !bytes) {
      const status = result.status === 'noData' ? 'NO DATA' : result.status;
      notes.push({ request, status, message: result.error || 'No bitmap answered for this support group' });
      reads.push({ request, status, raw: result.raw || null });
      break;
    }
    if (bytes.length < 6) {
      notes.push({ request, status: 'SHORT', message: 'Support bitmap response was shorter than 4 data bytes' });
      reads.push({ request, status: 'SHORT', raw: result.raw || null });
      break;
    }
    const bitmapPid = parseInt(base, 16);
    const replyPid = bytes[1];
    if (replyPid !== bitmapPid) {
      notes.push({ request, status: 'MISMATCH', message: 'Reply PID was 0x' + replyPid.toString(16).toUpperCase() + ', expected 0x' + base });
      reads.push({ request, status: 'MISMATCH', raw: result.raw || null });
      break;
    }
    const bitmap = bytes.slice(2, 6);
    const pids = parseSupportedBitmap(base, bitmap);
    if (pids == null) {
      notes.push({ request, status: 'UNREADABLE', message: 'Could not decode support bitmap' });
      reads.push({ request, status: 'UNREADABLE', raw: result.raw || null });
      break;
    }
    supported.push(...pids);
    reads.push({ request, status: 'OK', pids, bitmap: bitmap.map((n) => n.toString(16).toUpperCase().padStart(2, '0')).join(' '), raw: result.raw || null });
    if (pids.length === 0) break;
  }
  return { supported: [...new Set(supported)].sort(), reads, notes, complete: !notes.some((n) => n.status !== 'NO DATA' && n.status !== 'OK') };
}

export async function readPid(elm, pid) {
  const key = String(pid).toUpperCase().padStart(2, '0');
  let result;
  try {
    result = await elm.obdRequest('01' + key);
  } catch (err) {
    return { pid: key, ok: false, status: 'ERROR', error: err && err.message ? err.message : String(err), at: new Date().toISOString() };
  }
  const bytes = findServicePayload(result, MODE_SERVICES['01'].response);
  if (result.status === 'noData' || !bytes) {
    return { pid: key, ok: false, noData: result.status === 'noData', status: result.status, raw: result.raw || null, at: result.at, error: result.error || 'No data returned for PID 0x' + key };
  }
  if (bytes[1] !== parseInt(key, 16)) {
    return { pid: key, ok: false, status: 'PID_MISMATCH', raw: result.raw || null, at: result.at, error: 'Reply PID did not match request 0x' + key };
  }
  const decoded = decodePid(key, bytes.slice(2));
  return {
    ...decoded,
    ok: true,
    status: 'OK',
    raw: result.raw || null,
    request: result.request,
    at: result.at || new Date().toISOString(),
  };
}

export async function readLiveBatch(elm, pids = DEFAULT_LIVE_PIDS) {
  const readings = [];
  for (const pid of pids) {
    readings.push(await readPid(elm, pid));
  }
  return readings;
}

function parseDtcPayload(result, mode) {
  const service = MODE_SERVICES[mode].response;
  const bytes = findServicePayload(result, service);
  if (result.status === 'noData' || !bytes) {
    return {
      mode,
      ok: false,
      supported: null,
      noData: result.status === 'noData',
      status: result.status,
      raw: result.raw || null,
      error: result.error || null,
      codes: [],
      note: mode === '03'
        ? 'The ECU did not answer Mode 03; no stored-code list is claimed.'
        : 'NO DATA for Mode ' + mode + ': the mode may be unsupported or may have no codes; the two cannot be distinguished from this answer.',
    };
  }
  const data = bytes.slice(1);
  const codes = [];
  for (let i = 0; i + 1 < data.length; i += 2) {
    if (data[i] === 0 && data[i + 1] === 0) break;
    codes.push(decodeDtcPair(data[i], data[i + 1]));
  }
  return {
    mode,
    ok: true,
    supported: true,
    status: 'OK',
    raw: result.raw || null,
    at: result.at || new Date().toISOString(),
    codes,
    note: codes.length ? null : 'The ECU returned a valid response with no DTC pairs.',
  };
}

export async function readDtcMode(elm, mode) {
  let result;
  try {
    result = await elm.obdRequest(mode);
  } catch (err) {
    return { mode, ok: false, supported: null, status: 'ERROR', error: err && err.message ? err.message : String(err), codes: [], at: new Date().toISOString() };
  }
  return parseDtcPayload(result, mode);
}

export async function readAllDtcs(elm) {
  const stored = await readDtcMode(elm, '03');
  const pending = await readDtcMode(elm, '07');
  const permanent = await readDtcMode(elm, '0A');
  return {
    readAt: new Date().toISOString(),
    stored,
    pending,
    permanent,
    anyCodes: stored.codes.length + pending.codes.length + permanent.codes.length > 0,
  };
}

function cleanAscii(data) {
  return bytesToAscii(data).replace(/\u0000/g, '').trim();
}

export function extractMode09Text(bytes, pid) {
  if (!bytes || bytes.length < 3) return { text: '', rawData: [], note: 'Response too short' };
  const data = bytes.slice(2);
  // Mode 09 PID 02 responses often carry a leading message-count byte (0x01).
  const textAll = cleanAscii(data);
  const rawData = data.slice();
  let candidate = data;
  if (candidate[0] === 0x01) candidate = candidate.slice(1);
  const text = cleanAscii(candidate);
  if (pid === '02') {
    const vin = /[A-HJ-NPR-Z0-9]{17}/.exec(textAll.toUpperCase());
    if (vin) return { text: vin[0], rawData, note: null };
    const fallback = /[A-Z0-9]{17}/.exec(text.toUpperCase());
    if (fallback) return { text: fallback[0], rawData, note: 'VIN read as 17 alphanumeric characters; check the ECU source string.' };
    return { text: textAll || text, rawData, note: text ? 'Response did not contain a 17-character VIN.' : 'Response contained no printable VIN text.' };
  }
  return { text: text || textAll, rawData, note: text || textAll ? null : 'Response contained no printable text.' };
}

export async function readMode09Pid(elm, pid) {
  const key = String(pid).toUpperCase().padStart(2, '0');
  let result;
  try {
    result = await elm.obdRequest('09' + key);
  } catch (err) {
    return { pid: key, ok: false, status: 'ERROR', error: err && err.message ? err.message : String(err), text: null, raw: null, at: new Date().toISOString() };
  }
  const bytes = findServicePayload(result, MODE_SERVICES['09'].response);
  if (result.status === 'noData' || !bytes) {
    return { pid: key, ok: false, noData: result.status === 'noData', status: result.status, error: result.error || 'NO DATA', text: null, raw: result.raw || null, at: result.at };
  }
  if (bytes[1] !== parseInt(key, 16)) {
    return { pid: key, ok: false, status: 'PID_MISMATCH', error: 'Reply PID did not match Mode 09 PID 0x' + key, text: null, raw: result.raw || null, at: result.at };
  }
  const extracted = extractMode09Text(bytes, key);
  return {
    pid: key,
    ok: true,
    status: 'OK',
    text: extracted.text,
    rawData: bytesToHex(extracted.rawData),
    note: extracted.note,
    raw: result.raw || null,
    at: result.at || new Date().toISOString(),
  };
}

export async function identifyFromEcu(elm) {
  const fields = {};
  const sources = [];
  const reads = [['vin', '02'], ['calid', '04'], ['cvn', '06'], ['ecuName', '0A']];
  for (const [field, pid] of reads) {
    const res = await readMode09Pid(elm, pid);
    fields[field] = res.ok && res.text ? res.text : null;
    sources.push({ field, pid: '09' + pid, ok: res.ok, status: res.status, text: res.text, note: res.note, raw: res.raw, at: res.at });
  }
  return {
    readAt: new Date().toISOString(),
    fields,
    sources,
    vin: fields.vin || null,
    calid: fields.calid || null,
    cvn: fields.cvn || null,
    ecuName: fields.ecuName || null,
    note: fields.vin ? null : 'VIN was not returned by Mode 09 PID 02; no VIN is inferred or invented.',
  };
}

export function parseMode02(bytes, pid) {
  if (!bytes || bytes.length < 3) return null;
  if (bytes[0] !== MODE_SERVICES['02'].response || bytes[1] !== parseInt(pid, 16)) return null;
  return { frame: bytes[2], data: bytes.slice(3) };
}

export async function readFreezeFrame(elm, dtcCode = null) {
  let dtcResult;
  try {
    dtcResult = await elm.obdRequest('020200');
  } catch (err) {
    return { ok: false, status: 'ERROR', error: err && err.message ? err.message : String(err), dtc: dtcCode || null, readings: [], supportedPids: [], raw: null, at: new Date().toISOString() };
  }
  const bytes = findServicePayload(dtcResult, MODE_SERVICES['02'].response);
  const parsedDtc = bytes ? parseMode02(bytes, '02') : null;
  const frameDtc = parsedDtc && parsedDtc.data.length >= 2 && (parsedDtc.data[0] || parsedDtc.data[1])
    ? decodeDtcPair(parsedDtc.data[0], parsedDtc.data[1])
    : null;
  if (dtcResult.status === 'noData' || !parsedDtc || !frameDtc) {
    return {
      ok: false,
      status: dtcResult.status === 'noData' ? 'NO DATA' : 'NO FREEZE FRAME',
      error: dtcResult.error || null,
      dtc: dtcCode || frameDtc || null,
      frameDtc,
      readings: [],
      supportedPids: [],
      raw: dtcResult.raw || null,
      at: new Date().toISOString(),
      note: 'No freeze-frame DTC answered. Mode 02 may be unsupported or no freeze frame may be stored; this is not treated as a fault or as proof.',
    };
  }
  const bitmapRes = await elm.obdRequest('020000');
  const bitmapBytes = findServicePayload(bitmapRes, MODE_SERVICES['02'].response);
  const bitmapParsed = bitmapBytes ? parseMode02(bitmapBytes, '00') : null;
  const support = bitmapParsed && bitmapParsed.data.length >= 4 ? parseSupportedBitmap('00', bitmapParsed.data.slice(0, 4)) : null;
  const wanted = ['04', '05', '0B', '0C', '0D', '0F', '10', '11', '1F', '42'];
  const supportedPids = support ? wanted.filter((p) => support.includes(p)) : [];
  const readings = [];
  for (const pid of supportedPids) {
    const res = await elm.obdRequest('02' + pid + '00');
    const pBytes = findServicePayload(res, MODE_SERVICES['02'].response);
    const p = pBytes ? parseMode02(pBytes, pid) : null;
    if (!p) {
      readings.push({ pid, ok: false, status: res.status, raw: res.raw || null, at: res.at, error: 'No freeze-frame value answered for PID 0x' + pid });
      continue;
    }
    const decoded = decodePid(pid, p.data);
    readings.push({ ...decoded, ok: true, status: 'OK', frame: p.frame, raw: res.raw || null, at: res.at });
  }
  return {
    ok: true,
    status: 'OK',
    dtc: dtcCode || frameDtc,
    frameDtc,
    frame: parsedDtc.frame,
    supportedPids: support,
    readings,
    raw: dtcResult.raw || null,
    at: dtcResult.at || new Date().toISOString(),
    note: support ? null : 'Freeze-frame PID bitmap was not readable; no readings are shown for unsupported PIDs.',
  };
}

export async function readStoredFreezeFrames(elm, storedCodes, { limit = 3 } = {}) {
  const frames = [];
  const codes = (storedCodes || []).slice(0, limit);
  for (const code of codes) {
    const frame = await readFreezeFrame(elm, code);
    frames.push({ requestedFor: code, ...frame });
  }
  return {
    frames,
    truncated: (storedCodes || []).length > limit,
    totalStoredCodes: (storedCodes || []).length,
    note: (storedCodes || []).length > limit ? 'Only the first ' + limit + ' stored codes were queried for freeze frames to limit bus traffic.' : null,
  };
}

export const MIN_CLEAR_VOLTAGE = 12.0;

export function clearGuard({ connected, voltage, storedCodes = [], pendingCodes = [], confirmed }) {
  const reasons = [];
  if (!connected) reasons.push('No adapter is connected.');
  if (voltage == null) reasons.push('Battery voltage was not read; clear is disabled until voltage is known.');
  else if (voltage < MIN_CLEAR_VOLTAGE) reasons.push('Battery voltage ' + voltage.toFixed(2) + ' V is below the ' + MIN_CLEAR_VOLTAGE.toFixed(1) + ' V clear threshold.');
  if (!storedCodes.length && !pendingCodes.length) reasons.push('No stored or pending DTCs are present in the current ECU read.');
  if (confirmed !== true) reasons.push('Explicit user confirmation is required (type CLEAR in the confirmation dialog).');
  return { allowed: reasons.length === 0, reasons, minVoltage: MIN_CLEAR_VOLTAGE };
}

export async function clearDtcsWithConfirm(elm, options = {}) {
  const guard = clearGuard(options);
  if (!guard.allowed) return { ok: false, status: 'BLOCKED', reasons: guard.reasons, guard, response: null };
  let result;
  try {
    result = await elm.obdRequest('04');
  } catch (err) {
    return { ok: false, status: 'ERROR', error: err && err.message ? err.message : String(err), guard, response: null };
  }
  const bytes = findServicePayload(result, MODE_SERVICES['04'].response);
  if (result.status === 'noData' || !bytes) {
    return { ok: false, status: result.status, error: result.error || 'Mode 04 did not return a $44 positive response.', guard, response: result };
  }
  return {
    ok: true,
    status: 'OK',
    response: result,
    message: 'Mode 04 was acknowledged by the ECU. This clears emission-related codes and does not prove a repair.',
    guard,
  };
}

export function decodeDtcFromBytes(b1, b2) {
  return decodeDtcPair(b1, b2);
}
