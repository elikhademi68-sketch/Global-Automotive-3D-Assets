// Adapter abstraction and browser transports.
// Real transports: Web Serial, Web Bluetooth (BLE) ELM327, and a WebSocket
// bridge for an ELM327 WiFi adapter. The Simulator is explicitly labelled and
// is never presented as a real vehicle read.

import { buildSupportedBitmap } from './pids.mjs';

export class TransportError extends Error {
  constructor(code, message, detail) {
    super(message);
    this.name = 'TransportError';
    this.code = code;
    this.detail = detail || null;
  }
}

export class TransportBase {
  constructor() {
    this.connected = false;
    this._dataListeners = new Set();
    this._stateListeners = new Set();
    this.kind = 'base';
    this.label = 'Transport';
    this.isSimulator = false;
  }
  onData(fn) { this._dataListeners.add(fn); return () => this._dataListeners.delete(fn); }
  onState(fn) { this._stateListeners.add(fn); return () => this._stateListeners.delete(fn); }
  _emitData(text) { for (const fn of [...this._dataListeners]) { try { fn(text); } catch (err) { console.error('transport data listener failed', err); } } }
  _emitState(state) { for (const fn of [...this._stateListeners]) { try { fn(state); } catch (err) { console.error('transport state listener failed', err); } } }
  async connect() { throw new TransportError('NOT_IMPLEMENTED', 'This transport has no connect()'); }
  async write() { throw new TransportError('NOT_IMPLEMENTED', 'This transport has no write()'); }
  async disconnect() { this.connected = false; }
  describe() { return { kind: this.kind, label: this.label, isSimulator: this.isSimulator, connected: this.connected }; }
}

const SERIAL_BAUDS = [38400, 115200, 9600, 57600];

export class WebSerialTransport extends TransportBase {
  static id = 'webserial';
  static label = 'USB / serial adapter (Web Serial)';
  static note = 'Chrome, Edge or Android Chrome. The browser asks you to pick the serial port. iOS Safari does not expose Web Serial.';
  constructor({ baudRate = 38400, port = null, useGranted = false } = {}) {
    super();
    this.kind = 'webserial';
    this.label = 'USB / serial adapter';
    this.baudRate = baudRate;
    this.port = port;
    this.useGranted = useGranted;
    this.reader = null;
    this.writer = null;
    this._closing = false;
    this.portInfo = null;
  }
  static isSupported() { return typeof navigator !== 'undefined' && !!navigator.serial && typeof navigator.serial.requestPort === 'function'; }
  static async grantedCount() {
    if (!WebSerialTransport.isSupported() || typeof navigator.serial.getPorts !== 'function') return 0;
    try { return (await navigator.serial.getPorts()).length; } catch (err) { return 0; }
  }
  async connect() {
    if (!WebSerialTransport.isSupported()) {
      throw new TransportError('UNSUPPORTED', 'Web Serial is not available in this browser. Use Chrome, Edge or Android Chrome; iOS Safari needs a Web Serial-capable browser or a WebSocket bridge.');
    }
    let port = this.port;
    try {
      if (!port) {
        if (this.useGranted && typeof navigator.serial.getPorts === 'function') {
          const granted = await navigator.serial.getPorts();
          port = granted[0] || null;
        }
      }
      if (!port) port = await navigator.serial.requestPort();
      this.port = port;
      const info = typeof port.getInfo === 'function' ? port.getInfo() : {};
      this.portInfo = { usbVendorId: info.usbVendorId || null, usbProductId: info.usbProductId || null };
      let lastErr = null;
      for (const baudRate of [this.baudRate, ...SERIAL_BAUDS.filter((b) => b !== this.baudRate)]) {
        try {
          await port.open({ baudRate, dataBits: 8, stopBits: 1, parity: 'none', bufferSize: 4096, flowControl: 'none' });
          this.baudRate = baudRate;
          lastErr = null;
          break;
        } catch (err) {
          lastErr = err;
        }
      }
      if (lastErr) throw lastErr;
      this.reader = port.readable.getReader();
      this.writer = port.writable.getWriter();
      this.connected = true;
      this._closing = false;
      this._emitState({ state: 'connected', transport: this.describe() });
      this.#readLoop();
      return { ...this.describe(), baudRate: this.baudRate, portInfo: this.portInfo };
    } catch (err) {
      this.connected = false;
      if (err && err.name === 'NotFoundError') {
        throw new TransportError('CANCELLED', 'No serial port was selected (browser chooser closed or cancelled).');
      }
      throw new TransportError('SERIAL_FAILED', 'Could not open the serial adapter: ' + (err && err.message ? err.message : String(err)));
    }
  }
  async #readLoop() {
    const decoder = new TextDecoder();
    try {
      while (this.connected && this.reader) {
        const { value, done } = await this.reader.read();
        if (done) break;
        if (value && value.length) this._emitData(decoder.decode(value, { stream: true }));
      }
    } catch (err) {
      if (!this._closing) this._emitState({ state: 'error', reason: 'Serial read failed: ' + (err && err.message ? err.message : String(err)) });
    } finally {
      try { this.reader && this.reader.releaseLock(); } catch (err) { /* already released */ }
      this.reader = null;
      if (this.connected) {
        this.connected = false;
        this._emitState({ state: 'disconnected', reason: this._closing ? 'Disconnected by user' : 'Serial adapter stopped or was unplugged' });
      }
    }
  }
  async write(text) {
    if (!this.connected || !this.writer) throw new TransportError('NOT_CONNECTED', 'Serial adapter is not open');
    try {
      await this.writer.write(new TextEncoder().encode(String(text)));
    } catch (err) {
      throw new TransportError('WRITE_FAILED', 'Serial write failed: ' + (err && err.message ? err.message : String(err)));
    }
  }
  async disconnect() {
    this._closing = true;
    this.connected = false;
    try { if (this.reader) await this.reader.cancel(); } catch (err) { /* reader may be closed */ }
    try { if (this.writer) { this.writer.releaseLock(); this.writer = null; } } catch (err) { this.writer = null; }
    try { if (this.port && this.port.readable) await this.port.close(); } catch (err) { /* port may already be closed */ }
    this.port = null;
    this._emitState({ state: 'disconnected', reason: 'Disconnected by user' });
  }
}

const BLE_SERVICES = ['0000ffe0-0000-1000-8000-00805f9b34fb', '0000fff0-0000-1000-8000-00805f9b34fb', '000018f0-0000-1000-8000-00805f9b34fb'];

export class WebBluetoothTransport extends TransportBase {
  static id = 'bluetooth';
  static label = 'Bluetooth LE adapter (Web Bluetooth)';
  static note = 'Android Chrome, Edge or Bluefy on iOS. The browser asks you to pick a BLE ELM327 adapter.';
  constructor() {
    super();
    this.kind = 'bluetooth';
    this.label = 'Bluetooth LE adapter';
    this.device = null;
    this.writeChar = null;
    this.notifyChar = null;
    this._notifyHandler = null;
  }
  static isSupported() { return typeof navigator !== 'undefined' && !!navigator.bluetooth && typeof navigator.bluetooth.requestDevice === 'function'; }
  async connect() {
    if (!WebBluetoothTransport.isSupported()) {
      throw new TransportError('UNSUPPORTED', 'Web Bluetooth is not available in this browser. Use Android Chrome, Edge or Bluefy on iOS.');
    }
    try {
      const device = await navigator.bluetooth.requestDevice({
        filters: [
          { services: [BLE_SERVICES[0]] },
          { services: [BLE_SERVICES[1]] },
          { services: [BLE_SERVICES[2]] },
          { namePrefix: 'OBD' },
          { namePrefix: 'VEE' },
          { namePrefix: 'V-LINK' },
          { namePrefix: 'IOS' },
          { namePrefix: 'KONNWEI' },
          { namePrefix: 'Vgate' },
        ],
        optionalServices: BLE_SERVICES,
      });
      this.device = device;
      const server = await device.gatt.connect();
      let service = null;
      for (const uuid of BLE_SERVICES) {
        try { service = await server.getPrimaryService(uuid); break; } catch (err) { /* try next known ELM327 service */ }
      }
      if (!service) throw new Error('No known ELM327 BLE service (FFE0 / FFF0 / 18F0) was found on this device.');
      const chars = await service.getCharacteristics();
      const writeChar = chars.find((c) => c.properties.writeWithoutResponse || c.properties.write);
      const notifyChar = chars.find((c) => c.properties.notify || c.properties.indicate) || writeChar;
      if (!writeChar) throw new Error('The BLE service has no writable characteristic.');
      this.writeChar = writeChar;
      this.notifyChar = notifyChar;
      if (notifyChar && (notifyChar.properties.notify || notifyChar.properties.indicate)) {
        await notifyChar.startNotifications();
        this._notifyHandler = (event) => {
          const value = event.target.value;
          const bytes = new Uint8Array(value.buffer, value.byteOffset, value.byteLength);
          this._emitData(new TextDecoder().decode(bytes));
        };
        notifyChar.addEventListener('characteristicvaluechanged', this._notifyHandler);
      }
      device.addEventListener('gattserverdisconnected', () => {
        this.connected = false;
        this._emitState({ state: 'disconnected', reason: 'Bluetooth adapter disconnected' });
      });
      this.connected = true;
      this._emitState({ state: 'connected', transport: this.describe() });
      return { ...this.describe(), deviceName: device.name || 'Unnamed BLE device', service: service.uuid };
    } catch (err) {
      this.connected = false;
      if (err && (err.name === 'NotFoundError' || err.name === 'UserCancelledError')) {
        throw new TransportError('CANCELLED', 'No Bluetooth adapter was selected.');
      }
      throw new TransportError('BLUETOOTH_FAILED', 'Could not connect the Bluetooth adapter: ' + (err && err.message ? err.message : String(err)));
    }
  }
  async write(text) {
    if (!this.connected || !this.writeChar) throw new TransportError('NOT_CONNECTED', 'Bluetooth adapter is not connected');
    const bytes = new TextEncoder().encode(String(text));
    try {
      if (this.writeChar.properties.writeWithoutResponse) {
        for (let i = 0; i < bytes.length; i += 20) {
          await this.writeChar.writeValueWithoutResponse(bytes.slice(i, i + 20));
          if (i + 20 < bytes.length) await new Promise((r) => setTimeout(r, 12));
        }
      } else {
        await this.writeChar.writeValue(bytes);
      }
    } catch (err) {
      throw new TransportError('WRITE_FAILED', 'Bluetooth write failed: ' + (err && err.message ? err.message : String(err)));
    }
  }
  async disconnect() {
    this.connected = false;
    try {
      if (this.notifyChar && this._notifyHandler) {
        this.notifyChar.removeEventListener('characteristicvaluechanged', this._notifyHandler);
        await this.notifyChar.stopNotifications().catch(() => {});
      }
    } catch (err) { /* ignore cleanup errors */ }
    try { if (this.device && this.device.gatt && this.device.gatt.connected) this.device.gatt.disconnect(); } catch (err) { /* ignore */ }
    this._notifyHandler = null;
    this.writeChar = null;
    this.notifyChar = null;
    this._emitState({ state: 'disconnected', reason: 'Disconnected by user' });
  }
}

export class WebSocketBridgeTransport extends TransportBase {
  static id = 'wsbridge';
  static label = 'ELM327 WebSocket bridge';
  static note = 'For an ELM327 WiFi adapter behind a local WebSocket bridge. On an HTTPS page use wss://; browsers block ws:// mixed content.';
  constructor({ url = '' } = {}) {
    super();
    this.kind = 'wsbridge';
    this.label = 'ELM327 WebSocket bridge';
    this.url = url;
    this.ws = null;
  }
  static isSupported() { return typeof WebSocket !== 'undefined'; }
  async connect() {
    if (!WebSocketBridgeTransport.isSupported()) throw new TransportError('UNSUPPORTED', 'WebSocket is not available in this browser.');
    const url = String(this.url || '').trim();
    if (!url) throw new TransportError('URL_REQUIRED', 'Enter the WebSocket bridge address (for example wss://bridge.example/obd).');
    if (!/^wss?:\/\//i.test(url)) throw new TransportError('INVALID_URL', 'The WebSocket bridge address must start with wss:// or ws://.');
    if (typeof location !== 'undefined' && location.protocol === 'https:' && /^ws:\/\//i.test(url)) {
      throw new TransportError('MIXED_CONTENT', 'This page is HTTPS; use a wss:// bridge URL. A ws:// bridge is blocked as mixed content.');
    }
    try {
      await new Promise((resolve, reject) => {
        const ws = new WebSocket(url);
        this.ws = ws;
        const timer = setTimeout(() => { try { ws.close(); } catch (err) { /* ignore */ } reject(new Error('connection timed out')); }, 8000);
        ws.onopen = () => {
          clearTimeout(timer);
          this.connected = true;
          this._emitState({ state: 'connected', transport: this.describe() });
          resolve();
        };
        ws.onerror = () => { clearTimeout(timer); reject(new Error('WebSocket connection failed')); };
        ws.onclose = () => {
          clearTimeout(timer);
          const wasConnected = this.connected;
          this.connected = false;
          if (wasConnected) this._emitState({ state: 'disconnected', reason: 'WebSocket bridge closed' });
        };
        ws.onmessage = (event) => {
          if (typeof event.data === 'string') this._emitData(event.data);
          else if (event.data instanceof ArrayBuffer) this._emitData(new TextDecoder().decode(new Uint8Array(event.data)));
          else this._emitData(String(event.data));
        };
      });
      return this.describe();
    } catch (err) {
      this.connected = false;
      throw new TransportError('WS_FAILED', 'Could not connect the WebSocket bridge: ' + (err && err.message ? err.message : String(err)));
    }
  }
  async write(text) {
    if (!this.connected || !this.ws || this.ws.readyState !== 1) throw new TransportError('NOT_CONNECTED', 'WebSocket bridge is not connected');
    try { this.ws.send(String(text)); } catch (err) { throw new TransportError('WRITE_FAILED', 'WebSocket write failed: ' + (err && err.message ? err.message : String(err))); }
  }
  async disconnect() {
    this.connected = false;
    try { if (this.ws) this.ws.close(); } catch (err) { /* ignore */ }
    this.ws = null;
    this._emitState({ state: 'disconnected', reason: 'Disconnected by user' });
  }
}

const SIM_PIDS = ['01', '03', '04', '05', '06', '07', '0B', '0C', '0D', '0E', '0F', '10', '11', '14', '15', '16', '17', '1F', '21', '2F', '42', '44', '45', '46', '51', '5C'];
const SIM_VIN = 'S1MULAT0R00000017';

function hex(n, width = 2) { return n.toString(16).toUpperCase().padStart(width, '0'); }
function asciiBytes(text) { return [...text].map((c) => c.charCodeAt(0)); }
function bytesLine(bytes) { return bytes.map((n) => hex(n)).join(' '); }

export class SimulatorTransport extends TransportBase {
  static id = 'simulator';
  static label = 'Simulator (not a vehicle)';
  static note = 'A deterministic ELM327/vehicle simulator for wiring and UI tests. It is labelled as a simulator everywhere and is never real-device validation.';
  constructor() {
    super();
    this.kind = 'simulator';
    this.label = 'Simulator (not a vehicle)';
    this.isSimulator = true;
    this.input = '';
    this.tick = 0;
    this.stored = [{ code: 'P0300', bytes: [0x03, 0x00] }];
    this.pending = [];
    this.permanent = [{ code: 'P0300', bytes: [0x03, 0x00] }];
    this._timers = new Set();
  }
  async connect() {
    this.connected = true;
    this._emitState({ state: 'connected', transport: this.describe() });
    return { ...this.describe(), deviceName: 'ELM327 simulator (not a real vehicle)' };
  }
  _later(fn, ms = 2) {
    // A microtask answers immediately even in a background/throttled tab, where
    // browsers clamp setTimeout to about one second. The simulator is only for
    // deterministic wiring and tests, so it needs no artificial delay.
    if (typeof queueMicrotask === 'function') queueMicrotask(fn);
    else Promise.resolve().then(fn);
  }
  _emitLines(lines) {
    this._emitData(lines.join('\r') + '\r\r>');
  }
  async write(text) {
    if (!this.connected) throw new TransportError('NOT_CONNECTED', 'Simulator is not connected');
    this.input += String(text);
    const commands = this.input.split(/[\r\n]+/);
    this.input = commands.pop() || '';
    for (const raw of commands) {
      const command = raw.replace(/\s+/g, '').toUpperCase();
      if (!command) continue;
      this._later(() => this.#handle(command));
    }
  }
  #handle(command) {
    if (!this.connected) return;
    if (command.startsWith('AT')) {
      if (command === 'ATZ') { this.tick = 0; this.stored = [{ code: 'P0300', bytes: [0x03, 0x00] }]; this.pending = []; this.permanent = [{ code: 'P0300', bytes: [0x03, 0x00] }]; this._emitLines(['ELM327 v1.5 (simulator — not a real vehicle)']); return; }
      if (command === 'ATI') { this._emitLines(['ELM327 v1.5 (SIMULATOR VEHICLE — NOT A REAL CAR)']); return; }
      if (command === 'ATRV') { this._emitLines(['13.8V']); return; }
      if (command === 'ATDPN') { this._emitLines(['A6']); return; }
      if (command === 'ATDP') { this._emitLines(['ISO 15765-4 (CAN 11/500)']); return; }
      if (/^AT(?:E|L|S|H|SP|ST|AL|CAF|CFC|D|V|WS|SW|AT|BT|BI|BIB|PB|KW|M|PC|TP|CEA|CRA|SR|TA|JE|JHF|JHD|DM|AR|FC|SH|CP)/.test(command)) { this._emitLines(['OK']); return; }
      this._emitLines(['OK', 'Simulator accepted AT command']);
      return;
    }
    if (command === '03' || command === '07' || command === '0A') {
      const list = command === '03' ? this.stored : command === '07' ? this.pending : this.permanent;
      const service = command === '03' ? 0x43 : command === '07' ? 0x47 : 0x4A;
      if (!list.length) { this._emitLines([bytesLine([service, 0, 0])]); return; }
      const bytes = [service];
      for (const item of list) bytes.push(...item.bytes);
      this._emitLines([bytesLine(bytes)]);
      return;
    }
    if (command === '04') {
      this.stored = [];
      this._emitLines(['44']);
      return;
    }
    if (command.startsWith('09')) {
      this.#mode09(command);
      return;
    }
    if (command.startsWith('02')) {
      this.#mode02(command);
      return;
    }
    if (command.startsWith('01') && command.length === 4) {
      const pid = command.slice(2);
      if (pid === '00' || pid === '20' || pid === '40' || pid === '60' || pid === '80' || pid === 'A0' || pid === 'C0' || pid === 'E0') {
        const base = pid;
        const pids = SIM_PIDS.filter((p) => { const n = parseInt(p, 16); const b = parseInt(base, 16); return n > b && n <= b + 32; });
        const bitmap = buildSupportedBitmap(base, pids);
        this._emitLines([bytesLine([0x41, parseInt(base, 16), ...bitmap])]);
        return;
      }
      if (!SIM_PIDS.includes(pid)) { this._emitLines(['NO DATA']); return; }
      this.tick += 1;
      const rpm = 850 + ((this.tick % 5) * 10);
      const data = {
        '01': [0x81, 0x07, 0x65, 0x04],
        '03': [0x01, 0x00],
        '04': [0x3b],
        '05': [0x80],
        '06': [0x84],
        '07': [0x82],
        '0B': [0x64],
        '0C': [Math.floor(rpm * 4) >> 8, Math.floor(rpm * 4) & 0xff],
        '0D': [0x00],
        '0E': [0x94],
        '0F': [0x4B],
        '10': [0x01, 0x40],
        '11': [0x24],
        '14': [0x5A, 0xFF],
        '15': [0x5C, 0xFF],
        '16': [0x58, 0xFF],
        '17': [0x5A, 0xFF],
        '1F': [0x02, 0x58],
        '21': [0x00, 0x00],
        '2F': [0xB2],
        '42': [0x35, 0xE8],
        '44': [0x80, 0x00],
        '45': [0x24],
        '46': [0x4A],
        '51': [0x01],
        '5C': [0x7D],
      }[pid];
      if (!data) { this._emitLines(['NO DATA']); return; }
      this._emitLines([bytesLine([0x41, parseInt(pid, 16), ...data])]);
      return;
    }
    this._emitLines(['NO DATA']);
  }
  #mode02(command) {
    if (command.startsWith('0202')) { this._emitLines([bytesLine([0x42, 0x02, 0x00, 0x03, 0x00])]); return; }
    if (command.startsWith('0200')) {
      const freezePids = ['04', '05', '0B', '0C', '0D', '0F', '10', '11', '1F'];
      const bitmap = buildSupportedBitmap('00', freezePids);
      this._emitLines([bytesLine([0x42, 0x00, 0x00, ...bitmap])]);
      return;
    }
    if (/^02[0-9A-F]{2}00$/.test(command)) {
      const pid = command.slice(2, 4);
      const data = {
        '04': [0x3B], '05': [0x80], '0B': [0x64], '0C': [0x16, 0xA8], '0D': [0x00],
        '0F': [0x4B], '10': [0x03, 0x52], '11': [0x2E], '1F': [0x02, 0x58],
      }[pid];
      if (!data) { this._emitLines(['NO DATA']); return; }
      this._emitLines([bytesLine([0x42, parseInt(pid, 16), 0x00, ...data])]);
      return;
    }
    this._emitLines(['NO DATA']);
  }
  #mode09(command) {
    const pid = command.slice(2, 4);
    const entries = {
      '02': { prefix: [0x01], text: SIM_VIN },
      '04': { prefix: [0x01], text: 'SIMCALID00000001' },
      '06': { prefix: [0x01], text: 'ABCD1234EF567890' },
      '0A': { prefix: [0x01], text: 'SIMULATOR-ECU-1' },
    };
    const entry = entries[pid];
    if (!entry) { this._emitLines(['NO DATA']); return; }
    const bytes = [0x49, parseInt(pid, 16), ...entry.prefix, ...asciiBytes(entry.text)];
    this._emitLines([hex(bytes.length, 3), bytesLine(bytes)]);
  }
  async disconnect() {
    this.connected = false;
    for (const t of this._timers) clearTimeout(t);
    this._timers.clear();
    this._emitState({ state: 'disconnected', reason: 'Disconnected by user' });
  }
}

export const TRANSPORT_DEFS = [
  { id: WebSerialTransport.id, label: WebSerialTransport.label, note: WebSerialTransport.note, isSupported: WebSerialTransport.isSupported },
  { id: WebBluetoothTransport.id, label: WebBluetoothTransport.label, note: WebBluetoothTransport.note, isSupported: WebBluetoothTransport.isSupported },
  { id: WebSocketBridgeTransport.id, label: WebSocketBridgeTransport.label, note: WebSocketBridgeTransport.note, isSupported: WebSocketBridgeTransport.isSupported },
  { id: SimulatorTransport.id, label: SimulatorTransport.label, note: SimulatorTransport.note, isSupported: () => true, simulator: true },
];

export function createTransport(id, options = {}) {
  if (id === WebSerialTransport.id) return new WebSerialTransport(options);
  if (id === WebBluetoothTransport.id) return new WebBluetoothTransport();
  if (id === WebSocketBridgeTransport.id) return new WebSocketBridgeTransport(options);
  if (id === SimulatorTransport.id) return new SimulatorTransport();
  throw new TransportError('UNKNOWN_TRANSPORT', 'Unknown transport: ' + id);
}

export function discoverTransports() {
  return TRANSPORT_DEFS.map((d) => ({ id: d.id, label: d.label, note: d.note, isSupported: d.isSupported(), simulator: Boolean(d.simulator) }));
}
