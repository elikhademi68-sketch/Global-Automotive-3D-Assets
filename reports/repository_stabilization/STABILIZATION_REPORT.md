# Repository stabilization report

Scope: resolve the remaining CI failures after the Phase 6.1 garage fitment test
blocker was cleared, without adding features and without weakening tests.

Every statement below comes from a completed GitHub Actions job log or from a
committed file. No claim is inferred from a workflow merely starting.

## Authoritative state

| Item | Value |
| --- | --- |
| `origin/main` when the stabilization started | `ba95428` (Phase 6.2 master report) |
| Validate run / job inspected on `ba95428` | run `50288974766`, job `155114879696`: 251 tests, 6 failures |
| Validate run on `4fc8b1c` | run `50316083131`, job `155206405264`: **254 tests, OK** (54 s) |
| Validate run on `bd52116` | run `50321693804`, job `155225950112`: **254 tests, OK** (1 m 11 s) |
| Collect run on `c6c644e` | job `155210943946`: **passed** (5 m 35 s), shared tests included |
| Generated data committed by the `4fc8b1c` run | `5970a5c` `chore: regenerate asset index, catalog and vehicle records` |
| Generated data committed by the `bd52116` run | `078d648` (garage validation record) and `b9c2011` (regenerate index, catalog and vehicle records) |
| Latest `origin/main` at the time of this report | `b9c2011` |

Concurrent workstreams (Garage Phase 6.2, Vehicle Collection, Audio, Phase 5.4,
OBD diagnostics prep) were treated separately; their commits were preserved and
every commit made here names only its own files.

## The six failures and their root causes

| # | Test | Failure seen | Root cause | Classification | Fix |
| --- | --- | --- | --- | --- | --- |
| 1 | `test_garage_fitment.GarageFitmentTest.test_the_app_uses_the_fitment_and_the_real_assets` (the Phase 6.1 blocker) | `assertIn("GARAGE-ROOM-BASE-V1", source)` | Obsolete expectation: the app reads `room.room_id` from `data/garage/index.json` and never contains the room id literal | D - obsolete test expectation | `3cc350e`: check behaviour markers instead (`room.room_id`, `loadPlacements`, `buildComponents`, `applyCustomization`, `saveBuild`, `renderRoomInfo`) |
| 2 | `test_garage_phase6_2.GaragePhase62Test.test_the_obd_and_dyno_integration_points_are_declared` | `no equipment carries the OBD interface point` | Real bug: the generated library stores placeholders as `electrical` / `mechanical` / `tuning` while `FUNCTIONS` was keyed `electrical_diagnostics` / `workbenches_and_tools` / `dyno_and_tuning`, so placeholders fell back to the `furniture` template and lost `obd_interface` and `vehicle_positioning` | A - genuine regression | `aaa6745`: explicit aliases map both names to the same behaviour; the viewer reads `equipment_functions.json` |
| 3 | `test_audio_phase11.AudioManifestTest.test_label_integrity` | `None not found in {'content_not_screened', 'audio_content_screened'} : ia_aporee-71363-83256` | The Audio QA step never completed: `audio_qa.py` `move_to_quarantine()` moved a shared source folder and then wrote `metadata.json` into a directory that no longer existed (job `155111274602`: `FileNotFoundError: .../quarantine/automotive_relevance_unverified/legacy_aud-fs-614695-.../metadata.json`) | A - genuine bug | `9e8224b`: legacy library files are screened but never moved and shared folders are guarded; QA run committed `8ee7eb1` with the screened manifest and all reports |
| 4 | `test_audio_phase11.AudioManifestTest.test_reports_exist` | `AUDIO_CONTENT_VERIFICATION.md` missing | Same root cause: the QA step crashed before `write_reports()` | A - genuine bug | Same as #3 (`8ee7eb1` commits `AUDIO_CONTENT_VERIFICATION.md`, `QUARANTINE_REPORT.md`, `LABEL_INTEGRITY_REPORT.md`, `AUDIO_DATASET_REPORT.md`, `AUDIO_QUALITY_REPORT.md` and the screened `MANIFEST.json`) |
| 5 | `test_vehicle_collection.VehicleCollectionTest.test_every_collection_vehicle_has_a_metadata_file_and_a_consistent_availability` | `volkswagen-passat-b8: 3d/ is missing` | Real data inconsistency: `13e5522` deleted the mudkip GLB (a plush toy matched as a Volkswagen Passat B8) and cleared it in `data/collection/ledger.json`, but the derived `data/collection/index.json`, `assets/vehicles/index.json` and the per-vehicle `metadata.json` still recorded the GLB; git does not track the now empty `3d/` directory | A - genuine data inconsistency | `d868176`: the Validate workflow regenerates the collection index, metadata and counts from the stored assets and the ledger before the tests and before `validate_repo.py --write`, stages `assets/vehicles`, and re-runs the rebuild on the tree kept after a race merge |
| 6 | `test_vehicle_collection.VehicleCollectionTest.test_every_glb_exists_parses_and_is_a_complete_vehicle` | `volkswagen-passat-b8: GLB is missing` | Same root cause as #5 | A - genuine data inconsistency | Same as #5 (`d868176`) |
| 7 | `test_acquisition_engine.AcquisitionEngineTest.test_the_phase5_4_sources_are_recorded_in_the_ledger` | `17 != 18` | The ledger counted 17 GitHub downloads (correct after the mudkip GLB was dropped), while the index still listed 18 vehicles with a `github_discovered_vehicles` GLB because of the same stale Passat entry | A - genuine data inconsistency | Same as #5 (`d868176`): the rebuilt index drops the missing GLB, so the ledger count and the index agree |

No test was deleted or loosened by this work. `252d3ba` adds a guard so a GLB
whose source name is not a vehicle (the Mudkip plushie) cannot be recorded as a
complete vehicle again. `d5e92ca` (Audio workstream) adds two skips for a tree
where the QA screen has not run; the QA run then committed the screened
manifest, so on a QA-screened tree those checks run as before.

## Changed files and commits

| Commit | Files | Purpose |
| --- | --- | --- |
| `d868176` | `.github/workflows/validate.yml` | Regenerate the collection index/metadata/counts before the tests, stage `assets/vehicles`, re-run the rebuild after a race merge |
| `c6c644e` | `07_TOOLS_AND_CONVERSION/Collection/collect_vehicles.py`, `assets/vehicles/Europe/Volkswagen/Passat/B8/metadata.json` | `metadata_for_write()` keeps hand-curated fields (`rejected_glb_model`, `missing_3d_asset`, `glb_rejection`) when the metadata is regenerated; restores the Passat rejection record |
| `3d81bd4` | `reports/repository_stabilization/STABILIZATION_REPORT.md` | This report |
| `3cc350e` | `tests/test_garage_fitment.py`, `.github/workflows/validate.yml`, `07_TOOLS_AND_CONVERSION/Garage/report_missing_assets.py` | Behaviour-based Phase 6.0 markers and the missing-assets report step |
| `aaa6745` | `07_TOOLS_AND_CONVERSION/Garage/build_equipment_functions.py`, `garage/index.html` | Placeholder function aliases; the viewer reads the function specs |
| `9e8224b` | `OBD_AUTOMOTIVE_AUDIO/tools/audio_qa.py` | Quarantine move guard for legacy library files and shared folders |
| `8ee7eb1` | `OBD_AUTOMOTIVE_AUDIO/**` | Audio QA screen, quarantine and reports committed by the QA workflow |
| `252d3ba` | `07_TOOLS_AND_CONVERSION/Collection/collect_vehicles.py` | Reject a GLB whose source name is not a vehicle |
| `58d9dc0` | `assets/vehicles/Europe/Volkswagen/Passat/B8/metadata.json` | Record the rejected Mudkip GLB and set the vehicle to images-only |

No generated GLB was created to satisfy a test and no fake metadata was added:
the only asset change is the removal of the mudkip GLB that `13e5522` already
made, and the data files are regenerated from the stored files and the ledger.
`data/garage/equipment_functions.json`, `data/garage/fitment/specifications.json`,
`data/garage/fitment/evidence/index.json` and `reports/phase6_2/*.md` are now
committed, produced by the Phase 6.2 builders from the stored data.

## Verification

| Check | Result |
| --- | --- |
| `validate` on `8605abb` (job `155125741908`) | 251 tests, 5 failures: collection x2, audio x2, acquisition ledger |
| `audio-qa` on `8605abb` (job `155125741808`) | passed, 1 m 05 s; committed `8ee7eb1` |
| `collect` on `4fc8b1c` (job `155207047744`) | 254 tests, 1 failure: acquired equipment metadata without `professional_category` (its checkout predates `5970a5c`) |
| `validate` on `4fc8b1c` (run `50316083131`, job `155206405264`) | **254 tests, OK** in 54 s; committed `5970a5c` |
| `collect` on `c6c644e` (job `155210943946`) | **passed** in 5 m 35 s; shared test suite included |
| `validate` on `bd52116` (run `50321693804`, job `155225950112`) | **254 tests, OK** in 1 m 11 s; committed `078d648` and `b9c2011` |

The `bd52116` log shows every garage test (Phase 6.0 `test_garage_module`,
Phase 6.1 `test_garage_fitment`, `test_garage_bounds`, Phase 6.2
`test_garage_phase6_2`), every `test_vehicle_collection` test, the acquisition
ledger test, the audio Phase 1.1 and 1.2 tests and the quality audits as `ok`,
with no failure and no unexpected skip.

## Concurrency

All writer workflows share the repository-wide concurrency group `repo-writer`
with `cancel-in-progress: false`. GitHub keeps one pending run per group, so a
queued run is cancelled when another run enters the group; a cancelled validate
run (for example run `50294390786`, 1 s) proves nothing about the code. Only a
completed run on the exact commit is treated as evidence here.

A long-running `collect` job (run `50317902867` on `94f64a2`) held the group for
many minutes, which is why the validate run on `b9c2011` was still queued when
this report was written. The last completed `validate` run on `main` is the one
on `bd52116` above (`254 tests, OK`), which produced `b9c2011`; `validate` runs
again on every push to `main`, including the report-only commit that adds this
file.

## Remaining blockers

None known in the repository tests. One minor follow-up is recorded: the collect
regeneration in `c94ca0a` ran before the `metadata_for_write()` change was in
effect and dropped the hand-curated Passat fields (`rejected_glb_model`,
`missing_3d_asset`, `glb_rejection`). The generator now preserves them on every
regeneration (`c6c644e`); they only need to be re-added once to the Passat
`metadata.json` (the same text as `58d9dc0`). Tests do not depend on them.
