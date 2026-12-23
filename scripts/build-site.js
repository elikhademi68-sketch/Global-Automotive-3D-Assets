#!/usr/bin/env node
// Build the slim published site into dist/.
//
// FreeMilk publishes a site with a package.json "build" script from dist/,
// build/ or out/, with a 100 MB limit. The repository's GLBs and audio are
// hundreds of MB and are not needed in the upload: viewer/index.html and
// garage/index.html already load every GLB, preview image and photograph from
// raw.githubusercontent.com/<owner>/<repo>/main/..., and the diagnostics app
// loads its preview images the same way.
//
// So dist/ carries only:
//   - the HTML pages (home page, viewer, garage, diagnostics app, wireframes);
//   - the JSON documents the pages actually fetch (data/, ASSET_INDEX.json,
//     exploded-view records, REAL_VEHICLE_ASSETS index/garage details);
//   - ASSET_INDEX.json (the repo index the viewer and diagnostics app read).
//
// Per-asset metadata.json files under assets/, 03_GENERIC_AUTOMOTIVE_COMPONENTS/,
// 04_CAD_ASSETS/ and 05_GLB_ASSETS/ are loaded from raw.githubusercontent.com
// on main by viewer/index.html, so they are kept out of dist/ to stay under
// FreeMilk's 2,000-file published-site limit. The Phase 4 bulk stage snapshots
// (classified/acquired/validated/snapshot) and the duplicated report copies of
// the manifest and index are repository evidence that no page fetches, so they
// stay out of dist/ too; GLOBAL_VEHICLE_ASSETS/MANIFESTS/global_vehicle_index.json,
// which viewer and garage read, is still copied.
//
// The script fails if dist/ would exceed 100 MB, so a growing data set cannot
// break the published site unnoticed.
'use strict';

const fs = require('node:fs');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '..');
const DIST = path.join(ROOT, 'dist');
const MAX_MB = 100;
const DIST_JSON_SKIP_PREFIXES = [
  'assets/',
  '03_GENERIC_AUTOMOTIVE_COMPONENTS/',
  '04_CAD_ASSETS/',
  '05_GLB_ASSETS/',
  'GLOBAL_VEHICLE_ASSETS/MANIFESTS/global_phase4_acquired.json',
  'GLOBAL_VEHICLE_ASSETS/MANIFESTS/global_phase4_classified.json',
  'GLOBAL_VEHICLE_ASSETS/MANIFESTS/global_phase4_validated.json',
  'GLOBAL_VEHICLE_ASSETS/MANIFESTS/global_phase4_previous_manifest.json',
  'GLOBAL_VEHICLE_ASSETS/REPORTS/global_vehicle_manifest.json',
  'GLOBAL_VEHICLE_ASSETS/REPORTS/global_vehicle_index.json',
  'GLOBAL_VEHICLE_ASSETS/REPORTS/global_vehicle_phase4_report.json',
];

const HTML_PAGES = [
  'index.html',
  'viewer/index.html',
  'garage/index.html',
  'OBD_DIAGNOSTICS_PREP/app/index.html',
  'OBD_DIAGNOSTICS_PREP/ux/diagnostic_flow_wireframes.html',
  'OBD_DIAGNOSTICS_PREP/app/README.md'
];

const SKIP_DIRS = new Set(['.git', 'node_modules', 'dist', '.phase2_cache']);

function copyOne(rel) {
  const src = path.join(ROOT, rel);
  if (!fs.existsSync(src)) throw new Error('Missing site source file: ' + rel);
  const dest = path.join(DIST, rel);
  fs.mkdirSync(path.dirname(dest), { recursive: true });
  fs.copyFileSync(src, dest);
  return fs.statSync(src).size;
}

function walk(dirRel, files) {
  const dir = path.join(ROOT, dirRel);
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const rel = dirRel ? dirRel + '/' + entry.name : entry.name;
    if (entry.isDirectory()) {
      if (SKIP_DIRS.has(entry.name)) continue;
      walk(rel, files);
    } else if (entry.isFile()) {
      files.push(rel);
    }
  }
}

function totalBytes(dir) {
  let total = 0;
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const p = path.join(dir, entry.name);
    if (entry.isDirectory()) total += totalBytes(p);
    else if (entry.isFile()) total += fs.statSync(p).size;
  }
  return total;
}

fs.rmSync(DIST, { recursive: true, force: true });
fs.mkdirSync(DIST, { recursive: true });

let pages = 0;
for (const rel of HTML_PAGES) {
  copyOne(rel);
  pages += 1;
}

// The OBD diagnostics app is now a small module app (plain ES modules, no
// bundler): copy its HTML shell, styles and JavaScript modules next to it so
// the Node product server can serve them from dist/ with correct MIME types.
const appFiles = [];
walk('OBD_DIAGNOSTICS_PREP/app', appFiles);
let appAssets = 0;
for (const rel of appFiles) {
  if (!/(\.mjs|\.js|\.css|\.webmanifest|\.png|\.svg|\.ico)$/i.test(rel)) continue;
  if (rel.endsWith('/server.mjs')) continue;
  copyOne(rel);
  appAssets += 1;
}

const allFiles = [];
walk('', allFiles);
const jsonFiles = allFiles.filter((rel) => {
  if (!rel.toLowerCase().endsWith('.json')) return false;
  return !DIST_JSON_SKIP_PREFIXES.some((prefix) => rel.startsWith(prefix));
});
for (const rel of jsonFiles) copyOne(rel);

const bytes = totalBytes(DIST);
const mb = bytes / 1048576;
const summary = `Built dist/: ${pages} page files, ${appAssets} app module/style assets, ${jsonFiles.length} JSON files, ${mb.toFixed(1)} MB`;
console.log(summary);
if (mb > MAX_MB) {
  console.error(
    `The published site would be ${mb.toFixed(1)} MB, over the ${MAX_MB} MB limit. ` +
    'Keep GLBs/audio and per-asset metadata out of dist/ (they load from raw.githubusercontent.com on main) ' +
    'and trim unused JSON data before publishing.'
  );
  process.exit(1);
}
console.log('Under the 100 MB published-site limit.');
