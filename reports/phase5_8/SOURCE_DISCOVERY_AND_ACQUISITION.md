# Phase 5.8 — graphics asset discovery and acquisition

Hand-written from the committed files: `06_METADATA/Acquisition/source_probe.json`
(probe commit `20503fb`), `06_METADATA/Acquisition/acquisition_report.json`
(run `2026-12-18T10:31:19Z`), the 11 new `metadata.json` files, `ASSET_INDEX.json`
and the GitHub Actions API. Every figure is read from one of those; nothing is
estimated and no asset is claimed that is not in the tree.

## 1. What this phase adds

- A new CC0 acquisition source, **Poly Haven**, read through its public API
  (`api.polyhaven.com`, used under its own API Terms) — no page is scraped.
- A standard-library **glTF bundle packer**
  (`07_TOOLS_AND_CONVERSION/Acquisition/gltf_to_glb.py`): the source publishes a
  `.gltf` with a separate `.bin` and texture files, and the packer merges the
  buffer into the BIN chunk and embeds every image as a bufferView, so each
  stored asset is one self-contained GLB with no external uri.
- A new component category **`Workshop_Equipment`** (title "Workshop
  equipment"), its Phase 4 taxonomy (multimeters, oscilloscopes, battery
  testers, OBD-II scan tools, air compressors, other workshop equipment) and a
  `workshop` system in the Phase 5.2 systems taxonomy.
- New discovery probes for **Poly Haven**, **ambientCG**, **Openverse**, the
  **Hugging Face dataset search** and the **Khronos sample assets**, listed in
  `07_TOOLS_AND_CONVERSION/Discovery/sources.json`.
- **11 Poly Haven CC0 models acquired, converted to GLB and validated.**

## 2. Source discovery (probe commit `20503fb`)

| Source | What the probe read | Result | Licence |
| --- | --- | --- | --- |
| Poly Haven | `api.polyhaven.com/assets?t=models` | 522 models, 111 automotive-related by name/tag | CC0 1.0 (`polyhaven.com/license`) |
| ambientCG | `ambientcg.com/api/v2/full_json` | 2,062 materials, 2,959 3D models | CC0 1.0 (`docs.ambientcg.com/license/`) |
| Openverse | `api.openverse.org/v1/images/` with `license=cc0,by` | "obd-ii scanner" 0, "elm327 adapter" 0, "multimeter" 240, "car instrument cluster" 240, "car dashboard" 240, "engine sensor" 240 reported results | CC0 / CC BY per image |
| Hugging Face dataset search | `huggingface.co/api/datasets?search=…` | 0 datasets for "automotive 3d", "car parts glb", "vehicle glb", "obd diagnostics" | per dataset tag |
| Khronos glTF-Sample-Assets | `api.github.com/.../contents/Models` | 157 models, 4 automotive-named (CarConcept, CarbonFibre, ClearCoatCarPaint, ToyCar) | per model README |

A probe hit is a candidate only. None of ambientCG, Openverse, the Hugging Face
search or Khronos advertises a downloadable **OBD-II scanner or ELM327 adapter**:
that gap is still open (section 7).

## 3. Acquisition run

| Field | Value |
| --- | --- |
| Run | `2026-12-18T10:31:19Z`, workflow "Acquire assets", GitHub Actions run `50276386958` (success) |
| Bot commit | `bef5256` — "feat: acquire automotive component assets from approved sources" |
| Source | `polyhaven-workshop-equipment` (kind `polyhaven_model`), resolution 1k |
| Candidates discovered | 11 (512 catalogue models counted as skipped_unmapped) |
| Downloaded | 11 |
| Converted (packed to GLB) | 11 |
| Validated | 11, 0 with warnings |
| Rejected | 0 · Failed downloads 0 · Duplicates 0 |
| Bytes downloaded / stored | 33,018,223 / 32,928,884 |
| Previews saved | 11 (Poly Haven PNG thumbnails, 512 px) |
| Licence page stored | `06_METADATA/Licensing/sources/polyhaven-license-page.txt` |

## 4. The 11 assets

Every asset is CC0 1.0, accuracy class **C** (realistic model authored by Poly
Haven with source-stated dimensions, not OEM CAD), compatibility state **C**
(generic; no part number and no vehicle fitment is claimed).

| Asset id | Component category | Subcategory |
| --- | --- | --- |
| `G3D-POLYHAVEN-RETRO-MULTIMETER` | Workshop_Equipment | multimeters |
| `G3D-POLYHAVEN-OLD-MILITARY-COMPRESSOR` | Workshop_Equipment | air_compressors |
| `G3D-POLYHAVEN-BENCH-VICE-01` | Workshop_Equipment | workshop_equipment_misc |
| `G3D-POLYHAVEN-METAL-TOOL-CHEST` | Workshop_Equipment | workshop_equipment_misc |
| `G3D-POLYHAVEN-PORTABLE-GENERATOR` | Workshop_Equipment | workshop_equipment_misc |
| `G3D-POLYHAVEN-PORTABLE-WELDING-CART` | Workshop_Equipment | workshop_equipment_misc |
| `G3D-POLYHAVEN-POWER-BOX-01` | Electrical_Components | electrical_misc |
| `G3D-POLYHAVEN-MODULAR-ELECTRIC-CABLES` | Electrical_Components | electrical_misc |
| `G3D-POLYHAVEN-MODULAR-AIRDUCT-CIRCULAR-01` | HVAC_System | air_ducts |
| `G3D-POLYHAVEN-MODULAR-AIRDUCT-RECTANGULAR-01` | HVAC_System | air_ducts |
| `G3D-POLYHAVEN-METAL-JERRYCAN-GREEN` | Fuel_System | fuel_misc |

Example of one stored record (`G3D-POLYHAVEN-RETRO-MULTIMETER`): GLB
`03_GENERIC_AUTOMOTIVE_COMPONENTS/Workshop_Equipment/Retro_Multimeter_PolyHaven/retro_multimeter_1k.glb`,
1,387,696 bytes, **valid**, 7 meshes / 8 primitives / 6,865 vertices / **8,948
triangles**, 6 textures in 4 embedded images, bounds −0.135…0.081 × −0.010…0.220 ×
−0.031…0.199 m, source-stated dimensions 0.216 × 0.2026 × 0.2786 m, author
"elli moeller (Poly Haven)", SHA-256 `63487b66f850…b454`, source page
`https://polyhaven.com/a/retro_multimeter`. The other ten follow the same shape;
each records its own author, source page, source dimensions, bundle file list and
SHA-256.

## 5. Licence audit

- All 11 assets: `license_type` **CC0-1.0**, `commercial_use_permitted` true,
  `attribution_required` false, `license_url` CC0 1.0 legal code.
- Licence evidence: the Poly Haven licence page ("All assets … are licensed as
  CC0") is stored at `06_METADATA/Licensing/sources/polyhaven-license-page.txt`
  and its URL is repeated in every asset's `acquisition.licence_evidence`.
- The creator of each model is still recorded in `author`, and the per-asset
  attribution text cites the Poly Haven source page.
- ambientCG and Openverse: counted only; nothing acquired, so no licence is
  claimed for any stored file from them.

## 6. Repository counts after this phase

| Measure | Before | After |
| --- | ---: | ---: |
| Stored 3D assets (`ASSET_INDEX.json`) | 1,435 | **1,446** |
| Individual components | 726 | **737** |
| Categories populated | 17 | **18** |
| Assets with commercial use permitted | 1,435 | **1,446** |
| CC0-1.0 assets | 1,092 | **1,103** |
| Accuracy class C assets | 15 | **26** |
| Total triangles | 81,834,655 | **82,127,062** |

Component categories that changed: Workshop_Equipment 0 → **6**,
Electrical_Components 27 → **29**, HVAC_System 8 → **10**, Fuel_System 15 → **16**.

## 7. What is still missing after Phase 5.8

| Group | State |
| --- | --- |
| OBD-II equipment (ELM327 adapter, diagnostic scanner, cables/connectors) | **open** — Poly Haven has no OBD-II model; Openverse returned 0 results for "obd-ii scanner" and "elm327 adapter"; the Hugging Face dataset search returned 0 |
| Oscilloscope, battery tester/charger, dedicated scan tool | **open** — the Workshop_Equipment subcategories exist with 0 assets; no approved source names one |
| Automotive sensors (O2, MAP, MAF, TPS, CKP, CMP, coolant temperature, oil pressure) | **open** — `Sensors_And_Electronics` still holds 6 ECU assets and no sensor |
| Dashboard instrument clusters, warning indicators, UI icons | **open** — no 2D/UI category exists yet; Openverse is the probed source |
| Textures and PBR materials | **open** — ambientCG is counted (2,062 materials) but its zip bundles are not acquired |
| Mechanically verified exploded assembly | unchanged — still a computed visualisation |

## 8. Commits and CI

| Item | Value |
| --- | --- |
| Acquisition pipeline, packer, new source, taxonomy, probes | `2e82e55`, `b44cdba`, `d33548b`, `25fdac2`, `f7feb86` |
| Probe inventory refreshed by the probe workflow | `20503fb` |
| Acquired assets (bot) | `bef5256` |
| Validate workflow on the pipeline commit | run `50276386851` on `4c637a6` — **success** (builder scripts, reproducibility, test suite including the new glTF-to-GLB tests) |
| Acquire workflow | run `50276386958` on `4c637a6` — **success** |

The validate workflow is triggered again by this report's commit, which is the
first validate run on a tree that contains the 11 new assets; its result is
recorded on that commit's Actions page.
