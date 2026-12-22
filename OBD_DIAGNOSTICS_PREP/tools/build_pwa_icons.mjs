#!/usr/bin/env node
// Build the PWA PNG icons from code (no image tooling or dependencies).
// The same motif as icons/icon.svg: dark diagnostic panel, cyan/green pulse.
// Valid PNGs, zlib-compressed RGBA; run in CI/Docker before the site build or
// locally with `node OBD_DIAGNOSTICS_PREP/tools/build_pwa_icons.mjs`.
import fs from 'node:fs';
import path from 'node:path';
import zlib from 'node:zlib';
import { fileURLToPath } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ICONS = path.resolve(HERE, '..', 'app', 'icons');

const CRC_TABLE = (() => {
  const table = new Uint32Array(256);
  for (let n = 0; n < 256; n += 1) {
    let c = n;
    for (let k = 0; k < 8; k += 1) c = (c & 1) ? (0xedb88320 ^ (c >>> 1)) : (c >>> 1);
    table[n] = c >>> 0;
  }
  return table;
})();

function crc32(buffer) {
  let c = 0xffffffff;
  for (let i = 0; i < buffer.length; i += 1) c = CRC_TABLE[(c ^ buffer[i]) & 0xff] ^ (c >>> 8);
  return (c ^ 0xffffffff) >>> 0;
}

function pngChunk(type, data) {
  const typeBuf = Buffer.from(type, 'ascii');
  const length = Buffer.alloc(4);
  length.writeUInt32BE(data.length, 0);
  const crc = Buffer.alloc(4);
  crc.writeUInt32BE(crc32(Buffer.concat([typeBuf, data])), 0);
  return Buffer.concat([length, typeBuf, data, crc]);
}

function encodePng(width, height, rgba) {
  const signature = Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]);
  const ihdr = Buffer.alloc(13);
  ihdr.writeUInt32BE(width, 0);
  ihdr.writeUInt32BE(height, 4);
  ihdr[8] = 8; // bit depth
  ihdr[9] = 6; // RGBA
  ihdr[10] = 0;
  ihdr[11] = 0;
  ihdr[12] = 0;
  const stride = width * 4;
  const raw = Buffer.alloc((stride + 1) * height);
  for (let y = 0; y < height; y += 1) {
    raw[y * (stride + 1)] = 0;
    rgba.copy(raw, y * (stride + 1) + 1, y * stride, (y + 1) * stride);
  }
  const idat = zlib.deflateSync(raw, { level: 9 });
  return Buffer.concat([signature, pngChunk('IHDR', ihdr), pngChunk('IDAT', idat), pngChunk('IEND', Buffer.alloc(0))]);
}

function clamp01(v) { return Math.max(0, Math.min(1, v)); }
function mix(a, b, t) { return a + (b - a) * clamp01(t); }
function hex(c) { return [parseInt(c.slice(1, 3), 16), parseInt(c.slice(3, 5), 16), parseInt(c.slice(5, 7), 16)]; }

const DARK_A = hex('#102a40');
const DARK_B = hex('#060e17');
const BLUE = hex('#45b8ff');
const GREEN = hex('#3ce0b0');
const WHITE = hex('#e9f1fa');
const OK = hex('#45db9b');
const BORDER = hex('#2a4b68');

function inRoundRect(x, y, x0, y0, x1, y1, r) {
  if (x < x0 || x > x1 || y < y0 || y > y1) return false;
  const cx = x < x0 + r ? x0 + r : x > x1 - r ? x1 - r : x;
  const cy = y < y0 + r ? y0 + r : y > y1 - r ? y1 - r : y;
  const dx = x - cx;
  const dy = y - cy;
  return dx * dx + dy * dy <= r * r;
}

function distToSegment(px, py, x1, y1, x2, y2) {
  const dx = x2 - x1;
  const dy = y2 - y1;
  const len2 = dx * dx + dy * dy || 1;
  const t = Math.max(0, Math.min(1, ((px - x1) * dx + (py - y1) * dy) / len2));
  const qx = x1 + t * dx;
  const qy = y1 + t * dy;
  return Math.hypot(px - qx, py - qy);
}

function stroke(points, x, y, width) {
  let d = Infinity;
  for (let i = 0; i + 1 < points.length; i += 1) {
    d = Math.min(d, distToSegment(x, y, points[i][0], points[i][1], points[i + 1][0], points[i + 1][1]));
  }
  return d <= width / 2;
}

function drawIcon(size, { maskable = false } = {}) {
  // Supersample 2x for readable antialiased edges.
  const scale = 2;
  const n = size * scale;
  const big = Buffer.alloc(n * n * 4);
  const safe = maskable ? 0.26 : 0.12;
  const radius = maskable ? 0 : 24;
  for (let y = 0; y < n; y += 1) {
    for (let x = 0; x < n; x += 1) {
      const u = x / (n - 1);
      const v = y / (n - 1);
      const t = clamp01((u + v) / 2);
      let rgb = [mix(DARK_A[0], DARK_B[0], t), mix(DARK_A[1], DARK_B[1], t), mix(DARK_A[2], DARK_B[2], t)];
      let alpha = 255;
      if (!maskable) {
        // Transparent outside a rounded square (in the supersampled grid).
        const margin = 0.045;
        if (!inRoundRect(u, v, margin, margin, 1 - margin, 1 - margin, radius / size)) {
          rgb = [0, 0, 0];
          alpha = 0;
        }
      }
      if (alpha > 0) {
        // Subtle inner border for the non-maskable icon.
        if (!maskable && !inRoundRect(u, v, 0.085, 0.085, 0.915, 0.915, (radius - 10) / size)) {
          const d = Math.min(Math.abs(u - 0.085), Math.abs(u - 0.915), Math.abs(v - 0.085), Math.abs(v - 0.915));
          if (d > 0.0025) rgb = [mix(rgb[0], BORDER[0], 0.75), mix(rgb[1], BORDER[1], 0.75), mix(rgb[2], BORDER[2], 0.75)];
        }
        // Radar/pulse sweep, kept inside the safe zone.
        const sweepT = clamp01((u + v) / 2);
        const accent = [mix(BLUE[0], GREEN[0], sweepT), mix(BLUE[1], GREEN[1], sweepT), mix(BLUE[2], GREEN[2], sweepT)];
        const cx = 0.5;
        const cy = 0.5;
        const pulse = [
          [0.24, 0.62], [0.36, 0.62], [0.42, 0.50], [0.50, 0.72], [0.57, 0.38],
          [0.63, 0.62], [0.76, 0.62],
        ];
        if (stroke(pulse, u, v, 0.052)) rgb = accent;
        // Diagnostic connector block above the pulse.
        if (inRoundRect(u, v, 0.32, 0.32, 0.68, 0.49, 0.055)) {
          rgb = [16, 42, 64];
          if (inRoundRect(u, v, 0.342, 0.34, 0.658, 0.47, 0.038)) rgb = [10, 28, 44];
          if (stroke([[0.40, 0.42], [0.43, 0.38], [0.46, 0.42]], u, v, 0.030) || stroke([[0.48, 0.42], [0.51, 0.38], [0.54, 0.42]], u, v, 0.030) || stroke([[0.56, 0.42], [0.59, 0.38], [0.62, 0.42]], u, v, 0.030)) rgb = WHITE;
          if (inRoundRect(u, v, 0.318, 0.318, 0.682, 0.492, 0.06) && !inRoundRect(u, v, 0.332, 0.332, 0.668, 0.478, 0.05)) rgb = accent;
        }
        // Status dot (not text, no letters).
        const dx = u - 0.78;
        const dy = v - 0.78;
        const dd = dx * dx + dy * dy;
        if (dd < 0.05 * 0.05) rgb = OK;
        else if (dd < 0.09 * 0.09) rgb = [mix(rgb[0], OK[0], 0.28), mix(rgb[1], OK[1], 0.28), mix(rgb[2], OK[2], 0.28)];
        if (u < safe / 3 && v > 0.8) rgb = [mix(rgb[0], accent[0], 0.2), mix(rgb[1], accent[1], 0.2), mix(rgb[2], accent[2], 0.2)];
      }
      const i = (y * n + x) * 4;
      big[i] = Math.round(rgb[0]);
      big[i + 1] = Math.round(rgb[1]);
      big[i + 2] = Math.round(rgb[2]);
      big[i + 3] = alpha;
    }
  }
  // Downsample 2x2 in premultiplied alpha so transparent corners stay clean.
  const out = Buffer.alloc(size * size * 4);
  for (let y = 0; y < size; y += 1) {
    for (let x = 0; x < size; x += 1) {
      let r = 0; let g = 0; let b = 0; let a = 0;
      for (let sy = 0; sy < scale; sy += 1) {
        for (let sx = 0; sx < scale; sx += 1) {
          const i = ((y * scale + sy) * n + (x * scale + sx)) * 4;
          const pa = big[i + 3] / 255;
          r += big[i] * pa; g += big[i + 1] * pa; b += big[i + 2] * pa; a += pa;
        }
      }
      const o = (y * size + x) * 4;
      if (a > 0) {
        out[o] = Math.round(r / a);
        out[o + 1] = Math.round(g / a);
        out[o + 2] = Math.round(b / a);
        out[o + 3] = Math.round((a / (scale * scale)) * 255);
      }
    }
  }
  return encodePng(size, size, out);
}

const outputs = [
  ['icon-192.png', 192, { maskable: false }],
  ['icon-512.png', 512, { maskable: false }],
  ['icon-maskable-512.png', 512, { maskable: true }],
  ['apple-touch-icon.png', 180, { maskable: true }],
  ['favicon-32.png', 32, { maskable: false }],
];
fs.mkdirSync(ICONS, { recursive: true });
for (const [name, size, options] of outputs) {
  const png = drawIcon(size, options);
  fs.writeFileSync(path.join(ICONS, name), png);
  console.log('Wrote ' + name + ' (' + size + '×' + size + ', ' + png.length + ' bytes)');
}
