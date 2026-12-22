import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  WebSerialTransport, WebBluetoothTransport, WebSocketBridgeTransport, SimulatorTransport,
  discoverTransports, createTransport,
} from '../../OBD_DIAGNOSTICS_PREP/app/core/transports.mjs';
import { Elm327Client } from '../../OBD_DIAGNOSTICS_PREP/app/core/elm327.mjs';

function jsonResponse(obj, status = 200) {
  return { ok: status >= 200 && status < 300, status, json: async () => obj, text: async () => JSON.stringify(obj) };
}

test('adapter discovery advertises real transports and a clearly labelled simulator', () => {
  const list = discoverTransports();
  assert.equal(list.length, 4);
  const sim = list.find((t) => t.id === 'simulator');
  assert.ok(sim);
  assert.equal(sim.simulator, true);
  assert.match(sim.label, /not a vehicle/i);
  assert.ok(list.find((t) => t.id === 'webserial'));
  assert.ok(list.find((t) => t.id === 'bluetooth'));
  assert.ok(list.find((t) => t.id === 'wsbridge'));
  assert.throws(() => createTransport('nope'), /Unknown transport/);
});

test('Web Serial transport reports an honest unsupported error when the browser API is absent', async () => {
  const original = Object.getOwnPropertyDescriptor(globalThis, 'navigator');
  Object.defineProperty(globalThis, 'navigator', { value: {}, configurable: true, writable: true });
  try {
    const t = new WebSerialTransport();
    assert.equal(WebSerialTransport.isSupported(), false);
    await assert.rejects(() => t.connect(), (err) => err.code === 'UNSUPPORTED' && /Web Serial is not available/i.test(err.message));
  } finally {
    if (original) Object.defineProperty(globalThis, 'navigator', original);
    else delete globalThis.navigator;
  }
});

test('Web Serial transport connects, writes a command, receives a prompt and disconnects', async () => {
  const original = Object.getOwnPropertyDescriptor(globalThis, 'navigator');
  const captured = [];
  let waiter = null;
  let closed = false;
  const port = {
    readable: {
      getReader() {
        return {
          read() {
            if (closed) return Promise.resolve({ value: undefined, done: true });
            return new Promise((resolve) => { waiter = resolve; });
          },
          async cancel() { closed = true; if (waiter) { const r = waiter; waiter = null; r({ value: undefined, done: true }); } },
          releaseLock() {},
        };
      },
    },
    writable: {
      getWriter() {
        return {
          async write(bytes) { captured.push(new TextDecoder().decode(bytes)); },
          releaseLock() {},
        };
      },
    },
    async open(options) { this.openedWith = options; },
    async close() { this.closed = true; },
    getInfo() { return { usbVendorId: 0x1234, usbProductId: 0x5678 }; },
  };
  Object.defineProperty(globalThis, 'navigator', {
    value: { serial: { requestPort: async () => port, getPorts: async () => [] } },
    configurable: true, writable: true,
  });
  try {
    const t = new WebSerialTransport({ baudRate: 38400 });
    const info = await t.connect();
    assert.equal(info.kind, 'webserial');
    assert.equal(t.connected, true);
    assert.equal(port.openedWith.baudRate, 38400);
    const elm = new Elm327Client({ defaultTimeoutMs: 800 });
    elm.attach(t);
    const pending = elm.send('ATZ', { timeoutMs: 800 });
    // Let the read loop attach, see the write, then answer with a prompt.
    await new Promise((r) => setTimeout(r, 10));
    assert.ok(captured.some((c) => c.includes('ATZ')));
    if (waiter) { const r = waiter; waiter = null; r({ value: new TextEncoder().encode('ELM327 v1.5\r\r>'), done: false }); }
    const response = await pending;
    assert.equal(response.status, 'ok');
    assert.match(response.raw, /ELM327/);
    await t.disconnect();
    assert.equal(t.connected, false);
    elm.detach();
  } finally {
    if (original) Object.defineProperty(globalThis, 'navigator', original);
    else delete globalThis.navigator;
  }
});

test('Web Bluetooth transport is honest when unsupported and gives a clear error for a missing bridge URL', async () => {
  const original = Object.getOwnPropertyDescriptor(globalThis, 'navigator');
  Object.defineProperty(globalThis, 'navigator', { value: {}, configurable: true, writable: true });
  try {
    const ble = new WebBluetoothTransport();
    assert.equal(WebBluetoothTransport.isSupported(), false);
    await assert.rejects(() => ble.connect(), (err) => err.code === 'UNSUPPORTED' && /Web Bluetooth is not available/i.test(err.message));
  } finally {
    if (original) Object.defineProperty(globalThis, 'navigator', original);
    else delete globalThis.navigator;
  }
  const bridge = new WebSocketBridgeTransport({ url: '' });
  await assert.rejects(() => bridge.connect(), (err) => err.code === 'URL_REQUIRED');
  const bad = new WebSocketBridgeTransport({ url: 'http://bridge.example/obd' });
  await assert.rejects(() => bad.connect(), (err) => err.code === 'INVALID_URL');
});

test('WebSocket bridge rejects ws:// on an HTTPS page as mixed content', async () => {
  const originalLocation = globalThis.location;
  const originalWs = globalThis.WebSocket;
  Object.defineProperty(globalThis, 'location', { value: { protocol: 'https:' }, configurable: true, writable: true });
  globalThis.WebSocket = function () {};
  try {
    const t = new WebSocketBridgeTransport({ url: 'ws://bridge.example/obd' });
    await assert.rejects(() => t.connect(), (err) => err.code === 'MIXED_CONTENT');
  } finally {
    if (originalLocation === undefined) delete globalThis.location; else Object.defineProperty(globalThis, 'location', originalLocation);
    if (originalWs === undefined) delete globalThis.WebSocket; else globalThis.WebSocket = originalWs;
  }
});

test('simulator is deterministic enough for integration tests and is not a hardware claim', async () => {
  const t = new SimulatorTransport();
  const info = await t.connect();
  assert.equal(info.isSimulator, true);
  assert.match(info.label, /not a vehicle/i);
  const elm = new Elm327Client({ defaultTimeoutMs: 800 });
  elm.attach(t);
  const init = await elm.init();
  assert.equal(init.voltage, 13.8);
  assert.match(init.adapterIdentity, /SIMULATOR/);
  await t.disconnect();
  elm.detach();
});
