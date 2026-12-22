# Milestone 2 — Real Vehicle GLB Acquisition & GitHub Integration

Generated: 2026-12-22T09:22:44Z · evidence date: 2026-12-22

This report is generated from the committed manifest and the files in the repository. A model is **Complete Vehicle Model** only when its downloaded bytes passed SHA-256 verification, parsed as a valid GLB with usable geometry, and have a plausible car bounding box. **X-Ray Ready** is still **not claimed**: the internal parts were not separated in this milestone.

## 1. Sources checked

- Acquisition catalogue checked: **1** (`cadusr/obd-car-models`).
- Upstream catalogue entries: **176**.
- Entries with a licence in the selected redistributable CC set: **175** (CC BY, CC BY-SA, CC0, CC BY-NC, CC BY-NC-SA).
- Sketchfab model pages checked through the public API: **175**.
- Milestone 1 registry sources already reviewed: **23** (see `07_TOOLS_AND_CONVERSION/Real_Vehicles/data/source_discovery.json`).

## 2. Real vehicles discovered

- Eligible real-brand vehicle candidates: **175**.
- Valid real vehicle GLBs now in the collection: **175**.
- Complete vehicle models: **102**.
- Partial vehicle models: **73**.

## 3. GLB files actually downloaded

- GLB files acquired and validated: **175**.
- Newly downloaded in the last run: **64**; skipped because already present: **111**.
- Total acquired bytes: **285138792** (271.93 MiB).

## 4. Converted files

- glTF bundles converted to GLB: **0**. All other selected source files were already GLB.

## 5. Valid files

- GLBs passing container, SHA-256 and geometry validation: **175**.

## 6. Complete vehicle models

- Complete (A) models: **102** (>= 1000 triangles and a plausible car bounding box).

## 7. Partial vehicle models

- Partial (B) models: **73**; they are stored under `PARTIAL_VEHICLE_MODELS/` and are never counted as Complete.

## 8. Rejected files

- Rejected (C) files/entries: **1** (licence not selected, download failure, checksum/size mismatch or invalid GLB).

## 9. Duplicate files

- Duplicate GLBs quarantined from the collection: **0** (same SHA-256 or same make/model coverage).

## 10. Added volume

- Inline repository files: **32**; Release-only assets: **143**.
- Bytes committed inline: **47157592** (44.97 MiB).
- Total acquired (inline + Release assets): **285138792** (271.93 MiB).

## 11. Coverage by brand

| Brand | Valid GLBs | Complete | Partial |
| --- | ---: | ---: | ---: |
| Aston Martin | 5 | 4 | 1 |
| Audi | 10 | 8 | 2 |
| BMW | 11 | 9 | 2 |
| BYD | 5 | 3 | 2 |
| Bentley | 3 | 1 | 2 |
| Chevrolet | 18 | 8 | 10 |
| Citroën | 1 | 1 | 0 |
| Fiat | 11 | 9 | 2 |
| Ford | 13 | 8 | 5 |
| GWM | 3 | 2 | 1 |
| Honda | 2 | 1 | 1 |
| Hyundai | 8 | 4 | 4 |
| Jeep | 2 | 2 | 0 |
| Kia | 10 | 2 | 8 |
| Land Rover | 5 | 2 | 3 |
| Mercedes-Benz | 6 | 4 | 2 |
| Mitsubishi | 7 | 5 | 2 |
| Nissan | 10 | 4 | 6 |
| Peugeot | 8 | 2 | 6 |
| Porsche | 5 | 4 | 1 |
| Renault | 9 | 4 | 5 |
| Volkswagen | 18 | 10 | 8 |
| Volvo | 5 | 5 | 0 |

## 12. Coverage by country and category

| Country | Valid GLBs |
| --- | ---: |
| China | 8 |
| France | 18 |
| Germany | 50 |
| Italy | 11 |
| Japan | 19 |
| South Korea | 18 |
| Sweden | 5 |
| United Kingdom | 13 |
| United States | 33 |

| Category | Valid GLBs |
| --- | ---: |
| Classic car | 15 |
| Commercial vehicle | 12 |
| Electric / Hybrid | 11 |
| Hatchback | 30 |
| Heavy vehicle | 1 |
| Iran-market imported vehicle | 17 |
| SUV / Off-road | 48 |
| Sedan / Coupe | 25 |
| Sports car | 16 |

| Licence | Valid GLBs |
| --- | ---: |
| CC-BY-4.0 | 110 |
| CC-BY-NC-4.0 | 13 |
| CC-BY-NC-SA-4.0 | 51 |
| CC-BY-SA-4.0 | 1 |

## 13. Viewer and Garage connection

- Stable index written for both pages: `REAL_VEHICLE_ASSETS/MANIFESTS/real_vehicle_index.json`.
- Viewer page: `viewer/index.html` reads the index and uses the Release `asset_url` when a GLB is not in the git tree.
- Garage page: `garage/index.html` reads the same index and per-vehicle garage detail records; real models are listed with 0 supported customizations until their separable mesh roles are verified.
- Integration status: **index_written_for_viewer_and_garage**.

## 14. CI status

- CI status: **passed**.
- Registry validation: **passed** (13178/13178 checks, 0 errors).

## 15. Real download sources

The full per-file list is in [`REPORTS/downloaded_sources.md`](downloaded_sources.md); the machine-readable source and licence details are in [`MANIFESTS/real_vehicle_manifest.json`](../MANIFESTS/real_vehicle_manifest.json).

Upstream catalogue: https://raw.githubusercontent.com/cadusr/obd-car-models/main/catalog.json

## Honest limits

- No model is marked X-Ray Ready: interior, engine, gearbox and other internal parts are not separated yet.
- Complete means full-car geometry was validated; it is not an OEM manufacturing-data verification.
- CC BY / CC BY-SA / CC BY-NC models require attribution; CC BY-SA / CC BY-NC-SA keep share-alike and CC BY-NC / CC BY-NC-SA are non-commercial only as stated in each record; CC0 models do not require attribution.
- Release-only models are stored as GitHub Release assets; the inline subset is also committed under `REAL_VEHICLE_ASSETS/`.
