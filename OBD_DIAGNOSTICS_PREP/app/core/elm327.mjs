// ELM327 command/response layer. It is transport-agnostic: Web Serial,
// Web Bluetooth, a WebSocket bridge or the explicitly-labelled simulator all
// provide the same write/onData interface.
//
// Nothing in this module invents a response. Error strings, empty responses and
// unsupported modes are returned as their own states so the UI can tell the user
// the difference between "no codes" and "not supported / no data".

export class Elm327Error extends Error {
  constructor(code, message, detail) {
    super(message);
    this.name = 'Elm327Error';
    this.code = code;
    this.detail = detail || null;
  }
}

export const PROTOCOLS = {
  1: { id: '1', name: 'SAE J1850 PWM', bus: 'J1850 PWM', nominal: '41.6 kbps', pins: '2, 10' },
  2: { id: '2', name: 'SAE J1850 VPW', bus: 'J1850 VPW', nominal: '10.4 kbps', pins: '2, 10' },
  3: { id: '3', name: 'ISO 9141-2', bus: 'ISO 9141-2', nominal: '10.4 kbps', pins: '7, 15' },
  4: { id: '4', name: 'ISO 14230-4 KWP (5 baud init)', bus: 'ISO 14230-4 KWP', nominal: '10.4 kbps', pins: '7, 15' },
  5: { id: '5', name: 'ISO 14230-4 KWP (fast init)', bus: 'ISO 14230-4 KWP', nominal: '10.4 kbps', pins: '7, 15' },
  6: { id: '6', name: 'ISO 15765-4 CAN (11-bit, 500 kbps)', bus: 'ISO 15765-4 CAN', nominal: '500 kbps', pins: '6, 14' },
  7: { id: '7', name: 'ISO 15765-4 CAN (29-bit, 500 kbps)', bus: 'ISO 15765-4 CAN', nominal: '500 kbps', pins: '6, 14' },
  8: { id: '8', name: 'ISO 15765-4 CAN (11-bit, 250 kbps)', bus: 'ISO 15765-4 CAN', nominal: '250 kbps', pins: '6, 14' },
  9: { id: '9', name: 'ISO 15765-4 CAN (29-bit, 250 kbps)', bus: 'ISO 15765-4 CAN', nominal: '250 kbps', pins: '6, 14' },
  A: { id: 'A', name: 'SAE J1939 CAN (29-bit, 250 kbps)', bus: 'SAE J1939 CAN', nominal: '250 kbps', pins: '6, 14' },
  B: { id: 'B', name: 'USER1 CAN (11-bit, 125 kbps)', bus: 'USER1 CAN', nominal: '125 kbps', pins: '6, 14' },
  C: { id: 'C', name: 'USER2 CAN (11-bit, 50 kbps)', bus: 'USER2 CAN', nominal: '50 kbps', pins: '6, 14' },
};

export function describeProtocol(raw) {
  const text = String(raw == null ? '' : raw).trim().toUpperCase();
  if (!text) return { id: null, name: 'Protocol not reported', raw: raw || null, detected: false };
  const auto = text.startsWith('A');
  const code = auto ? text.slice(1) : text;
  const p = PROTOCOLS[code];
  if (p) return { ...p, raw: text, auto, detected: true };
  if (code === '0') return { id: '0', name: 'Protocol not detected / adapter in auto', raw: text, auto, detected: false };
  return { id: code || null, name: 'Unrecognised protocol code ' + text, raw: text, auto, detected: false };
}

export function parseVoltage(text) {
  const m = /(-?\d+(?:\.\d+)?)\s*V/i.exec(String(text || ''));
  if (!m) return null;
  const v = Number(m[1]);
  return Number.isFinite(v) ? v : null;
}

function normaliseLine(line) {
  return String(line).replace(/\r/g, '').replace(/\s+/g, ' ').trim();
}

function isHexLine(line) {
  const clean = line.replace(/^\d+:\s*/, '');
  return /^(?:[0-9A-Fa-f]{1,4}\s+)?(?:[0-9A-Fa-f]{1,2}\s*)+$/.test(clean)
    || /^(?:[0-9A-Fa-f]{1,4}:?\s+)?(?:[0-9A-Fa-f]{1,2}\s*)+$/.test(clean);
}

function hexTokens(line) {
  return line.replace(/^\d+:\s*/, '').replace(/:/g, ' ').split(/\s+/).filter((t) => /^[0-9A-Fa-f]{1,4}$/.test(t));
}

function tokensToBytes(tokens) {
  const bytes = [];
  for (const token of tokens) {
    if (token.length <= 2) {
      bytes.push(parseInt(token, 16));
    } else {
      // A 3- or 8-hex-digit token is a CAN header (7E8, 7DF, 18DAF110...).
      // Headers are handled before this helper; ignore a stray header token.
      bytes.push(...token.match(/.{2}/g).map((p) => parseInt(p, 16)));
    }
  }
  return bytes;
}

function isCanHeader(token) {
  return /^[0-9A-Fa-f]{3}$/.test(token) || /^[0-9A-Fa-f]{8}$/.test(token);
}

// Reassemble ISO-TP CAN frames when headers are present (ATH1). Each header is
// a separate responder, and each gets its own single or multi-frame payload.
export function reassembleCanFrames(lines) {
  const groups = new Map();
  for (const line of lines) {
    const tokens = hexTokens(line);
    if (tokens.length < 2 || !isCanHeader(tokens[0])) continue;
    const header = tokens[0].toUpperCase();
    if (!groups.has(header)) groups.set(header, []);
    groups.get(header).push(tokens.slice(1).flatMap((t) => t.length <= 2 ? [parseInt(t, 16)] : t.match(/.{2}/g).map((p) => parseInt(p, 16))));
  }
  const payloads = [];
  for (const [header, frames] of groups) {
    let pending = null;
    for (const frame of frames) {
      if (!frame.length) continue;
      const pci = frame[0];
      const type = pci >> 4;
      if (type === 0) {
        const len = pci & 0x0f;
        if (len > 0 && frame.length >= len + 1) payloads.push({ header, bytes: frame.slice(1, 1 + len) });
      } else if (type === 1) {
        if (frame.length >= 3) {
          const len = ((pci & 0x0f) << 8) | frame[1];
          pending = { header, length: len, bytes: frame.slice(2), nextSeq: 1 };
          if (pending.bytes.length >= len) {
            payloads.push({ header, bytes: pending.bytes.slice(0, len) });
            pending = null;
          }
        }
      } else if (type === 2) {
        if (pending && (pci & 0x0f) === pending.nextSeq) {
          pending.bytes = pending.bytes.concat(frame.slice(1));
          pending.nextSeq = (pending.nextSeq + 1) & 0x0f;
          if (pending.bytes.length >= pending.length) {
            payloads.push({ header: pending.header, bytes: pending.bytes.slice(0, pending.length) });
            pending = null;
          }
        }
      }
    }
    if (pending && pending.bytes.length) payloads.push({ header: pending.header, bytes: pending.bytes });
  }
  return payloads;
}

const ERROR_MARKERS = [
  ['UNABLE TO CONNECT', 'UNABLE_TO_CONNECT'],
  ['CAN ERROR', 'CAN_ERROR'],
  ['BUS ERROR', 'BUS_ERROR'],
  ['BUS BUSY', 'BUS_BUSY'],
  ['DATA ERROR', 'DATA_ERROR'],
  ['FB ERROR', 'FB_ERROR'],
  ['LV RESET', 'LV_RESET'],
  ['BUFFER FULL', 'BUFFER_FULL'],
  ['STOPPED', 'STOPPED'],
];

// Parse the text between the command and the '>' prompt.
export function parseElmResponse(text, { command = '', at = false } = {}) {
  const raw = String(text || '');
  const lines = raw.split(/[\r\n]+/).map(normaliseLine).filter(Boolean);
  const infoLines = [];
  const dataLines = [];
  const cmdNorm = String(command || '').replace(/\s+/g, '').toUpperCase();
  let status = 'ok';
  let statusMessage = '';
  for (const line of lines) {
    const compact = line.replace(/\s+/g, '').toUpperCase();
    if (compact === '>' || compact === '') continue;
    if (cmdNorm && compact === cmdNorm) continue;
    if (/^SEARCHING\.\.\.$/i.test(line)) { infoLines.push(line); continue; }
    if (/^BUS\s*INIT\b/i.test(line)) { infoLines.push(line); if (/ERROR/i.test(line)) { status = 'bus_init_error'; statusMessage = line; } continue; }
    if (compact === 'OK') { if (status === 'ok') infoLines.push(line); continue; }
    if (/^ELM327/i.test(line) || /^OBDLink/i.test(line) || /^STN/i.test(line) || /^OBD\s+Solutions/i.test(line)) {
      infoLines.push(line);
      continue;
    }
    if (/^NO\s+DATA$/i.test(line)) {
      infoLines.push(line);
      if (status === 'ok') { status = 'noData'; statusMessage = 'NO DATA'; }
      continue;
    }
    let matchedError = false;
    for (const [needle, code] of ERROR_MARKERS) {
      if (line.toUpperCase().includes(needle)) {
        if (status === 'ok') { status = code.toLowerCase(); statusMessage = line; }
        infoLines.push(line);
        matchedError = true;
        break;
      }
    }
    if (matchedError) continue;
    if (line === '?') {
      if (status === 'ok') { status = 'unknown_command'; statusMessage = '?'; }
      infoLines.push(line);
      continue;
    }
    if (isHexLine(line) || /^[0-9A-Fa-f]{1,4}(\s+[0-9A-Fa-f]{1,2})*$/.test(line)) {
      dataLines.push(line.replace(/:/g, ' '));
    } else {
      infoLines.push(line);
    }
  }
  if (status !== 'ok' && status !== 'noData') {
    if (at && status === 'unknown_command') status = 'unknown_command';
  }
  return { raw, lines, infoLines, dataLines, status, error: statusMessage || null, at };
}

// Turn data lines into one or more bus payloads. With headers on, ISO-TP frames
// are reassembled per header. With headers off (the normal OBD session), ELM327
// reassembles ISO-TP for us; a leading three-digit length line is dropped.
export function parsePayloadsFromLines(lines) {
  if (!lines || !lines.length) return [];
  const canLines = lines.filter((line) => {
    const t = hexTokens(line);
    return t.length >= 2 && isCanHeader(t[0]);
  });
  if (canLines.length) {
    const reassembled = reassembleCanFrames(canLines);
    if (reassembled.length) return reassembled.map((p) => ({ ...p, hex: p.bytes.map((n) => n.toString(16).toUpperCase().padStart(2, '0')).join(' ') }));
  }
  const bytes = [];
  let expected = null;
  for (const line of lines) {
    const tokens = hexTokens(line);
    if (!tokens.length) continue;
    if (tokens.length === 1 && tokens[0].length === 3) {
      const maybeLength = parseInt(tokens[0], 16);
      if (Number.isFinite(maybeLength) && maybeLength > 0 && maybeLength <= 4096) {
        expected = maybeLength;
        continue;
      }
    }
    for (const token of tokens) {
      if (token.length <= 2) bytes.push(parseInt(token, 16));
      else bytes.push(...token.match(/.{2}/g).map((p) => parseInt(p, 16)));
    }
  }
  if (!bytes.length) return [];
  return [{ header: null, bytes: expected && bytes.length > expected ? bytes.slice(0, expected) : bytes, hex: bytes.map((n) => n.toString(16).toUpperCase().padStart(2, '0')).join(' ') }];
}

export function parseObdResponse(text, { command = '' } = {}) {
  const parsed = parseElmResponse(text, { command });
  if (parsed.status !== 'ok') return { ...parsed, payloads: [] };
  return { ...parsed, payloads: parsePayloadsFromLines(parsed.dataLines) };
}

export class Elm327Client {
  constructor({ defaultTimeoutMs = 2500, initTimeoutMs = 6000 } = {}) {
    this.defaultTimeoutMs = defaultTimeoutMs;
    this.initTimeoutMs = initTimeoutMs;
    this.transport = null;
    this.buffer = '';
    this.pending = null;
    this.queue = Promise.resolve();
    this.unsubscribeData = null;
    this.unsubscribeState = null;
    this.log = [];
  }

  attach(transport) {
    this.detach();
    this.transport = transport;
    this.unsubscribeData = transport.onData((chunk) => this.#onData(chunk));
    this.unsubscribeState = transport.onState((state) => this.#onState(state));
    return this;
  }

  detach() {
    if (this.unsubscribeData) this.unsubscribeData();
    if (this.unsubscribeState) this.unsubscribeState();
    this.unsubscribeData = null;
    this.unsubscribeState = null;
    this.transport = null;
    this.#failPending(new Elm327Error('DISCONNECTED', 'Adapter transport detached'));
  }

  #onState(state) {
    if (state && state.state === 'disconnected' && this.pending) {
      this.#failPending(new Elm327Error('DISCONNECTED', 'Adapter disconnected while waiting for a response'));
    }
  }

  #onData(chunk) {
    const text = typeof chunk === 'string' ? chunk : new TextDecoder().decode(chunk);
    this.buffer += text;
    if (this.buffer.includes('>')) {
      const end = this.buffer.indexOf('>');
      const response = this.buffer.slice(0, end);
      this.buffer = this.buffer.slice(end + 1);
      const pending = this.pending;
      if (pending) {
        this.pending = null;
        clearTimeout(pending.timer);
        pending.resolve(response);
      }
    }
  }

  #failPending(error) {
    if (!this.pending) return;
    const pending = this.pending;
    this.pending = null;
    clearTimeout(pending.timer);
    pending.reject(error);
  }

  #sendNow(command, timeoutMs) {
    return new Promise((resolve, reject) => {
      if (!this.transport || this.transport.connected === false) {
        reject(new Elm327Error('NOT_CONNECTED', 'No adapter is connected'));
        return;
      }
      this.buffer = '';
      const timer = setTimeout(() => {
        if (this.pending && this.pending.command === command) {
          const pending = this.pending;
          this.pending = null;
          reject(new Elm327Error('TIMEOUT', 'Adapter did not answer ' + command + ' within ' + timeoutMs + ' ms', { command, timeoutMs }));
        }
      }, timeoutMs);
      this.pending = { command, resolve, reject, timer, sentAt: Date.now() };
      Promise.resolve().then(() => this.transport.write(command + '\r')).catch((err) => {
        if (this.pending && this.pending.command === command) {
          const pending = this.pending;
          this.pending = null;
          clearTimeout(pending.timer);
          reject(err instanceof Elm327Error ? err : new Elm327Error('WRITE_FAILED', 'Could not write to the adapter: ' + (err && err.message ? err.message : String(err))));
        }
      });
    });
  }

  async send(command, { timeoutMs = this.defaultTimeoutMs, allowNoData = true } = {}) {
    const run = async () => {
      const started = Date.now();
      try {
        const text = await this.#sendNow(command, timeoutMs);
        const parsed = parseElmResponse(text, { command, at: command.toUpperCase().startsWith('AT') });
        const entry = {
          at: new Date(started).toISOString(),
          command,
          raw: parsed.raw,
          status: parsed.status,
          error: parsed.error,
          infoLines: parsed.infoLines,
          dataLines: parsed.dataLines,
          durationMs: Date.now() - started,
        };
        if (String(command).toUpperCase().startsWith('AT')) {
          this.log.push(entry);
          if (this.log.length > 250) this.log.shift();
        }
        if (parsed.status === 'noData' && allowNoData) return parsed;
        if (parsed.status !== 'ok' && parsed.status !== 'noData') {
          throw new Elm327Error(parsed.status.toUpperCase(), parsed.error || ('Adapter answered: ' + parsed.status), entry);
        }
        return parsed;
      } catch (err) {
        if (err instanceof Elm327Error) throw err;
        throw new Elm327Error('COMMAND_FAILED', err && err.message ? err.message : String(err));
      }
    };
    const p = this.queue.then(run, run);
    this.queue = p.catch(() => {});
    return p;
  }

  async obdRequest(request, { timeoutMs = this.defaultTimeoutMs } = {}) {
    const started = Date.now();
    const response = await this.send(request, { timeoutMs });
    const parsed = parseObdResponse(response.raw, { command: request });
    const result = {
      request,
      at: new Date(started).toISOString(),
      raw: response.raw,
      status: parsed.status,
      error: parsed.error,
      infoLines: parsed.infoLines,
      payloads: parsed.status === 'ok' ? parsed.payloads : [],
      durationMs: Date.now() - started,
    };
    this.log.push({ at: result.at, command: request, raw: result.raw, status: result.status, error: result.error, payloads: result.payloads, infoLines: result.infoLines, durationMs: result.durationMs });
    if (this.log.length > 250) this.log.shift();
    return result;
  }

  async init(onStep) {
    const steps = [];
    const step = async (command, timeoutMs = this.defaultTimeoutMs, label = command) => {
      if (onStep) onStep({ label, state: 'running' });
      try {
        const parsed = await this.send(command, { timeoutMs });
        const row = { command, label, status: parsed.status, infoLines: parsed.infoLines, dataLines: parsed.dataLines, error: parsed.error };
        steps.push(row);
        if (onStep) onStep({ label, state: parsed.status === 'ok' ? 'done' : 'error', detail: parsed.error || parsed.status });
        return parsed;
      } catch (err) {
        const row = { command, label, status: 'failed', error: err && err.message ? err.message : String(err), code: err && err.code ? err.code : 'ERROR' };
        steps.push(row);
        if (onStep) onStep({ label, state: 'error', detail: row.error });
        if (command === 'ATZ' || command === 'ATSP0') throw err;
        return null;
      }
    };

    await step('ATZ', this.initTimeoutMs, 'Reset adapter');
    await step('ATE0', 1500, 'Echo off');
    await step('ATL0', 1500, 'Linefeeds off');
    await step('ATS0', 1500, 'Spaces off');
    await step('ATH0', 1500, 'Headers off (standard OBD)');
    const sp = await step('ATSP0', 2500, 'Protocol auto-detect');
    const ati = await step('ATI', 2000, 'Adapter identity');
    const voltageRaw = await step('ATRV', 2000, 'Battery voltage');
    const protocolRaw = await step('ATDPN', 2000, 'Reported protocol');

    const identity = ati && ati.infoLines && ati.infoLines.length
      ? ati.infoLines.filter((l) => !/^OK$/i.test(l) && l !== '?').join(' ')
      : '';
    const voltage = voltageRaw ? (parseVoltage(voltageRaw.dataLines.concat(voltageRaw.infoLines).join(' ')) ?? parseVoltage(voltageRaw.raw)) : null;
    const protocolText = protocolRaw ? (protocolRaw.dataLines[0] || protocolRaw.infoLines.find((l) => /^[0-9A-Fa-f]+$/.test(l)) || protocolRaw.raw) : '';
    const protocol = describeProtocol(protocolText);
    return {
      adapterIdentity: identity || 'Adapter did not report an identity',
      voltage,
      voltageRaw: voltageRaw ? voltageRaw.raw.trim() : null,
      protocol,
      protocolRaw: protocolText || null,
      autoProtocol: sp ? sp.status === 'ok' : false,
      steps,
      initialised: steps.every((s) => s.command === 'ATRV' || s.command === 'ATDPN' ? s.status !== 'failed' : s.status === 'ok'),
    };
  }

  async readVoltage() {
    const parsed = await this.send('ATRV', { timeoutMs: 2000 });
    const v = parseVoltage(parsed.dataLines.concat(parsed.infoLines).join(' ')) ?? parseVoltage(parsed.raw);
    return v;
  }

  async close() {
    this.detach();
  }
}
