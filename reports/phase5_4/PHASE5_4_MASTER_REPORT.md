# Phase 5.4 master report — Autonomous Automotive Asset Acquisition Engine

Date: 2026-12-18
Repository: `elikhademi68-sketch/Global-Automotive-3D-Assets` (branch `main`)

Every number in this report comes from committed files
(`data/collection/ledger.json`, `data/collection/index.json`,
`data/collection/discovery.json`, `ASSET_INDEX.json`,
`reports/phase5_4/ACQUISITION_ENGINE_REPORT.md`), from GitHub's repository API, or
from a live check of the viewer against the committed tree. The generated
`reports/phase5_4/ACQUISITION_ENGINE_REPORT.md` is written by
`07_TOOLS_AND_CONVERSION/Collection/collect_vehicles.py`; this master report is
written by hand.

## 1. What the engine now does

The Phase 5.3 collector became an autonomous acquisition engine. One run
(`collect_vehicles.py --mode all`, on push to the collector / catalog / workflow, on
the daily `23 4 * * *` schedule and on `workflow_dispatch`) executes
DISCOVER → IDENTIFY → CLASSIFY → VERIFY → DOWNLOAD (or convert) → DEDUPLICATE →
ORGANISE → COMMIT → VALIDATE, with every step bounded:

- **Photographs (Wikimedia Commons API).** Each catalog vehicle is queried with its
  `commons_query`, then retried with a wider `brand model` query when a vehicle still
  lacks views. Logos, icons, emblems, drawings, sketches, renders and blueprints are
  rejected (`title_is_logo_or_drawing`), licences are checked against
  `allowed_image_licences` per file, files larger than 2 MiB or non-JPEG/PNG are
  rejected, SHA-256 duplicates are rejected, and each photograph's view is classified
  (`front`, `rear`, `side`, `three_quarter`, `interior`, otherwise `unclassified`);
  only `front`, `rear`, `side`, `interior`, `unclassified` existed in Phase 5.3 —
  `three_quarter` is new.
- **Complete-vehicle GLB models.** Four sources are searched: the repository's own
  complete vehicles (`repository_complete_vehicles`), Mint free 3D models GitHub
  Release assets (`mint_free_3d_models`), and the new public discovery sources
  `github_discovered_vehicles` (GitHub repository search for CC0 / CC-BY / CC-BY-SA
  repositories, tree listing, licence read from the GitHub API licence field, part
  names rejected, `car.json`/`vehicle.json` markers recognised, preview image stored
  when it matches the model, `gltf` candidates converted to GLB) and
  `huggingface_datasets` (Hugging Face datasets API, licence required from the
  dataset's `license:` tag, gated datasets skipped). The Sketchfab public API
  (`sketchfab_discovered`) is searched and its downloadable, licence-compatible
  models are recorded in the discovery cache; downloads require a Sketchfab token,
  so without `SKETCHFAB_TOKEN` they are listed, not fetched, and no login is bypassed.
- **Conversion.** `gltf_to_glb()` packs a `.gltf` with its buffers and external
  images into one GLB 2.0 file (single BIN chunk, bufferViews remapped for
  accessors, images, sparse accessors and extensions) and the result is verified by
  the same GLB parser as every other asset. No glTF candidate appeared in this
  run (converted from glTF: 0); the conversion is covered by unit tests.
- **Validation.** A GLB is stored only when it parses as a valid GLB 2.0 file, has
  at least one mesh and at least 1000 triangles (`MIN_TRIANGLES`); otherwise it is
  recorded under `rejections` as a rejected incomplete model.
- **Deduplication, caching, bounds.** SHA-256 deduplication across the whole
  collection; `data/collection/discovery.json` caches every scanned repository
  (with its `pushed_at`, tree SHA and processed candidate index), dataset (`sha`)
  and Sketchfab model so a source is not searched again while it is unchanged
  (7-day cache) and a partially processed repository resumes where it stopped;
  per-source file limits and byte budgets; parallel downloads in a bounded thread
  pool (`DISCOVER_WORKERS = 4`, at most 8 files per repository per batch); request
  sleeps and retries with backoff; a single source failure is logged under
  `errors` and the run continues.

## 2. Collection totals — verified

| Measure | Phase 5.3 (commit `7d26a44`) | Now (commit `7258fff`) | Change |
| --- | ---: | ---: | ---: |
| Manufacturers (brands) | 60 | 74 | +14 |
| Brands | 60 | 74 | +14 |
| Unique vehicle models | 784 | 809 | +25 |
| Vehicle generations | 784 | 809 | +25 |
| Vehicles in the collection | 784 | 809 | +25 |
| Vehicles from the curated global catalog | 75 | 87 | +12 |
| Photographs | 119 | 272 | +153 |
| Complete GLB models verified | 104 | 132 | +28 |
| Vehicles with images | 51 | 116 | +65 |
| Vehicles with a complete GLB | 104 | 132 | +28 |
| Vehicles with both photographs and GLB | 15 | 38 | +23 |
| Vehicles with neither | 644 | 599 | −45 |
| Rejected incomplete models | 0 | 9 | +9 |
| Image bytes | 30,019,246 | 68,515,117 | +38,495,871 |
| GLB bytes | 41,783,392 | 78,936,176 | +37,152,784 |

**New assets acquired during Phase 5.4 (measured against the Phase 5.3 master
report at `7d26a44`, committed in the tree):** 25 new vehicles, **153 new
photographs** (130 from Wikimedia Commons, 23 preview images stored with newly
acquired Mint and discovered models) and **28 new complete GLBs** (15 Mint free 3D
model release assets, 13 complete-vehicle GLBs discovered in GitHub repositories).
The last run (`50258954039`) added 90 photographs, 12 Mint release GLBs and 13
discovered GitHub GLBs (56,972,620 bytes), plus the 25 preview images that accompany
those models; the earlier batch `50229081025` added 40 photographs and 3 Mint
release GLBs.

The Phase 5.4 engine run acquired these 13 complete vehicles from GitHub
repositories (all CC0-1.0, each with its preview image):

| Vehicle id | Model | Source repository |
| --- | --- | --- |
| `zuujis-cc0-gh-free-game-assets-cars-bluehour` | Blue Hour | zuujis-cc0/free-game-assets-cars |
| `zuujis-cc0-gh-free-game-assets-cars-broadside` | Broadside | zuujis-cc0/free-game-assets-cars |
| `zuujis-cc0-gh-free-game-assets-cars-longnote` | Longnote | zuujis-cc0/free-game-assets-cars |
| `zuujis-cc0-gh-free-game-assets-cars-quickstep` | Quickstep | zuujis-cc0/free-game-assets-cars |
| `zuujis-cc0-gh-free-game-assets-cars-skipjack` | Skipjack | zuujis-cc0/free-game-assets-cars |
| `zuujis-cc0-gh-free-game-assets-cars-windshift` | Windshift | zuujis-cc0/free-game-assets-cars |
| `vuena-gh-free-game-assets-mega-starter-cc0-muscle-blue` | Muscle Blue | Vuena/free-game-assets-mega-starter-cc0 |
| `vuena-gh-free-game-assets-mega-starter-cc0-monster-orange` | Monster Orange | Vuena/free-game-assets-mega-starter-cc0 |
| `vuena-gh-free-game-assets-mega-starter-cc0-police-classic` | Police Classic | Vuena/free-game-assets-mega-starter-cc0 |
| `vuena-gh-free-game-assets-mega-starter-cc0-icecream-pink` | Icecream Pink | Vuena/free-game-assets-mega-starter-cc0 |
| `vuena-gh-free-game-assets-mega-starter-cc0-fire-red` | Fire Red | Vuena/free-game-assets-mega-starter-cc0 |
| `kayquer-gh-brazil-farm-low-poly-legacy-caminhao-boiadeiro` | Caminhao Boiadeiro | kayquer/brazil-farm-low-poly-legacy |
| `kayquer-gh-brazil-farm-low-poly-legacy-caminhao-canavieiro` | Caminhao Canavieiro | kayquer/brazil-farm-low-poly-legacy |

The 12 new catalog manufacturers added to the curated catalog (each with one real
generation): Acura (NSX NC1), Infiniti (Q50 V37), Isuzu (D-Max second generation),
Zeekr (001 first generation), Cadillac (Escalade fifth generation), RAM (1500 DT),
Shelby (GT500 S550), Pagani (Huayra first generation), Abarth (595 first
generation), Cupra (Formentor first generation), Opel (Astra L), Smart (Fortwo
C453). 7 of them (Acura, Isuzu, Zeekr, RAM, Shelby, Cupra, Smart) gained photographs
in the same run; the catalog vehicles still without a photograph are listed in
section 6.

By region: Asia 30, Europe 38, Middle East 5, North America 14, World 722.
By category: passenger_car 551, pickup 112, suv 69, van 50, sports_car 10,
crossover 9, supercar 5, hypercar 3.
By fuel: unknown 689, petrol 60, electric 45, hybrid 8, diesel 7.

## 3. Source and licensing audit

| Source | Tried (cumulative ledger counters) | Acquired | Bytes | Rejections / notes |
| --- | --- | ---: | ---: | --- |
| Wikimedia Commons (photographs) | 166 queries, 245 candidates | 234 | 67,252,426 | licence rejected 9, format rejected 0, not a photograph 0, duplicate 2, failed 0 |
| Repository complete vehicles (GLB) | 2,227 considered | 95 | 23,660,408 | already present 317, too large 6, rejected incomplete 0 |
| Mint free 3D models, GitHub Release (GLB) | 54 considered | 24 | 47,711,908 | failed 0, rejected incomplete 0 |
| GitHub repository search (GLB) | 8 queries, 9 repositories, 30 candidates | 13 | 7,563,860 | part rejected 273, not a vehicle 4, licence rejected 0, duplicate 8, rejected incomplete 9, converted from glTF 0, cached 0, failed 0 |
| Hugging Face datasets (GLB) | 4 queries, 4 datasets | 0 | 0 | licence tag missing on all 4 (licence rejected 4) |
| Sketchfab public API (records only) | 3 queries, 20 models recorded | 0 | 0 | 15 licence-compatible downloadable, 15 not downloaded (no token configured) |

- Every photograph in the collection carries its licence, licence URL, author,
  source page (Commons file page), query, MIME, bytes and SHA-256; images are only
  accepted when `LicenseShortName` is in the catalog's `allowed_image_licences`
  (CC0, Public domain, CC BY 2.0/3.0/4.0, CC BY-SA 2.0/3.0/4.0). Every stored
  photograph carries a licence inside that set (9 Commons candidates were rejected
  because their licence was outside it).
- Every GLB carries its licence, licence basis, source, source URL and source page,
  SHA-256, bytes, nodes, meshes and triangles. GLB licences are the source's own:
  repository complete vehicles keep their `metadata.json` licence (CC0-1.0 or
  CC-BY-4.0), Mint assets are CC0-1.0 dedications, GitHub-discovered models are
  CC0-1.0 repositories whose licence was read from the GitHub API (`licence_basis`
  names the SPDX licence reported), and Sketchfab labels are mapped only to
  CC0-1.0 / CC-BY-4.0 / CC-BY-SA-4.0 (CC Attribution-NonCommercial models are
  recorded as `licence_not_compatible`, never stored).
- No source requiring a login or payment was used: Wikimedia Commons, GitHub and
  Hugging Face were read through their public APIs (GitHub with the workflow token),
  Sketchfab through its public API with downloads left to a configured
  `SKETCHFAB_TOKEN` secret. GitHub API rate limits were respected by sequential
  search calls with sleeps, bounded queries (8) and a small per-repository batch.
- Provenance is kept per file (run id, date, source, source URL, source page,
  licence basis) and the discovery cache in `data/collection/discovery.json`
  records, per repository / dataset / Sketchfab model, the licence, the checked
  date and the outcome.

## 4. Repository storage

- GitHub reports the repository size as **518,859 KiB (≈ 507 MiB)**
  (`GET /repos/elikhademi68-sketch/Global-Automotive-3D-Assets`, field `size`) —
  under GitHub's 1 GB recommended size (it was 458,753 KiB / ≈ 448 MiB before
  Phase 5.4).
- The Phase 5.4 collection itself holds 272 photographs (68,515,117 bytes) and 132
  complete GLBs (78,936,176 bytes): 147,451,293 bytes (≈ 140.6 MiB), all stored as
  plain files in the repository tree under `assets/vehicles/` with their
  `metadata.json`. No Git LFS was used.
- `ASSET_INDEX.json` (the repository-wide index of the five asset roots 01–05, not
  the vehicle collection) is unchanged: 1,435 assets, 823 downloaded, 612 external
  storage, 692,448,032 downloaded asset bytes. The 612 Phase 5.2 release-asset
  complete vehicles remain `external_storage` and are not part of the collection.

## 5. Tests, CI and viewer verification

- `tests/test_acquisition_engine.py` (new) tests the engine rules: the ledger
  records the Phase 5.4 sources and their counters agree with the stored files;
  every stored image and GLB uses a known source and an allowed licence, and every
  discovered GLB carries a licence basis and source page; the discovery cache is
  well formed; the candidate rules accept vehicle paths and `car.json` markers and
  reject parts (`turbo`, `wheel`, …), bicycles and non-vehicle GLBs; preview
  matching; view classification including `three_quarter`; image logo/drawing
  rejection; licence maps only produce allowed licences; category/fuel derivation;
  and the `gltf_to_glb` conversion of an embedded and an external-resource glTF
  (valid GLB, bufferViews remapped, external image embedded).
- `tests/test_vehicle_collection.py` now accepts the `three_quarter` view.
- CI results: the `collect` workflow passed on `64ee0a8` (engine run, full suite
  green, bot commit `7258fff` produced) and the `validate` workflow passed on
  `64ee0a8`. Earlier in this phase `collect` and `validate` failed on `076b30a`
  only because the collection index did not carry the GLB licence basis / source
  page and the catalog coverage test expected 72 distinct catalog manufacturers
  instead of 69; both were fixed in `64ee0a8`. The validate run on the final
  report commit validates the tree that includes `7258fff`.
- Viewer live check at the data commit `7258fff80d4c3a9dd44c3a9058fdaca5b2ebbe0f`
  through
  `https://raw.githack.com/elikhademi68-sketch/Global-Automotive-3D-Assets/7258fff80d4c3a9dd44c3a9058fdaca5b2ebbe0f/viewer/index.html?tab=vehicles`:
  the page shows “809 of 809 vehicle(s) — photographs 272, complete GLB 132”, the
  brand select reads “All brands (74)”, `selectVehicleRecord('zuujis-cc0-gh-free-game-assets-cars-bluehour')`
  returns availability `images_and_glb` with the vehicle detail (Blue Hour, 1
  photograph, 24,355 triangles, CC0-1.0, complete GLB path and metadata path), and
  `loadVehicleGlb('kayquer-gh-brazil-farm-low-poly-legacy-caminhao-boiadeiro')`
  loads the discovered GLB (“loaded … (meshopt decoder active)”).

## 6. Remaining acquisition opportunities

- **Catalog vehicles still without photographs (9 of 87):**
  `abarth-595-first`, `cadillac-escalade-fifth`, `infiniti-q50-v37`,
  `lada-niva-legend`, `opel-astra-l`, `pagani-huayra-first`, `perodua-axia`,
  `peugeot-206`, `saipa-pride`. Their Commons queries returned no file inside the
  allowed licence set in this run; the daily run retries them automatically.
- **Catalog vehicles with a complete GLB: 0 of 87.** No discovered GLB matched a
  curated catalog identity yet; the discovery sources hold model repositories, not
  licensed scans of the catalog's production cars.
- **Sketchfab:** 20 models recorded, 15 licence-compatible and downloadable, 3 of
  those under the 16 MiB size cap — Pony Cartoon (`885d9f60b3a9429bb4077cfac5653cf9`,
  CC-BY-4.0, 9,075,904 bytes), LCT 3000 '95 (`663a0953c038434a918cb85725c88ffa`,
  CC-BY-4.0, 11,483,568 bytes) and Shvan '92 (`09d718c9cf72401b8534d265a06a803f`,
  CC-BY-4.0, 12,569,044 bytes). They are not downloaded because Sketchfab downloads
  need an account token: adding a `SKETCHFAB_TOKEN` repository secret lets the
  engine fetch them on the next run (nothing is bypassed without it). The other 12
  licence-compatible models are over the 16 MiB limit (24–118 MiB).
- **Hugging Face:** 4 datasets were searched and all 4 had no licence tag
  (`Grandmasterhaile/Text-to-3D-Vehicles`, `Waiders/gtav-vehicles-3d`,
  `model-ai/korean-vehicles-3d-v0.1` with `other`, `tubecam00001/aurum-3d-cars` —
  the last holds 19 GLB car models but declares no licence). They stay recorded as
  `rejected_licence` and are skipped until a licence is declared.
- **GitHub discovery:** 9 incomplete models were rejected under the 1000-triangle
  rule (`kayquer/kit-cidade-lowpoly`: carro 464, carro_eletrico 488, taxi 520,
  caminhao_lixo 616, onibus 616, ambulancia 624, caminhao 676, caminhao_pipa 856
  triangles; `kayquer/brazil-farm-low-poly-legacy`: carro_de_boi 996 triangles).
  `kayquer/car-parts-low-poly-3d-models` and
  `kayquer/car-wheels-tires-low-poly-3d-models` contributed only part-named GLBs
  (273 rejected as parts), and `Vuena/free-low-poly-toy-cars-cc0` has no
  vehicle-named path or marker (its models duplicate the mega-starter assets
  already stored). `kayquer/rally-cars-low-poly-3d-models` (89 cars already
  present in the collection as repository copies) and `kayquer/kit-cidade-lowpoly`
  are cached as `partial`, so the next run resumes from the next candidate.
- **Vehicles with neither image nor GLB: 599 of 809** — mostly the 617 Mint
  originals that carry identity records only (24 now have their GLB), the 95
  repository copies without a photograph, and the 9 catalog vehicles above.
- **Mint release assets:** 54 considered, 24 downloaded; the other candidates were
  already in the collection, so no pending mint release download is known.
- The daily `23 4 * * *` schedule and `workflow_dispatch` continue the bounded
  acquisition automatically without any manual download.

## 7. Commits of Phase 5.4

| Commit | What it did |
| --- | --- |
| `492559a` | Phase 5.4 acquisition engine: GitHub repository search, Hugging Face datasets and Sketchfab discovery, glTF to GLB conversion, labelled views, image rejection, discovery cache, 12 new manufacturers and 12 new catalog vehicles |
| `076b30a` | merge of the concurrent Phase 5.3 collect batch |
| `64ee0a8` | carry the GLB licence basis and source page in the collection index; fix the catalog coverage test |
| `7258fff` | bot: collect complete vehicles, photographs and GLBs — the verified data state of this report (90 photographs, 12 Mint GLBs, 13 discovered GLBs in run `50258954039`) |
| (this report) | Phase 5.4 master report |

- **Exact verified data commit:** `7258fff80d4c3a9dd44c3a9058fdaca5b2ebbe0f`
- **Master report commit:** `931379223f15ec3b18206a311bf9b2e84aa863dc` (the commit
  that added this file). A follow-up `docs:` commit records that SHA here and is
  the repository head; `git log -1 -- reports/phase5_4/PHASE5_4_MASTER_REPORT.md`
  names the head commit that last touched this file.
