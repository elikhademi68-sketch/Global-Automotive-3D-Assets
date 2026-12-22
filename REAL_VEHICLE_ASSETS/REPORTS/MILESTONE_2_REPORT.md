# Milestone 2 — Real Vehicle GLB Acquisition & GitHub Integration

Generated: 2026-12-22T09:16:02Z · evidence date: 2026-12-22

This report is generated from the committed manifest and the files in the repository. A model is **Complete Vehicle Model** only when its downloaded bytes passed SHA-256 verification, parsed as a valid GLB with usable geometry, and have a plausible car bounding box. **X-Ray Ready** is still **not claimed**: the internal parts were not separated in this milestone.

## 1. Sources checked

- Acquisition catalogue checked: **1** (`cadusr/obd-car-models`).
- Upstream catalogue entries: **176**.
- Entries with a licence in the selected CC BY / CC BY-SA / CC0 set: **111**.
- Sketchfab model pages checked through the public API: **111**.
- Milestone 1 registry sources already reviewed: **23** (see `07_TOOLS_AND_CONVERSION/Real_Vehicles/data/source_discovery.json`).

## 2. Real vehicles discovered

- Eligible real-brand vehicle candidates: **111**.
- Valid real vehicle GLBs now in the collection: **111**.
- Complete vehicle models: **56**.
- Partial vehicle models: **55**.

## 3. GLB files actually downloaded

- GLB files acquired and validated: **111**.
- Newly downloaded in the last run: **111**; skipped because already present: **0**.
- Total acquired bytes: **172192440** (164.22 MiB).

## 4. Converted files

- glTF bundles converted to GLB: **0**. All other selected source files were already GLB.

## 5. Valid files

- GLBs passing container, SHA-256 and geometry validation: **111**.

## 6. Complete vehicle models

- Complete (A) models: **56** (>= 1000 triangles and a plausible car bounding box).

## 7. Partial vehicle models

- Partial (B) models: **55**; they are stored under `PARTIAL_VEHICLE_MODELS/` and are never counted as Complete.

## 8. Rejected files

- Rejected (C) files/entries: **65** (licence not selected, download failure, checksum/size mismatch or invalid GLB).

## 9. Duplicate files

- Duplicate GLBs quarantined from the collection: **0** (same SHA-256 or same make/model coverage).

## 10. Added volume

- Inline repository files: **32**; Release-only assets: **79**.
- Bytes committed inline: **47157592** (44.97 MiB).
- Total acquired (inline + Release assets): **172192440** (164.22 MiB).

## 11. Coverage by brand

| Brand | Valid GLBs | Complete | Partial |
| --- | ---: | ---: | ---: |
| Aston Martin | 3 | 2 | 1 |
| Audi | 3 | 1 | 2 |
| BMW | 4 | 2 | 2 |
| Bentley | 1 | 0 | 1 |
| Chevrolet | 14 | 7 | 7 |
| Citroën | 1 | 1 | 0 |
| Fiat | 11 | 9 | 2 |
| Ford | 10 | 6 | 4 |
| GWM | 3 | 2 | 1 |
| Honda | 2 | 1 | 1 |
| Hyundai | 4 | 1 | 3 |
| Jeep | 2 | 2 | 0 |
| Kia | 6 | 1 | 5 |
| Land Rover | 3 | 0 | 3 |
| Mercedes-Benz | 3 | 1 | 2 |
| Mitsubishi | 5 | 3 | 2 |
| Nissan | 4 | 1 | 3 |
| Peugeot | 7 | 2 | 5 |
| Porsche | 1 | 0 | 1 |
| Renault | 7 | 2 | 5 |
| Volkswagen | 12 | 7 | 5 |
| Volvo | 5 | 5 | 0 |

## 12. Coverage by country and category

| Country | Valid GLBs |
| --- | ---: |
| China | 3 |
| France | 15 |
| Germany | 23 |
| Italy | 11 |
| Japan | 11 |
| South Korea | 10 |
| Sweden | 5 |
| United Kingdom | 7 |
| United States | 26 |

| Category | Valid GLBs |
| --- | ---: |
| Classic car | 13 |
| Commercial vehicle | 11 |
| Electric / Hybrid | 3 |
| Hatchback | 21 |
| Heavy vehicle | 1 |
| Iran-market imported vehicle | 14 |
| SUV / Off-road | 26 |
| Sedan / Coupe | 16 |
| Sports car | 6 |

## 13. Viewer and Garage connection

- Stable index written for both pages: `REAL_VEHICLE_ASSETS/MANIFESTS/real_vehicle_index.json`.
- Viewer page: `viewer/index.html` reads the index and uses the Release `asset_url` when a GLB is not in the git tree.
- Garage page: `garage/index.html` reads the same index and per-vehicle garage detail records; real models are listed with 0 supported customizations until their separable mesh roles are verified.
- Integration status: **index_written_for_viewer_and_garage**.

## 14. CI status

- CI status: **passed**.
- Registry validation: **passed** (8373/8373 checks, 0 errors).

## 15. Real download sources

The full per-file list is in [`REPORTS/downloaded_sources.md`](downloaded_sources.md); the machine-readable source and licence details are in [`MANIFESTS/real_vehicle_manifest.json`](../MANIFESTS/real_vehicle_manifest.json).

Upstream catalogue: https://raw.githubusercontent.com/cadusr/obd-car-models/main/catalog.json

## Honest limits

- No model is marked X-Ray Ready: interior, engine, gearbox and other internal parts are not separated yet.
- Complete means full-car geometry was validated; it is not an OEM manufacturing-data verification.
- CC BY / CC BY-SA models require attribution and share-alike as stated in each record; CC0 models do not.
- Release-only models are stored as GitHub Release assets; the inline subset is also committed under `REAL_VEHICLE_ASSETS/`.
