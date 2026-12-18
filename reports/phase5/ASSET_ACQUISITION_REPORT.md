# Asset acquisition report

Every recorded acquisition run, in order, with the stage counts the pipeline itself wrote to
`06_METADATA/Acquisition/acquisition_report.json`. Nothing here is estimated.

- Runs recorded: **11**
- Latest run: **2026-12-18T10:31:19Z**

| Run | Discovered | Downloaded | Converted | Validated | Rejected | Duplicates | Already present | Unmapped | Bytes stored |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-12-17T16:45:00Z | 610 | 610 | 0 | 610 | 0 | 0 | 8 | 2319 | 321749004 |
| 2026-12-17T16:55:59Z | 32 | 32 | 0 | 32 | 0 | 0 | 618 | 2319 | 180720356 |
| 2026-12-17T18:09:57Z | 707 | 707 | 0 | 707 | 0 | 0 | 697 | 4908 | 1186245284 |
| 2026-12-17T19:15:49Z | 0 | 0 | 0 | 0 | 0 | 0 | 1404 | 4908 | 0 |
| 2026-12-17T19:19:20Z | 0 | 0 | 0 | 0 | 0 | 0 | 1404 | 4908 | 0 |
| 2026-12-17T20:52:46Z | 66 | 63 | 0 | 63 | 3 | 0 | 1404 | 10032 | 58965296 |
| 2026-12-17T21:23:54Z | 6 | 6 | 0 | 6 | 0 | 0 | 1467 | 10029 | 57649576 |
| 2026-12-17T21:31:59Z | 0 | 0 | 0 | 0 | 0 | 0 | 1473 | 10029 | 0 |
| 2026-12-17T21:35:37Z | 1 | 1 | 0 | 1 | 0 | 0 | 1473 | 10029 | 13975836 |
| 2026-12-18T10:12:32Z | 0 | 0 | 0 | 0 | 0 | 0 | 1474 | 10029 | 0 |
| 2026-12-18T10:31:19Z | 11 | 11 | 11 | 11 | 0 | 0 | 1474 | 10540 | 32928884 |

## The latest run, per source

| Source | bytes_downloaded | bytes_stored | candidates | converted | downloaded | previews_saved | skipped_budget | skipped_excluded_prefix | skipped_existing | skipped_unmapped | validated |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| kayquer-car-parts | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 190 | 0 | 0 |
| kayquer-wheels-tires | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 153 | 0 | 0 |
| mint-car-parts | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 42 | 0 | 0 |
| nvidia-simready-car-parts | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 22 | 257 | 2316 | 0 |
| vinish-car-parts | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 12 | 0 | 0 |
| nvidia-simready-hvac | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 6 | 2589 | 0 |
| nvidia-simready-assemblies | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 16 | 2579 | 0 |
| nvidia-simready-service-parts | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 50 | 2545 | 0 |
| kayquer-rally-cars | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 89 | 0 | 0 |
| mint-cars-catalog | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 659 | 0 | 0 |
| polyhaven-workshop-equipment | 33018223 | 32928884 | 11 | 11 | 11 | 11 | 0 | 0 | 0 | 511 | 11 |

## Storage

| Storage tier | Assets | Why |
| --- | --- | --- |
| Git tree | 834 | metadata, previews and every GLB under GitHub's 50 MiB soft limit |
| GitHub Release assets | 612 | bulk binaries kept out of the tree; `asset_url` in metadata and in `ASSET_INDEX.json` |

The release strategy is unchanged: Git holds the metadata, the schemas and the index; a large
binary is uploaded to a release and referenced by `asset_url` and SHA-256, so the viewer resolves
it without the file ever entering the tree.

## Failures and rejections

The latest run recorded no download failure and no rejection.
