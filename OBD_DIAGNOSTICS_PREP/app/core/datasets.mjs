// Generic reference datasets only. There is no stored vehicle profile here:
// vehicle identity comes from the connected ECU (and an online VIN decode if
// the user asks for it). These files are generic DTC knowledge, relationship
// mappings and visual asset records, not preloaded cars.

export const DATA_PATHS = {
  dtcKb: '../data/workstream_b/dtc_knowledge_base_phase2.json',
  relationships: '../data/phase2/dtc_relationships.json',
  sources: '../data/source_manifest.json',
  assets: '../data/workstream_a/asset_index.json',
  repoIndex: '../../ASSET_INDEX.json',
};

const cache = new Map();

export async function fetchJson(path, fetchImpl = globalThis.fetch) {
  const res = await fetchImpl(path, { headers: { accept: 'application/json' } });
  if (!res.ok) throw new Error('HTTP ' + res.status + ' for ' + path);
  const text = await res.text();
  try {
    return JSON.parse(text);
  } catch (err) {
    throw new Error('Invalid JSON in ' + path + ': ' + (err.message || String(err)));
  }
}

export async function loadDataset(id, { reload = false, fetchImpl = globalThis.fetch } = {}) {
  if (!reload && cache.has(id)) return cache.get(id);
  const path = DATA_PATHS[id];
  if (!path) throw new Error('Unknown dataset: ' + id);
  const data = await fetchJson(path, fetchImpl);
  cache.set(id, data);
  return data;
}

export function clearDatasetCache() { cache.clear(); }

export function validateDtcKnowledge(kb) {
  if (!kb || !Array.isArray(kb.records)) throw new Error('DTC knowledge base has no records array');
  const codes = new Set();
  for (const r of kb.records) {
    if (!r || typeof r.code !== 'string') throw new Error('DTC record is missing a code');
    if (codes.has(r.code)) throw new Error('Duplicate DTC code in generic KB: ' + r.code);
    codes.add(r.code);
  }
  return { count: kb.records.length, codes };
}

export function buildKnowledgeIndex(kb, relationships, sources) {
  const byCode = new Map();
  for (const rec of (kb && kb.records) || []) byCode.set(rec.code, rec);
  const relByCode = new Map();
  for (const rel of (relationships && relationships.relationships) || []) relByCode.set(rel.code, rel);
  const procedures = new Map();
  for (const p of (relationships && relationships.procedures) || []) procedures.set(p.procedure_id, p);
  const sourceById = new Map();
  for (const s of (sources && sources.sources) || []) sourceById.set(s.source_id, s);
  return { kb, relationships, sources, byCode, relByCode, procedures, sourceById };
}

export function buildAssetIndex(assets, repoIndex) {
  const byId = new Map();
  const acquired = (assets && assets.acquired_assets) || [];
  for (const a of acquired) byId.set(a.asset_id, { ...a, _collection: 'workstream_a' });
  for (const a of (repoIndex && repoIndex.assets) || []) {
    if (!byId.has(a.asset_id)) byId.set(a.asset_id, { ...a, _collection: 'repo_index' });
  }
  const discovered = (assets && assets.discovered_candidates) || [];
  return { byId, acquired, discovered, repoSummary: repoIndex ? repoIndex.summary || null : null };
}

export function assetRawUrl(entry) {
  if (!entry) return null;
  if (entry.asset_url) return entry.asset_url;
  const p = entry.local_path || entry.glb_path || null;
  if (!p) return null;
  return 'https://raw.githubusercontent.com/elikhademi68-sketch/Global-Automotive-3D-Assets/main/' + String(p).split('/').map(encodeURIComponent).join('/');
}

export function assetPreviewUrl(entry) {
  if (!entry) return null;
  const p = entry.preview_path || null;
  if (!p) return null;
  return 'https://raw.githubusercontent.com/elikhademi68-sketch/Global-Automotive-3D-Assets/main/' + String(p).split('/').map(encodeURIComponent).join('/');
}

export function findAssetsForComponent(assetIndex, componentName, category, exampleIds) {
  const ids = new Set(exampleIds || []);
  const matches = [];
  for (const a of assetIndex.acquired) {
    if (ids.has(a.asset_id)) matches.push({ ...a, _reason: 'named by the generic DTC relationship' });
  }
  if (!matches.length) {
    for (const a of assetIndex.acquired) {
      if (category && a.category === category) matches.push({ ...a, _reason: 'category match (not a fitment or location claim)' });
    }
  }
  if (!matches.length && componentName) {
    const q = String(componentName).toLowerCase();
    for (const a of assetIndex.acquired) {
      if (String(a.name || '').toLowerCase().includes(q) || String(a.category || '').toLowerCase().includes(q)) {
        matches.push({ ...a, _reason: 'name/category text match (visual reference only)' });
      }
    }
  }
  return matches.slice(0, 12);
}
