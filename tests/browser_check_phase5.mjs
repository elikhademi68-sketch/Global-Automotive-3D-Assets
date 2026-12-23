#!/usr/bin/env node
/**
 * Real headless-browser rendering check for the Phase 5 global vehicle acquisition.
 *
 * It opens the committed viewer and garage in headless Chromium (SwiftShader WebGL),
 * loads one real Phase 5 release GLB through the app's own API, renders it and reads
 * the WebGL pixel statistics back from the live canvas. No placeholder GLB and no
 * mocked GLTFLoader are used: the GLB is fetched from its public GitHub Release URL.
 *
 * Phase 5 records are usually generic sample/community assets, so the check does not
 * require a real production vehicle: it prefers a real Phase 5 record when one exists
 * and otherwise renders the acquired generic Phase 5 GLB itself, recording honestly
 * which record it tested.
 *
 * Usage: PREVIEW_BASE=http://127.0.0.1:8765 node tests/browser_check_phase5.mjs
 */
import { chromium } from 'playwright';
import { readFileSync, writeFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const INDEX_PATH = resolve(ROOT, 'GLOBAL_VEHICLE_ASSETS/MANIFESTS/global_vehicle_index.json');
const OUT_PATH = resolve(ROOT, 'GLOBAL_VEHICLE_ASSETS/REPORTS/global_phase5_browser_check.json');
const BASE = (process.env.PREVIEW_BASE || 'http://127.0.0.1:8765').replace(/\/+$/, '');
const RELEASE_PREFIX = 'https://github.com/elikhademi68-sketch/Global-Automotive-3D-Assets/releases/download/';
const PHASE5_ORIGIN = 'global_completion_phase5';
const MAX_ATTEMPTS = 12;
const MAX_CANDIDATE_BYTES = 32 * 1024 * 1024;
const SKIP_SOURCES = new Set(['github-coopercodes-bmwglb']);
const VIEWER_SHOT = '/tmp/phase5_browser_viewer.png';
const GARAGE_SHOT = '/tmp/phase5_browser_garage.png';
const BOOT_TIMEOUT_MS = 240000;

function nowIso() {
  return new Date().toISOString().replace(/\.\d{3}Z$/, 'Z');
}

function loadCandidates() {
  const doc = JSON.parse(readFileSync(INDEX_PATH, 'utf-8'));
  const vehicles = Array.isArray(doc.vehicles) ? doc.vehicles : [];
  const isReal = (v) => v.real_production_vehicle === true
    || v.global_classification === 'COMPLETE_REAL_VEHICLE'
    || v.global_classification === 'PARTIAL_REAL_VEHICLE';
  const isToy = (v) => /toy\s*car/i.test(String(v.vehicle_id || '') + ' ' + String(v.asset_id || ''));
  const phase5 = vehicles.filter((v) => v && v.asset_origin === PHASE5_ORIGIN
    && v.glb && typeof v.glb.asset_url === 'string'
    && v.glb.asset_url.startsWith(RELEASE_PREFIX)
    && Number(v.glb.bytes || 0) > 0);
  const phase5Real = phase5.filter(isReal);
  // Prefer a textured model (a flat single-material mesh cannot show distinct colours),
  // then a real production vehicle, then a non-toy model, then the smallest file.
  const isTextured = (v) => Number(v.texture_count || 0) > 0 || Number(v.glb.textures || 0) > 0;
  const rank = (v) => [isTextured(v) ? 0 : 1, isReal(v) ? 0 : 1, isToy(v) ? 1 : 0, Number(v.glb.bytes || 0)];
  const candidates = phase5
    .filter((v) => !SKIP_SOURCES.has(String(v.source_id || ''))
      && Number(v.glb.bytes) <= MAX_CANDIDATE_BYTES)
    .sort((a, b) => {
      const ra = rank(a);
      const rb = rank(b);
      for (let i = 0; i < ra.length; i += 1) {
        if (ra[i] !== rb[i]) return ra[i] - rb[i];
      }
      return String(a.vehicle_id).localeCompare(String(b.vehicle_id));
    });
  return { total: vehicles.length, phase5: phase5.length, phase5_real: phase5Real.length, candidates };
}

// GitHub release download URLs redirect to objects.githubusercontent.com without a CORS
// header, so a page on http://127.0.0.1:8765 cannot read the GLB directly. This route
// fetches the REAL release asset over the network (Playwright's request context is not
// subject to CORS) and returns the same bytes to the page with the CORS header added.
// No GLB is mocked or replaced: bytes, size and SHA-256 are the release asset's own.
const RELEASE_ROUTE = '**/releases/download/**';

async function installReleaseRoute(page) {
  await page.route(RELEASE_ROUTE, async (route) => {
    try {
      const response = await route.fetch({ maxRedirects: 20 });
      const headers = { ...response.headers(), 'access-control-allow-origin': '*' };
      delete headers['content-encoding'];
      delete headers['content-length'];
      delete headers['transfer-encoding'];
      await route.fulfill({ status: response.status(), headers, body: await response.body() });
    } catch (err) {
      console.log('release route fetch failed (' + String((err && err.message) || err) + '); continuing the request.');
      await route.continue();
    }
  });
}

function ignoredConsole(text) {
  // Missing source thumbnails / favicons are expected in the local static server; they are
  // not rendering failures. Real page errors still fail the check.
  return /favicon|thumb|thumbnail|404|Failed to load resource/i.test(text);
}

async function testViewer(browser, vehicle) {
  const page = await browser.newPage({ viewport: { width: 1100, height: 800 } });
  const errors = [];
  page.on('pageerror', (err) => errors.push('pageerror: ' + String((err && err.message) || err)));
  page.on('console', (msg) => {
    if (msg.type() !== 'error') return;
    const text = msg.text();
    if (!ignoredConsole(text)) errors.push('console: ' + text);
  });
  try {
    await installReleaseRoute(page);
    await page.goto(`${BASE}/viewer/index.html?tab=vehicles`, { waitUntil: 'domcontentloaded', timeout: 120000 });
    await page.waitForFunction(
      () => Boolean(window.__viewerApi) && window.__viewerApi.getState().status === 'index-ready',
      null, { timeout: BOOT_TIMEOUT_MS });
    const result = await page.evaluate(async (id) => {
      const detail = window.__viewerApi.selectVehicleRecord(id);
      const ok = await window.__viewerApi.loadVehicleGlb(id);
      const state = window.__viewerApi.getState();
      const stats = window.__viewerApi.glStats();
      return {
        ok, detail_vehicle_id: detail ? detail.vehicle_id : null,
        state: { status: state.status, vehicleGlbLoaded: state.vehicleGlbLoaded, error: state.error },
        stats,
      };
    }, vehicle.vehicle_id);
    await page.screenshot({ path: VIEWER_SHOT, fullPage: false });
    if (errors.length) throw new Error('viewer page errors: ' + errors.join(' | '));
    if (result.detail_vehicle_id !== vehicle.vehicle_id) {
      throw new Error(`viewer selectVehicleRecord returned ${result.detail_vehicle_id}`);
    }
    if (result.ok !== true) throw new Error('viewer loadVehicleGlb returned false: ' + JSON.stringify(result.state));
    if (result.state.status !== 'ready') throw new Error('viewer status ' + result.state.status + ': ' + result.state.error);
    if (result.state.vehicleGlbLoaded !== vehicle.vehicle_id) throw new Error('viewer vehicleGlbLoaded mismatch');
    const s = result.stats || {};
    if (s.contextLost !== false) throw new Error('viewer WebGL context lost');
    if (!(Number(s.triangles) > 0)) throw new Error('viewer rendered 0 triangles');
    if (!(Number(s.uniqueColors) >= 4)) throw new Error('viewer uniqueColors=' + s.uniqueColors);
    if (!(Number(s.nonBlankPixels) >= 100)) throw new Error('viewer nonBlankPixels=' + s.nonBlankPixels);
    return {
      loaded: true, contextLost: s.contextLost, triangles: Number(s.triangles), calls: Number(s.calls),
      uniqueColors: Number(s.uniqueColors), nonBlankPixels: Number(s.nonBlankPixels),
      samplePixels: Number(s.samplePixels), width: Number(s.width), height: Number(s.height),
    };
  } finally {
    await page.close();
  }
}

async function testGarage(browser, vehicle) {
  const page = await browser.newPage({ viewport: { width: 1100, height: 800 } });
  const errors = [];
  page.on('pageerror', (err) => errors.push('pageerror: ' + String((err && err.message) || err)));
  page.on('console', (msg) => {
    if (msg.type() !== 'error') return;
    const text = msg.text();
    if (!ignoredConsole(text)) errors.push('console: ' + text);
  });
  try {
    await installReleaseRoute(page);
    await page.goto(`${BASE}/garage/index.html?nav=vehicles`, { waitUntil: 'domcontentloaded', timeout: 120000 });
    await page.waitForFunction(
      () => Boolean(window.__garageApi) && Boolean(window.__garageState) && window.__garageState.status === 'ready',
      null, { timeout: BOOT_TIMEOUT_MS });
    const result = await page.evaluate(async (assetId) => {
      const ok = await window.__garageApi.selectVehicle(assetId);
      const state = window.__garageState;
      const summary = window.__garageApi.sceneSummary();
      const stats = window.__garageApi.renderAndPixelStats();
      return {
        ok, state: { status: state.status, vehicleLoaded: state.vehicleLoaded, error: state.error },
        summary, stats,
      };
    }, vehicle.asset_id);
    await page.screenshot({ path: GARAGE_SHOT, fullPage: false });
    if (errors.length) throw new Error('garage page errors: ' + errors.join(' | '));
    if (result.ok !== true) throw new Error('garage selectVehicle returned false');
    if (result.state.vehicleLoaded !== vehicle.asset_id) throw new Error('garage vehicleLoaded mismatch');
    if (!(Number(result.summary && result.summary.vehicleMeshes) > 0)) {
      throw new Error('garage scene has no vehicle mesh: ' + JSON.stringify(result.summary || {}));
    }
    const s = result.stats || {};
    if (s.loadedVehicle !== vehicle.asset_id) throw new Error('garage loadedVehicle mismatch');
    if (s.contextLost !== false) throw new Error('garage WebGL context lost');
    if (!(Number(s.triangles) > 0)) throw new Error('garage rendered 0 triangles');
    if (!(Number(s.uniqueColors) >= 4)) throw new Error('garage uniqueColors=' + s.uniqueColors);
    if (!(Number(s.nonBlankPixels) >= 100)) throw new Error('garage nonBlankPixels=' + s.nonBlankPixels);
    return {
      loaded: true, contextLost: s.contextLost, triangles: Number(s.triangles), calls: Number(s.calls),
      uniqueColors: Number(s.uniqueColors), nonBlankPixels: Number(s.nonBlankPixels),
      samplePixels: Number(s.samplePixels), width: Number(s.width), height: Number(s.height),
      vehicleMeshes: Number(result.summary.vehicleMeshes), roomMeshes: Number(result.summary.roomMeshes || 0),
    };
  } finally {
    await page.close();
  }
}

async function main() {
  const selection = loadCandidates();
  console.log(`Phase 5 browser check: ${selection.total} indexed vehicles, ${selection.phase5} Phase 5 vehicles with GLB, ${selection.phase5_real} of them real production vehicles, ${selection.candidates.length} candidate(s) to try against ${BASE}.`);
  if (!selection.candidates.length) {
    throw new Error('no Phase 5 release GLB is present in the index');
  }
  const launchArgs = ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist', '--disable-dev-shm-usage'];
  let browser = null;
  try {
    // GitHub's ubuntu runners ship Google Chrome; prefer it when the bundled Chromium
    // build of this Playwright version does not match the runner's Ubuntu release.
    browser = await chromium.launch({ headless: true, channel: 'chrome', args: launchArgs });
  } catch (channelError) {
    console.log('system Chrome channel unavailable (' + String((channelError && channelError.message) || channelError) + '); using bundled Chromium.');
    browser = await chromium.launch({ headless: true, args: launchArgs });
  }
  const chromiumVersion = browser.version();
  const attempts = [];
  let chosen = null;
  let viewerStats = null;
  let garageStats = null;
  try {
    for (const vehicle of selection.candidates.slice(0, MAX_ATTEMPTS)) {
      const label = `${vehicle.vehicle_id} (${vehicle.brand} ${vehicle.model}, ${vehicle.glb.bytes} bytes, source ${vehicle.source_id})`;
      console.log('Trying ' + label);
      let viewer = null;
      let garage = null;
      try {
        viewer = await testViewer(browser, vehicle);
      } catch (err) {
        attempts.push({ vehicle_id: vehicle.vehicle_id, surface: 'viewer', ok: false, error: String((err && err.message) || err) });
        console.log('  viewer failed: ' + String((err && err.message) || err));
        continue;
      }
      try {
        garage = await testGarage(browser, vehicle);
      } catch (err) {
        attempts.push({ vehicle_id: vehicle.vehicle_id, surface: 'garage', ok: false, error: String((err && err.message) || err) });
        console.log('  garage failed: ' + String((err && err.message) || err));
        continue;
      }
      attempts.push({ vehicle_id: vehicle.vehicle_id, surface: 'viewer+garage', ok: true });
      chosen = vehicle;
      viewerStats = viewer;
      garageStats = garage;
      break;
    }
  } finally {
    await browser.close();
  }
  const base = {
    schema_version: '1.0',
    tested_on: nowIso(),
    preview_base: BASE,
    chromium_version: chromiumVersion,
    index_vehicle_count: selection.total,
    phase5_glb_count: selection.phase5,
    phase5_real_glb_count: selection.phase5_real,
    viewer_screenshot: VIEWER_SHOT,
    garage_screenshot: GARAGE_SHOT,
    release_fetch: 'The GLB bytes were fetched over the network from the vehicle\'s real GitHub Release download URL by the browser route (route.fetch follows GitHub\'s redirect to objects.githubusercontent.com) and returned to the page with Access-Control-Allow-Origin: * because GitHub release redirects send no CORS header for the local http://127.0.0.1:8765 origin. No GLB is mocked or substituted.',
    attempts,
  };
  if (!chosen || !viewerStats || !garageStats) {
    const failed = {
      ...base, status: 'failed', vehicle_id: null, asset_id: null,
      errors: attempts.map((a) => `${a.vehicle_id}:${a.surface}: ${a.error || 'failed'}`),
      viewer: { loaded: false }, garage: { loaded: false },
    };
    writeFileSync(OUT_PATH, JSON.stringify(failed, null, 2) + '\n', 'utf-8');
    throw new Error('no Phase 5 GLB could be loaded and rendered in both viewer and garage: ' + failed.errors.join(' | '));
  }
  const releaseMatch = String(chosen.glb.asset_url || '').match(/\/releases\/download\/([^/]+)\//);
  const payload = {
    ...base,
    status: 'passed',
    asset_origin: PHASE5_ORIGIN,
    vehicle_id: chosen.vehicle_id,
    asset_id: chosen.asset_id,
    brand: chosen.brand,
    model: chosen.model,
    real_production_vehicle: chosen.real_production_vehicle === true
      || chosen.global_classification === 'COMPLETE_REAL_VEHICLE'
      || chosen.global_classification === 'PARTIAL_REAL_VEHICLE',
    global_classification: chosen.global_classification,
    source_id: chosen.source_id,
    release_tag: chosen.glb.release_tag || chosen.release_tag || (releaseMatch ? releaseMatch[1] : null),
    asset_url: chosen.glb.asset_url,
    size_bytes: chosen.glb.bytes,
    viewer: viewerStats,
    garage: garageStats,
  };
  writeFileSync(OUT_PATH, JSON.stringify(payload, null, 2) + '\n', 'utf-8');
  console.log(`PASSED: rendered ${chosen.vehicle_id} in viewer (triangles=${viewerStats.triangles}, colours=${viewerStats.uniqueColors}) and garage (triangles=${garageStats.triangles}, colours=${garageStats.uniqueColors}).`);
}

main().catch((err) => {
  console.error('Phase 5 browser check FAILED: ' + String((err && err.stack) || err));
  process.exit(1);
});
