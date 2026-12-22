// Generic OBD-II Mode 01 PID definitions and decoders.
// Formulas follow the public SAE J1979 PID layout as summarised in the
// repository source manifest (Wikipedia OBD-II PIDs, secondary source).
// Values are never filled in: an unsupported PID or a missing response is
// returned as null by the caller, not as 0.

export const PID_SUPPORT_BASES = ['00', '20', '40', '60', '80', 'A0', 'C0', 'E0'];

function u16(a, b) { return (a << 8) + b; }

function hex2(n) { return n.toString(16).toUpperCase().padStart(2, '0'); }

function num(bytes, index) {
  return bytes[index] == null ? null : bytes[index];
}

function notEnough(bytes, need) {
  return !Array.isArray(bytes) || bytes.length < need;
}

function tempC(a) { return a - 40; }

function trimPct(a) { return ((a - 128) * 100) / 128; }

function pct(a) { return (a * 100) / 255; }

const defs = [];
function def(pid, name, unit, bytes, decode, category, extra = {}) {
  defs.push({ pid, name, unit, bytes, decode, category, ...extra });
}

// --- Mode 01 standard PIDs -------------------------------------------------
def('01', 'Monitor status since DTCs cleared', '', 4, (b) => {
  const a = b[0];
  const mil = Boolean(a & 0x80);
  const dtcCount = a & 0x7f;
  const readiness = {
    misfire: Boolean(b[0] & 0x10),
    fuelSystem: Boolean(b[0] & 0x08),
    components: Boolean(b[0] & 0x04),
    catalyst: Boolean(b[1] & 0x01),
    heatedCatalyst: Boolean(b[1] & 0x02),
    evaporativeSystem: Boolean(b[1] & 0x04),
    secondaryAirSystem: Boolean(b[1] & 0x08),
    oxygenSensor: Boolean(b[1] & 0x20),
    oxygenSensorHeater: Boolean(b[1] & 0x40),
    egrSystem: Boolean(b[2] & 0x01),
    vvtSystem: Boolean(b[2] & 0x02),
    fuelSystemMonitor: Boolean(b[3] & 0x01),
    misfireMonitor: Boolean(b[3] & 0x02),
    componentMonitor: Boolean(b[3] & 0x04),
  };
  return {
    value: dtcCount,
    display: (mil ? 'MIL on' : 'MIL off') + ' · ' + dtcCount + ' stored DTC' + (dtcCount === 1 ? '' : 's'),
    extra: { mil, dtcCount, readiness },
  };
}, 'status');

def('02', 'Freeze frame DTC', '', 2, (b) => {
  const code = b[0] || b[1] ? decodeDtcPair(b[0], b[1]) : null;
  return { value: code, display: code || 'No freeze-frame DTC', extra: { dtc: code } };
}, 'status');

const fuelSystems = { 0: 'Not available', 1: 'Open loop', 2: 'Closed loop', 4: 'Open loop — engine load or decel', 8: 'Open loop — system failure', 16: 'Closed loop — O2 feedback fault' };
def('03', 'Fuel system status', '', 2, (b) => {
  const s1 = fuelSystems[b[0]] || 'Unknown code ' + b[0];
  const s2 = b[1] === 0 ? null : (fuelSystems[b[1]] || 'Unknown code ' + b[1]);
  return { value: b[0], display: s1 + (s2 ? ' · bank 2: ' + s2 : ''), extra: { bank1: s1, bank2: s2 } };
}, 'fuel');

def('04', 'Calculated engine load', '%', 1, (b) => ({ value: pct(b[0]), display: pct(b[0]).toFixed(1) + ' %' }), 'engine');
def('05', 'Engine coolant temperature', '°C', 1, (b) => ({ value: tempC(b[0]), display: tempC(b[0]).toFixed(0) + ' °C' }), 'thermal');
def('06', 'Short term fuel trim — bank 1', '%', 1, (b) => ({ value: trimPct(b[0]), display: trimPct(b[0]).toFixed(2) + ' %' }), 'fuel');
def('07', 'Long term fuel trim — bank 1', '%', 1, (b) => ({ value: trimPct(b[0]), display: trimPct(b[0]).toFixed(2) + ' %' }), 'fuel');
def('08', 'Short term fuel trim — bank 2', '%', 1, (b) => ({ value: trimPct(b[0]), display: trimPct(b[0]).toFixed(2) + ' %' }), 'fuel');
def('09', 'Long term fuel trim — bank 2', '%', 1, (b) => ({ value: trimPct(b[0]), display: trimPct(b[0]).toFixed(2) + ' %' }), 'fuel');
def('0A', 'Fuel pressure (gauge)', 'kPa', 1, (b) => ({ value: b[0] * 3, display: (b[0] * 3).toFixed(0) + ' kPa' }), 'fuel');
def('0B', 'Intake manifold absolute pressure', 'kPa', 1, (b) => ({ value: b[0], display: b[0] + ' kPa' }), 'engine');
def('0C', 'Engine speed', 'rpm', 2, (b) => ({ value: u16(b[0], b[1]) / 4, display: (u16(b[0], b[1]) / 4).toFixed(0) + ' rpm' }), 'engine');
def('0D', 'Vehicle speed', 'km/h', 1, (b) => ({ value: b[0], display: b[0] + ' km/h' }), 'motion');
def('0E', 'Timing advance', '°', 1, (b) => ({ value: b[0] / 2 - 64, display: (b[0] / 2 - 64).toFixed(1) + '°' }), 'engine');
def('0F', 'Intake air temperature', '°C', 1, (b) => ({ value: tempC(b[0]), display: tempC(b[0]).toFixed(0) + ' °C' }), 'thermal');
def('10', 'Mass air flow rate', 'g/s', 2, (b) => ({ value: u16(b[0], b[1]) / 100, display: (u16(b[0], b[1]) / 100).toFixed(2) + ' g/s' }), 'fuel');
def('11', 'Throttle position', '%', 1, (b) => ({ value: pct(b[0]), display: pct(b[0]).toFixed(1) + ' %' }), 'engine');

const secondaryAir = { 1: 'Upstream', 2: 'Downstream of catalyst', 4: 'External', 8: 'Not supported' };
def('12', 'Commanded secondary air status', '', 1, (b) => ({ value: b[0], display: secondaryAir[b[0]] || 'Unknown code ' + b[0] }), 'engine');
def('13', 'Oxygen sensors present (banks 1–2)', '', 1, (b) => {
  const list = [];
  for (let i = 0; i < 4; i += 1) if (b[0] & (1 << i)) list.push('bank 1 sensor ' + (i + 1));
  for (let i = 0; i < 4; i += 1) if (b[0] & (1 << (i + 4))) list.push('bank 2 sensor ' + (i + 1));
  return { value: list.length, display: list.length ? list.join(', ') : 'None reported', extra: { sensors: list } };
}, 'emissions');

for (let i = 0; i < 8; i += 1) {
  const pid = (0x14 + i).toString(16).toUpperCase().padStart(2, '0');
  def(pid, 'Oxygen sensor ' + (i + 1) + ' voltage / trim', 'V', 2, (b) => {
    const voltage = b[0] / 200;
    const trim = b[1] === 0xFF ? null : trimPct(b[1]);
    return {
      value: voltage,
      display: voltage.toFixed(3) + ' V' + (trim == null ? '' : ' · trim ' + trim.toFixed(2) + ' %'),
      extra: { voltage, trim },
    };
  }, 'emissions');
}

const obdStandards = {
  1: 'OBD-II (California ARB)',
  2: 'OBD (US EPA)',
  3: 'OBD and OBD-II',
  4: 'OBD-II (EOBD)',
  5: 'OBD-II (EOBD) and OBD',
  6: 'OBD-II (EOBD) and OBD and OBD-II (California ARB)',
  7: 'OBD-II (EOBD) and OBD-II (California ARB)',
  8: 'OBD-II and OBD and OBD-II (California ARB)',
  9: 'OBD-II (EOBD) and OBD-II (California ARB) and OBD',
  10: 'OBD-II (EOBD and JOBD)',
  11: 'OBD-II (EOBD and JOBD and OBD)',
  12: 'OBD-II (EOBD and JOBD and OBD-II California ARB)',
  13: 'OBD-II (EOBD and JOBD) and OBD',
  14: 'OBD-II (EOBD and JOBD and OBD-II California ARB) and OBD',
  15: 'OBD-II (EOBD and JOBD and OBD-II California ARB)',
  16: 'OBD-II (EOBD) and OBD',
  17: 'OBD-II (EOBD) and OBD-II (California ARB) and OBD',
  18: 'OBD-II (EOBD) and OBD-II (California ARB)',
  19: 'OBD-II (EOBD) and OBD and OBD-II (California ARB) and OBD',
  20: 'OBD-II (EOBD) and OBD and OBD-II (California ARB)',
  21: 'OBD-II (EOBD) and OBD-II (California ARB) and OBD and OBD-II (California ARB)',
  22: 'OBD-II (EOBD) and OBD and OBD-II (California ARB)',
  23: 'OBD-II (EOBD) and OBD-II (California ARB) and OBD',
  24: 'OBD-II (EOBD) and OBD and OBD-II (California ARB)',
  25: 'OBD-II (EOBD) and OBD-II (California ARB) and OBD',
  26: 'OBD-II (EOBD) and OBD-II (California ARB) and OBD and OBD',
  27: 'OBD-II (EOBD) and OBD-II (California ARB) and OBD',
  28: 'OBD-II (EOBD) and OBD-II (California ARB) and OBD and OBD-II (California ARB)',
  29: 'OBD-II (EOBD) and OBD-II (California ARB) and OBD and OBD',
  30: 'OBD-II (EOBD) and OBD-II (California ARB) and OBD and OBD-II (California ARB) and OBD',
  31: 'OBD-II (EOBD) and OBD-II (California ARB) and OBD and OBD',
  32: 'OBD-II (EOBD) and OBD-II (California ARB) and OBD and OBD-II (California ARB)',
  33: 'OBD-II (EOBD) and OBD-II (California ARB) and OBD and OBD',
  34: 'OBD-II (EOBD) and OBD-II (California ARB) and OBD and OBD-II (California ARB) and OBD',
  35: 'OBD-II (EOBD) and OBD-II (California ARB) and OBD and OBD',
};
def('1C', 'OBD standards this vehicle conforms to', '', 1, (b) => ({
  value: b[0],
  display: obdStandards[b[0]] || 'Standard code ' + b[0] + ' (not in generic table)',
  extra: { code: b[0] },
}), 'status');

def('1D', 'Oxygen sensors present (banks 3–4)', '', 1, (b) => {
  const list = [];
  for (let i = 0; i < 4; i += 1) if (b[0] & (1 << i)) list.push('bank 3 sensor ' + (i + 1));
  for (let i = 0; i < 4; i += 1) if (b[0] & (1 << (i + 4))) list.push('bank 4 sensor ' + (i + 1));
  return { value: list.length, display: list.length ? list.join(', ') : 'None reported', extra: { sensors: list } };
}, 'emissions');
def('1E', 'Auxiliary input status', '', 1, (b) => ({ value: b[0] ? 1 : 0, display: (b[0] & 1) ? 'PTO active' : 'PTO inactive' }), 'status');
def('1F', 'Engine run time since start', 's', 2, (b) => {
  const seconds = u16(b[0], b[1]);
  return { value: seconds, display: seconds >= 3600 ? (seconds / 3600).toFixed(1) + ' h' : (seconds / 60).toFixed(1) + ' min' };
}, 'engine');
def('21', 'Distance travelled with MIL on', 'km', 2, (b) => ({ value: u16(b[0], b[1]), display: u16(b[0], b[1]) + ' km' }), 'status');
def('22', 'Fuel rail pressure relative to manifold', 'kPa', 2, (b) => {
  const v = u16(b[0], b[1]) * 0.079;
  return { value: v, display: v.toFixed(1) + ' kPa' };
}, 'fuel');
def('23', 'Fuel rail pressure (diesel / direct injection)', 'kPa', 2, (b) => {
  const v = u16(b[0], b[1]) * 10;
  return { value: v, display: v.toFixed(0) + ' kPa' };
}, 'fuel');
def('24', 'Air-fuel equivalence ratio (wideband O2)', 'λ', 4, (b) => {
  const lambda = (u16(b[0], b[1]) * 2) / 65536;
  return { value: lambda, display: lambda.toFixed(2) + ' λ' };
}, 'emissions');
def('25', 'Commanded EGR', '%', 1, (b) => ({ value: pct(b[0]), display: pct(b[0]).toFixed(1) + ' %' }), 'emissions');
def('26', 'EGR error', '%', 1, (b) => ({ value: trimPct(b[0]), display: trimPct(b[0]).toFixed(2) + ' %' }), 'emissions');
def('27', 'Commanded evaporative purge', '%', 1, (b) => ({ value: pct(b[0]), display: pct(b[0]).toFixed(1) + ' %' }), 'emissions');
def('28', 'Fuel tank level input', '%', 1, (b) => ({ value: pct(b[0]), display: pct(b[0]).toFixed(1) + ' %' }), 'fuel');
def('2F', 'Fuel tank level input (alternative)', '%', 1, (b) => ({ value: pct(b[0]), display: pct(b[0]).toFixed(1) + ' %' }), 'fuel');
def('30', 'Warm-ups since codes cleared', '', 1, (b) => ({ value: b[0], display: b[0] + ' warm-up' + (b[0] === 1 ? '' : 's') }), 'status');
def('31', 'Distance travelled since codes cleared', 'km', 2, (b) => ({ value: u16(b[0], b[1]), display: u16(b[0], b[1]) + ' km' }), 'status');
def('33', 'Barometric pressure', 'kPa', 1, (b) => ({ value: b[0], display: b[0] + ' kPa' }), 'engine');
def('3C', 'Catalyst temperature — bank 1 sensor 1', '°C', 2, (b) => {
  const v = u16(b[0], b[1]) / 10 - 40;
  return { value: v, display: v.toFixed(0) + ' °C' };
}, 'thermal');
def('3D', 'Catalyst temperature — bank 2 sensor 1', '°C', 2, (b) => {
  const v = u16(b[0], b[1]) / 10 - 40;
  return { value: v, display: v.toFixed(0) + ' °C' };
}, 'thermal');
def('3E', 'Catalyst temperature — bank 1 sensor 2', '°C', 2, (b) => {
  const v = u16(b[0], b[1]) / 10 - 40;
  return { value: v, display: v.toFixed(0) + ' °C' };
}, 'thermal');
def('3F', 'Catalyst temperature — bank 2 sensor 2', '°C', 2, (b) => {
  const v = u16(b[0], b[1]) / 10 - 40;
  return { value: v, display: v.toFixed(0) + ' °C' };
}, 'thermal');
def('41', 'Monitor status this drive cycle', '', 4, (b) => ({ value: b[0] & 0x7f, display: 'MIL count ' + (b[0] & 0x7f) + ' · readiness bitmap available' }), 'status');
def('42', 'Control module voltage', 'V', 2, (b) => {
  const v = u16(b[0], b[1]) / 1000;
  return { value: v, display: v.toFixed(2) + ' V' };
}, 'electrical');
def('43', 'Absolute load value', '%', 2, (b) => {
  const v = (u16(b[0], b[1]) * 100) / 255;
  return { value: v, display: v.toFixed(1) + ' %' };
}, 'engine');
def('44', 'Commanded air-fuel equivalence ratio', 'λ', 2, (b) => {
  const v = (u16(b[0], b[1]) * 2) / 65536;
  return { value: v, display: v.toFixed(2) + ' λ' };
}, 'fuel');
def('45', 'Relative throttle position', '%', 1, (b) => ({ value: pct(b[0]), display: pct(b[0]).toFixed(1) + ' %' }), 'engine');
def('46', 'Ambient air temperature', '°C', 1, (b) => ({ value: tempC(b[0]), display: tempC(b[0]).toFixed(0) + ' °C' }), 'thermal');
def('47', 'Absolute throttle position B', '%', 1, (b) => ({ value: pct(b[0]), display: pct(b[0]).toFixed(1) + ' %' }), 'engine');
def('48', 'Absolute throttle position C', '%', 1, (b) => ({ value: pct(b[0]), display: pct(b[0]).toFixed(1) + ' %' }), 'engine');
def('49', 'Accelerator pedal position D', '%', 1, (b) => ({ value: pct(b[0]), display: pct(b[0]).toFixed(1) + ' %' }), 'engine');
def('4A', 'Accelerator pedal position E', '%', 1, (b) => ({ value: pct(b[0]), display: pct(b[0]).toFixed(1) + ' %' }), 'engine');
def('4B', 'Accelerator pedal position F', '%', 1, (b) => ({ value: pct(b[0]), display: pct(b[0]).toFixed(1) + ' %' }), 'engine');
def('4C', 'Commanded throttle actuator', '%', 1, (b) => ({ value: pct(b[0]), display: pct(b[0]).toFixed(1) + ' %' }), 'engine');
def('4D', 'Time run with MIL on', 'min', 2, (b) => ({ value: u16(b[0], b[1]), display: u16(b[0], b[1]) + ' min' }), 'status');
def('4E', 'Time since trouble codes cleared', 'min', 2, (b) => ({ value: u16(b[0], b[1]), display: u16(b[0], b[1]) + ' min' }), 'status');
const fuelTypes = { 0: 'Not available', 1: 'Gasoline', 2: 'Methanol', 3: 'Ethanol', 4: 'Diesel', 5: 'LPG', 6: 'CNG', 7: 'Propane', 8: 'Electric', 9: 'Bifuel — gasoline', 10: 'Bifuel — methanol', 11: 'Bifuel — ethanol', 12: 'Bifuel — LPG', 13: 'Bifuel — CNG', 14: 'Bifuel — propane', 15: 'Bifuel — electricity', 16: 'Bifuel — electricity/gasoline', 17: 'Bifuel — electricity/methanol', 18: 'Bifuel — electricity/ethanol', 19: 'Bifuel — electricity/LPG', 20: 'Bifuel — electricity/CNG', 21: 'Bifuel — electricity/propane', 22: 'Bifuel — electricity/diesel', 23: 'Bifuel — diesel/gasoline', 24: 'Bifuel — diesel/methanol', 25: 'Bifuel — diesel/ethanol', 26: 'Bifuel — diesel/LPG', 27: 'Bifuel — diesel/CNG', 28: 'Bifuel — diesel/propane', 29: 'Bifuel — diesel/electricity' };
def('51', 'Fuel type', '', 1, (b) => ({ value: b[0], display: fuelTypes[b[0]] || 'Fuel type code ' + b[0] }), 'fuel');
def('52', 'Ethanol fuel percentage', '%', 1, (b) => ({ value: pct(b[0]), display: pct(b[0]).toFixed(1) + ' %' }), 'fuel');
def('5A', 'Relative accelerator pedal position', '%', 1, (b) => ({ value: pct(b[0]), display: pct(b[0]).toFixed(1) + ' %' }), 'engine');
def('5B', 'Hybrid battery pack remaining life', '%', 1, (b) => ({ value: pct(b[0]), display: pct(b[0]).toFixed(1) + ' %' }), 'electrical');
def('5C', 'Engine oil temperature', '°C', 1, (b) => ({ value: tempC(b[0]), display: tempC(b[0]).toFixed(0) + ' °C' }), 'thermal');
def('5D', 'Fuel injection timing', '°', 2, (b) => ({ value: u16(b[0], b[1]) / 128 - 210, display: (u16(b[0], b[1]) / 128 - 210).toFixed(1) + '°' }), 'fuel');
def('5E', 'Engine fuel rate', 'L/h', 2, (b) => ({ value: u16(b[0], b[1]) / 20, display: (u16(b[0], b[1]) / 20).toFixed(2) + ' L/h' }), 'fuel');
def('61', "Driver's demand engine torque", '%', 1, (b) => ({ value: b[0] - 125, display: (b[0] - 125) + ' %' }), 'engine');
def('62', 'Actual engine torque', '%', 1, (b) => ({ value: b[0] - 125, display: (b[0] - 125) + ' %' }), 'engine');
def('63', 'Engine reference torque', 'Nm', 2, (b) => ({ value: u16(b[0], b[1]), display: u16(b[0], b[1]) + ' Nm' }), 'engine');
def('64', 'Engine percent torque data', '%', 5, (b) => ({ value: b[0] - 125, display: (b[0] - 125) + ' % · idle ' + (b[1] - 125) + ' %' }), 'engine');

export const PID_DEFS = Object.fromEntries(defs.map((d) => [d.pid, d]));

// Default live dashboard PIDs, in display order. Each is only requested when
// its support bitmap bit says the ECU supports it.
export const DEFAULT_LIVE_PIDS = [
  '0C', '0D', '04', '05', '0B', '0F', '10', '11', '03', '06', '07', '0E', '1F', '42', '2F', '5C', '14', '15', '16', '17',
];

export function decodePid(pid, dataBytes) {
  const key = String(pid).toUpperCase().replace(/^0X/, '').padStart(2, '0');
  const d = PID_DEFS[key];
  if (!d) {
    return {
      pid: key,
      name: 'PID 0x' + key,
      unit: 'raw',
      value: null,
      display: dataBytes && dataBytes.length ? dataBytes.map((n) => hex2(n)).join(' ') : 'No data',
      raw: Array.isArray(dataBytes) ? dataBytes.slice() : [],
      known: false,
    };
  }
  if (notEnough(dataBytes, d.bytes)) {
    return {
      pid: key,
      name: d.name,
      unit: d.unit,
      value: null,
      display: 'Response too short (' + (dataBytes ? dataBytes.length : 0) + ' of ' + d.bytes + ' bytes)',
      raw: Array.isArray(dataBytes) ? dataBytes.slice() : [],
      known: true,
    };
  }
  const result = d.decode(dataBytes, { pid: key });
  return {
    pid: key,
    name: d.name,
    unit: d.unit,
    category: d.category,
    value: result.value,
    display: result.display,
    extra: result.extra || null,
    raw: dataBytes.slice(0, d.bytes),
    known: true,
  };
}

export function parseSupportedBitmap(baseHex, dataBytes) {
  const base = parseInt(String(baseHex).toUpperCase(), 16);
  if (!Array.isArray(dataBytes) || dataBytes.length < 4) return null;
  const supported = [];
  for (let byte = 0; byte < 4; byte += 1) {
    for (let bit = 0; bit < 8; bit += 1) {
      if (dataBytes[byte] & (1 << (7 - bit))) {
        const pid = base + byte * 8 + bit + 1;
        supported.push(pid.toString(16).toUpperCase().padStart(2, '0'));
      }
    }
  }
  return supported;
}

export function buildSupportedBitmap(baseHex, pids) {
  const base = parseInt(String(baseHex).toUpperCase(), 16);
  const wanted = new Set(pids.map((p) => parseInt(String(p).toUpperCase(), 16)));
  const bytes = [0, 0, 0, 0];
  for (let n = 1; n <= 32; n += 1) {
    if (!wanted.has(base + n)) continue;
    const idx = Math.floor((n - 1) / 8);
    const bit = (n - 1) % 8;
    bytes[idx] |= 1 << (7 - bit);
  }
  return bytes;
}

export function decodeDtcPair(b1, b2) {
  const letter = ['P', 'C', 'B', 'U'][(b1 >> 6) & 3];
  return letter + ((b1 >> 4) & 3).toString() + (b1 & 0x0f).toString(16).toUpperCase() + (b2 >> 4).toString(16).toUpperCase() + (b2 & 0x0f).toString(16).toUpperCase();
}

export function encodeDtcPair(code) {
  const m = /^([PCBU])([0-3])([0-9A-F])([0-9A-F]{2})$/.exec(String(code).toUpperCase());
  if (!m) throw new Error('Invalid DTC code: ' + code);
  const b1 = (['P', 'C', 'B', 'U'].indexOf(m[1]) << 6) | (Number(m[2]) << 4) | parseInt(m[3], 16);
  const b2 = parseInt(m[4], 16);
  return [b1, b2];
}

export function pidName(pid) {
  const key = String(pid).toUpperCase().padStart(2, '0');
  return PID_DEFS[key] ? PID_DEFS[key].name : 'PID 0x' + key;
}

export function parseHexBytes(line) {
  const clean = String(line).replace(/[^0-9A-Fa-f]/g, '');
  if (!clean || clean.length % 2 !== 0) return null;
  const out = [];
  for (let i = 0; i < clean.length; i += 2) out.push(parseInt(clean.slice(i, i + 2), 16));
  return out;
}

export function bytesToHex(bytes) {
  return bytes.map((n) => hex2(n)).join(' ');
}

export function bytesToAscii(bytes) {
  return bytes.map((n) => (n >= 32 && n <= 126 ? String.fromCharCode(n) : '')).join('');
}
