# Licence Classification Report — Phase 4

Generated: 2026-12-23T00:36:48Z

## Licence classes

| Licence class | All assets | Phase 4 new |
| --- | ---: | ---: |
| Commercially permitted | 879 | 526 |
| Non-commercial only | 68 | 0 |
| Restricted (blocked/deferred, no asset counted) | 0 records | 0 records |
| Unknown/unverified | 55 | 37 |

Publicly downloadable never means automatically commercially permitted: the recorded licence evidence decides. Unknown licensing is never assumed commercial; unknown assets stay in UNKNOWN_OR_UNVERIFIED with null commercial/redistribution flags.

## Phase 4 source licence evidence

- pedrosoandre/carros: README states every model has a commercial-use licence; LICENSE-3D-MODELS.md records CC BY 4.0 and CC BY-SA 4.0 files and lists the ShareAlike car files; cars.json carries the per-model credit. Acquired records by recorded licence: CC-BY-4.0: 521, CC-BY-SA-4.0: 4. README/LICENSE-3D-MODELS.md/CREDITS.md and cars.json credit fields are preserved with every record. Attribution is required; ShareAlike models keep the ShareAlike obligation noted.
- vevalabs/openx-assets: MPL-2.0 unless otherwise noted; portions of 3D assets derived from CC BY 4.0; README.adoc, REUSE.toml, LICENSES/MPL-2.0.txt and LICENSES/CC-BY-4.0.txt are recorded evidence.
- coopercodes/bmwGLB: Creative Commons Attribution (CC BY 4.0), per README and Sketchfab source.
- Sketchfab original downloads remain blocked by authentication; their public metadata is not counted as acquired permission.

## Phase 4 licence names

| Licence | Phase 4 assets |
| --- | ---: |
| CC-BY-4.0 | 522 |
| CC-BY-SA-4.0 | 4 |
| UNKNOWN | 37 |

## Source attribution preserved

Every Phase 4 record keeps source URL, original filename, repository/archive or release entry, download timestamp, SHA-256, conversion status, author, source/credit line and licence evidence. Per-model credits are retained in the manifest and Phase 3/4 licence registries.
pedrosoandre/carros records also state the modification notice required by CC BY 4.0: the library files were processed with gltf-transform (weld, simplify, prune, meshopt) and are not byte-identical to the Sketchfab originals.

## CI verification

- CI status: `pending`; run: not provided; commit: `00949fcdb9d968657f60deb2f229864670a6e8ca`; release: https://github.com/elikhademi68-sketch/Global-Automotive-3D-Assets/releases/tag/global-vehicle-glb-v4

## CI verification

- CI status: `passed`; run: https://github.com/elikhademi68-sketch/Global-Automotive-3D-Assets/actions/runs/51209659716; commit: `00949fcdb9d968657f60deb2f229864670a6e8ca`; release: https://github.com/elikhademi68-sketch/Global-Automotive-3D-Assets/releases/tag/global-vehicle-glb-v4
- Headless-browser rendering test status: passed (viewer and garage loaded and rendered a real Phase 4 release GLB in Chromium).
