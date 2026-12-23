# Licence Classification Report — Phase 5

Generated: 2026-12-23T14:09:46Z

## Licence classes

| Licence class | All assets | Phase 5 new |
| --- | ---: | ---: |
| Commercially permitted | 882 | 3 |
| Non-commercial only | 68 | 0 |
| Restricted (blocked/deferred, no asset counted) | 0 records | 0 records |
| Unknown/unverified | 74 | 19 |

Publicly downloadable never means automatically commercially permitted: the recorded licence evidence decides. Unknown licensing is never assumed commercial; unknown assets stay in UNKNOWN_OR_UNVERIFIED with null commercial/redistribution flags.

## Phase 5 source licence evidence

- pedrosoandre/carros: README states every model has a commercial-use licence; LICENSE-3D-MODELS.md records CC BY 4.0 and CC BY-SA 4.0 files and lists the ShareAlike car files; cars.json carries the per-model credit. Records already acquired keep their licence. README/LICENSE-3D-MODELS.md/CREDITS.md and cars.json credit fields are preserved with every record.
- vevalabs/openx-assets: MPL-2.0 unless otherwise noted; portions of 3D assets derived from CC BY 4.0; README.adoc, REUSE.toml, LICENSES/MPL-2.0.txt and LICENSES/CC-BY-4.0.txt are recorded evidence.
- coopercodes/bmwGLB: Creative Commons Attribution (CC BY 4.0), per README and Sketchfab source.
- KhronosGroup/glTF-Sample-Assets: each model's own README.md licence is read in this run and recorded on each generic sample record (CC0, CC BY 4.0, CC BY-SA 4.0, Apache-2.0 or MIT when stated; otherwise UNKNOWN). They are generic samples, never real production vehicles.
- Sketchfab original downloads remain blocked by authentication; their public metadata is not counted as acquired permission.

## Phase 5 licence names

| Licence | Phase 5 assets |
| --- | ---: |
| CC-BY-4.0 | 2 |
| MIT | 1 |
| UNKNOWN | 19 |

## Source attribution and modification notices preserved

Every Phase 5 record keeps source URL, original filename, repository/archive or release entry, download timestamp, SHA-256, conversion status, author, source/credit line and licence evidence; per-model credits stay in the manifest and licence registry.
pedrosoandre/carros records also state the modification notice required by CC BY 4.0: the library files were processed with gltf-transform (weld, simplify, prune, meshopt) and are not byte-identical to the Sketchfab originals.
KhronosGroup/glTF-Sample-Assets records keep the model folder README the licence was read from and state that the samples are generic, not real production vehicles.

## CI verification

- CI status: `pending`; run: not provided; commit: `21b9fcde2a5d298d8a675e96b9f9271bf0d8a8d7`; release: https://github.com/elikhademi68-sketch/Global-Automotive-3D-Assets/releases/tag/global-vehicle-glb-v5
- Headless-browser rendering test status: passed (viewer and garage loaded and rendered a real Phase 5 release GLB in Chromium).

## CI verification

- CI status: `passed`; run: https://github.com/elikhademi68-sketch/Global-Automotive-3D-Assets/actions/runs/51352006700; commit: `21b9fcde2a5d298d8a675e96b9f9271bf0d8a8d7`; release: https://github.com/elikhademi68-sketch/Global-Automotive-3D-Assets/releases/tag/global-vehicle-glb-v5
- Headless-browser rendering test status: passed (viewer and garage loaded and rendered a real Phase 5 release GLB in Chromium).
