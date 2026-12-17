# Asset acquisition report

Every recorded acquisition run, in order, with the stage counts the pipeline itself wrote to
`06_METADATA/Acquisition/acquisition_report.json`. Nothing here is estimated.

- Runs recorded: **6**
- Latest run: **2026-12-17T20:52:46Z**

| Run | Discovered | Downloaded | Converted | Validated | Rejected | Duplicates | Already present | Unmapped | Bytes stored |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-12-17T16:45:00Z | 610 | 610 | 0 | 610 | 0 | 0 | 8 | 2319 | 321749004 |
| 2026-12-17T16:55:59Z | 32 | 32 | 0 | 32 | 0 | 0 | 618 | 2319 | 180720356 |
| 2026-12-17T18:09:57Z | 707 | 707 | 0 | 707 | 0 | 0 | 697 | 4908 | 1186245284 |
| 2026-12-17T19:15:49Z | 0 | 0 | 0 | 0 | 0 | 0 | 1404 | 4908 | 0 |
| 2026-12-17T19:19:20Z | 0 | 0 | 0 | 0 | 0 | 0 | 1404 | 4908 | 0 |
| 2026-12-17T20:52:46Z | 66 | 63 | 0 | 63 | 3 | 0 | 1404 | 10032 | 58965296 |

## The latest run, per source

| Source | bytes_downloaded | bytes_stored | candidates | downloaded | previews_saved | rejected | skipped_budget | skipped_excluded_prefix | skipped_existing | skipped_size_cap | skipped_unmapped | validated |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| kayquer-car-parts | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 190 | 0 | 0 | 0 |
| kayquer-wheels-tires | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 153 | 0 | 0 | 0 |
| mint-car-parts | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 42 | 0 | 0 | 0 |
| nvidia-simready-car-parts | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 22 | 253 | 1 | 2319 | 0 |
| vinish-car-parts | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 12 | 0 | 0 | 0 |
| nvidia-simready-hvac | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 6 | 0 | 2589 | 0 |
| nvidia-simready-assemblies | 36312636 | 36312636 | 16 | 13 | 13 | 3 | 0 | 0 | 0 | 0 | 2579 | 13 |
| nvidia-simready-service-parts | 22652660 | 22652660 | 50 | 50 | 50 | 0 | 0 | 0 | 0 | 0 | 2545 | 50 |
| kayquer-rally-cars | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 89 | 0 | 0 | 0 |
| mint-cars-catalog | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 659 | 0 | 0 | 0 |

## Storage

| Storage tier | Assets | Why |
| --- | --- | --- |
| Git tree | 816 | metadata, previews and every GLB under GitHub's 50 MiB soft limit |
| GitHub Release assets | 612 | bulk binaries kept out of the tree; `asset_url` in metadata and in `ASSET_INDEX.json` |

The release strategy is unchanged: Git holds the metadata, the schemas and the index; a large
binary is uploaded to a release and referenced by `asset_url` and SHA-256, so the viewer resolves
it without the file ever entering the tree.

## Failures and rejections

| Source | Asset | Reason |
| --- | --- | --- |
| nvidia-simready-assemblies | G3D-SIMREADY-CARFRAME-CAR-FRAME-ASSEMBLED-A01 | file larger than max_file_bytes |
| nvidia-simready-assemblies | G3D-SIMREADY-ENGINEASSEMBLY-V12-ENGINE-A01 | file larger than max_file_bytes |
| nvidia-simready-assemblies | G3D-SIMREADY-ENGINEASSEMBLY-V6-ENGINE-A01 | file larger than max_file_bytes |
