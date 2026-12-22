// Small ISO 15765-2 / ISO 14229 (UDS) codec used for optional read-only UDS
// identity probes and for unit tests. It is not a flashing or actuator API.

export function encodeIsoTp(payload) {
  const data = [...payload];
  if (data.length <= 7) return [[data.length, ...data]];
  const frames = [];
  const length = data.length;
  frames.push([0x10 | ((length >> 8) & 0x0f), length & 0xff, ...data.slice(0, 6)]);
  let offset = 6;
  let seq = 1;
  while (offset < length) {
    const chunk = data.slice(offset, offset + 7);
    frames.push([0x20 | (seq & 0x0f), ...chunk]);
    offset += 7;
    seq = (seq + 1) & 0x0f;
  }
  return frames;
}

export function encodeReadDataByIdentifier(did) {
  const n = typeof did === 'number' ? did : parseInt(String(did).replace(/^0x/i, ''), 16);
  if (!Number.isFinite(n) || n < 0 || n > 0xffff) throw new Error('Invalid UDS data identifier: ' + did);
  return [0x22, (n >> 8) & 0xff, n & 0xff];
}

export function decodeUdsResponse(bytes) {
  if (!Array.isArray(bytes) || !bytes.length) return { ok: false, error: 'Empty UDS response' };
  if (bytes[0] === 0x7f) {
    return {
      ok: false,
      negative: true,
      service: bytes[1] ?? null,
      code: bytes[2] ?? null,
      nrc: bytes[2] ?? null,
      name: nrcName(bytes[2] ?? null),
    };
  }
  return {
    ok: true,
    positive: true,
    service: bytes[0],
    data: bytes.slice(1),
  };
}

export function nrcName(code) {
  const names = {
    0x10: 'General reject', 0x11: 'Service not supported', 0x12: 'Sub-function not supported', 0x13: 'Incorrect message length or invalid format',
    0x14: 'Response too long', 0x21: 'Busy repeat request', 0x22: 'Conditions not correct', 0x24: 'Request sequence error',
    0x31: 'Request out of range', 0x33: 'Security access denied', 0x35: 'Invalid key', 0x36: 'Exceed number of attempts',
    0x37: 'Required time delay not expired', 0x70: 'Upload/download not accepted', 0x71: 'Transfer data suspended',
    0x72: 'General programming failure', 0x73: 'Wrong block sequence counter', 0x78: 'Request correctly received — response pending',
    0x7e: 'Sub-function not supported in active session', 0x7f: 'Service not supported in active session',
  };
  return names[code] || 'Unknown NRC';
}

export function parseUdsVINResponse(bytes) {
  const decoded = decodeUdsResponse(bytes);
  if (!decoded.ok) return { ...decoded, vin: null };
  if (decoded.service !== 0x62) return { ...decoded, vin: null, error: 'Expected positive ReadDataByIdentifier response 0x62' };
  const did = (decoded.data[0] << 8) | decoded.data[1];
  if (did !== 0xf190) return { ...decoded, vin: null, error: 'Response DID was 0x' + did.toString(16).toUpperCase() + ', expected 0xF190' };
  const vinBytes = decoded.data.slice(2).filter((n) => n >= 32 && n <= 126);
  const vin = String.fromCharCode(...vinBytes).trim();
  return { ...decoded, did, vin: vin || null };
}

export function encodeReadDtcInformation({ subfunction = 0x02, statusMask = 0xff } = {}) {
  return [0x19, subfunction & 0x7f, statusMask & 0xff];
}

export function parseReadDtcInformation(bytes) {
  if (!Array.isArray(bytes) || bytes.length < 3) return { ok: false, error: 'Empty or short UDS 0x19 response' };
  if (bytes[0] === 0x7f) return decodeUdsResponse(bytes);
  if (bytes[0] !== 0x59) return { ok: false, error: 'Expected positive ReadDTCInformation response 0x59' };
  const subfunction = bytes[1];
  const statusAvailabilityMask = bytes[2];
  const dtcs = [];
  if (subfunction === 0x02 || subfunction === 0x42) {
    for (let i = 3; i + 3 < bytes.length; i += 4) {
      const dtc = parseUdsDtc(bytes.slice(i, i + 4));
      if (dtc) dtcs.push({ ...dtc, recordBytes: bytes.slice(i, i + 4) });
    }
  }
  return {
    ok: true,
    positive: true,
    service: 0x59,
    subfunction,
    statusAvailabilityMask,
    dtcs,
    note: 'UDS 0x19 is a read-only DTC information response. Codec/test only; a live UDS probe was not necessarily run on this vehicle.',
  };
}

export function parseUdsDtc(bytes) {
  if (!Array.isArray(bytes) || bytes.length < 4) return null;
  // 3-byte UDS DTC format: first two bits are the system category in the
  // 24-bit value; the display form uses the same P/C/B/U + 4 hex digits.
  const b1 = bytes[0];
  const b2 = bytes[1];
  const b3 = bytes[2];
  const value = (b1 << 16) | (b2 << 8) | b3;
  const letter = ['P', 'C', 'B', 'U'][(b1 >> 6) & 3];
  const digits = (value & 0x3fffff).toString(16).toUpperCase().padStart(5, '0');
  const status = bytes[3];
  return {
    code: letter + digits.slice(1),
    raw: Array.from(bytes.slice(0, 3)).map((n) => n.toString(16).toUpperCase().padStart(2, '0')).join(' '),
    statusByte: status,
    statusFlags: {
      confirmedDtc: Boolean(status & 0x08),
      pendingDtc: Boolean(status & 0x04),
      testFailed: Boolean(status & 0x01),
      testFailedThisOperationCycle: Boolean(status & 0x40),
      testNotCompletedThisOperationCycle: Boolean(status & 0x80),
    },
    confirmed: Boolean(status & 0x08),
  };
}
