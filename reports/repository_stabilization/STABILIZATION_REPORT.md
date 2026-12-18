# Repository stabilization report

Scope: resolve the remaining CI failures after the Phase 6.1 garage fitment test
blocker was cleared, without adding features and without weakening tests.

This report is written from the GitHub Actions logs and the committed files of
the repository. No claim below is inferred from a workflow merely starting.

## Authoritative state at the start of the stabilization

| Item | Value |
| --- | --- |
| `origin/main` when the stabilization started | `ba95428` (Phase 6.2 master report) |
| Validate run / job inspected on `ba95428` | run `50288974766`, job `155114879696` |
| Result | 251 tests, 6 failures |
| Latest `main` after the concurrent workstreams landed | `17301f0` |
| Validate run on `17301f0` | run `50294390786`, cancelled while pending (see "Concurrency") |
| Audio QA run on `8605abb` | run `50292452733`, job `155125741808`, success |

The working tree was kept clean between steps; every commit below names only
its own files. Concurrent workstreams (Garage Phase 6.2, Vehicle Collection,
Audio, Phase 5.4) were treated separately and their commits were preserved.

## The six failures and their root causes

| # | Test | Failure seen | Root cause | Classification | Fix |
| --- | --- | --- | --- | --- | --- |
| 1 | `test_garage_fitment.GarageFitmentTest.test_the_app_uses_the_fitment_and_the_real_assets` | `assertIn("GARAGE-ROOM-BASE-V1", source)` (the Phase 6.0 marker inside the Phase 6.1 test) | Obsolete expectation: the app reads `room.room_id` from `data/garage/index.json` and never contains the room id literal | D - obsolete test expectation | `3cc350e`: check behaviour markers instead (`room.room_id`, `loadPlacements`, `buildComponents`, `applyCustomization`, `saveBuild`, `renderRoomInfo`) |
| 2 | `test_garage_phase6_2.GaragePhase62Test.test_the_obd_and_dyno_integration_points_are_declared` | `no equipment carries the OBD interface point` | Real bug: the generated library stores placeholders as `electrical` / `mechanical` / `tuning` while `FUNCTIONS` was keyed `electrical_diagnostics` / `workbenches_and_tools` / `dyno_and_tuning`, so placeholders silently fell back to the `furniture` template and lost `obd_interface` and `vehicle_positioning` | A - genuine regression | `aaa6745`: explicit aliases map both names to the same behaviour; the viewer reads `equipment_functions.json` |
| 3 | `test_audio_phase11.AudioManifestTest.test_label_integrity` | `None not found in {'content_not_screened', 'audio_content_screened'} : ia_aporee-71363-83256` | The Audio QA step never completed: `audio_qa.py` `move_to_quarantine()` moved a shared source folder and then wrote `metadata.json` into a directory that no longer existed (job `155111274602`, `FileNotFoundError: .../quarantine/automotive_relevance_unverified/legacy_aud-fs-614695-.../metadata.json`) | A - genuine bug | `9e8224b`: legacy library files are screened but never moved, shared folders are guarded; QA run committed `8ee7eb1` with the screened manifest and all reports |
| 4 | `test_audio_phase11.AudioManifestTest.test_reports_exist` | `AUDIO_CONTENT_VERIFICATION.md` missing | Same root cause: the QA report writer never ran because the QA step crashed before `write_reports()` | A - genuine bug | Same as #3: `8ee7eb1` commits `AUDIO_CONTENT_VERIFICATION.md`, `QUARANTINE_REPORT.md`, `LABEL_INTEGRITY_REPORT.md`, `AUDIO_DATASET_REPORT.md` and the screened `MANIFEST.json` |
| 5 | `test_vehicle_collection.VehicleCollectionTest.test_every_collection_vehicle_has_a_metadata_file_and_a_consistent_availability` | `volkswagen-passat-b8: 3d/ is missing` | Real data inconsistency: `13e5522` deleted the mudkip GLB (the plushie had been matched as a Volkswagen Passat B8) and cleared it in `data/collection/ledger.json`, but the derived `data/collection/index.json`, `assets/vehicles/index.json` and the per-vehicle `metadata.json` still recorded the GLB. Git does not track the now empty `3d/` directory | A - genuine data inconsistency | `d868176`: the Validate workflow regenerates the collection index, metadata and counts from the stored assets and the ledger before the tests and before `validate_repo.py --write`, and stages `assets/vehicles`; after a race merge the same idempotent rebuild is re-run on the tree kept from `origin/main` |
| 6 | `test_vehicle_collection.VehicleCollectionTest.test_every_glb_exists_parses_and_is_a_complete_vehicle` | `volkswagen-passat-b8: GLB is missing` | Same root cause as #5 | A - genuine data inconsistency | Same as #5 (`d868176`) |
| 7 | `test_acquisition_engine.AcquisitionEngineTest.test_the_phase5_4_sources_are_recorded_in_the_ledger` | `17 != 18` | `data/collection/ledger.json` counted 17 GitHub downloads (correct after the mudkip GLB was dropped), while `data/collection/index.json` still listed 18 vehicles with a `github_discovered_vehicles` GLB because of the same stale Passat entry | A - genuine data inconsistency | Same as #5 (`d868176`): the rebuilt index drops the missing GLB, so the ledger count and the index agree again |

The count of failures moved as the workstreams landed: 6 on `ba95428` and
`8605abb` before the Phase 6.2 fix, 5 on `8605abb` after `aaa6745` merged (the
Phase 6.2 OBD failure gone). The remaining collection, audio and ledger
failures were addressed by `9e8224b`/`8ee7eb1` and `d868176`.

Guard against the same mistake recurring: `252d3ba` rejects a GLB whose source
name is not a vehicle (the Mudkip plushie), so the collector cannot record it
as a complete vehicle again. No test was deleted or loosened by the changes in
this report. `tests/test_audio_phase11.py` gained two skips in `d5e92ca` (by the
Audio workstream) for a tree where the QA screen has not run; the QA run then
committed the screened manifest, so on a QA-screened tree the checks run as
before.

## Changed files and commits

| Commit | Files | Purpose |
| --- | --- | --- |
| `d868176` | `.github/workflows/validate.yml` | Regenerate the collection index/metadata/counts before the tests, stage `assets/vehicles`, re-run the rebuild after a race merge |
| `3cc350e` | `tests/test_garage_fitment.py`, `.github/workflows/validate.yml`, `07_TOOLS_AND_CONVERSION/Garage/report_missing_assets.py` | Behaviour-based Phase 6.0 markers and the missing-assets report step |
| `aaa6745` | `07_TOOLS_AND_CONVERSION/Garage/build_equipment_functions.py`, `garage/index.html` | Placeholder function aliases; the viewer reads the function specs |
| `9e8224b` | `OBD_AUTOMOTIVE_AUDIO/tools/audio_qa.py` | Quarantine move guard for legacy library files and shared folders |
| `8ee7eb1` | `OBD_AUTOMOTIVE_AUDIO/**` | Audio QA screen, quarantine and reports committed by the QA workflow |
| `252d3ba` | `07_TOOLS_AND_CONVERSION/Collection/collect_vehicles.py` | Reject a GLB whose source name is not a vehicle |

No generated GLB was created to satisfy a test and no fake metadata was added:
the only asset change is the removal of the mudkip GLB that `13e5522` already
made, and the data files are regenerated from the stored files and the ledger.

## Verification

| Check | Result |
| --- | --- |
| `validate` on `8605abb` (job `155125741908`) | 251 tests, 5 failures: collection x2, audio x2, acquisition ledger |
| `audio-qa` on `8605abb` (job `155125741808`) | passed, 1 m 05 s; committed `8ee7eb1` |
| `collect` on `17301f0` (job `155132311897`) | started; run `50294390786` |
| `validate` on the final `main` | recorded below once the run completes |

The final validation result, its run URL and the final authoritative `main`
SHA are appended below after the run on the final commit completes.

## Concurrency

All writer workflows share the repository-wide concurrency group
`repo-writer` with `cancel-in-progress: false`. A queued run that is still
pending when another run of the same group starts is cancelled by GitHub, so a
cancelled validate run (for example run `50294390786`, 1 s) proves nothing about
the code. Only a completed run on the exact commit is treated as evidence here.

## Remaining blockers

None known in the repository tests. The generated Phase 6.2 data
(`data/garage/equipment_functions.json`, `data/garage/fitment/specifications.json`,
`data/garage/fitment/evidence/index.json`, `reports/phase6_2/*.md`) is produced by
the Validate workflow before the tests and is committed by the regenerate step,
so the `collect` workflow's shared test step depends on that commit having
landed.
