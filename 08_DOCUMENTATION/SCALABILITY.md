# Scalability: storage architecture (Phase 3)

The library reached 658 assets at ~542 MB in the git tree before Phase 3. The
Phase 3 bulk source (612 remaining Mint CC0 vehicles, ~1.17 GB) alone would
have pushed the git tree past GitHub's ~1 GB recommended repository size, and
the shared SimReady directory offers another ~2.3 GB. A decision was needed.

## Options evaluated

| Option | How it works | Pros | Cons | Verdict |
| --- | --- | --- | --- | --- |
| Keep every binary in the git tree (status quo) | `git add` every `.glb` | Simple cloning, works offline | Repo > 1 GB; every clone and CI checkout pays for it; pushes get slow and can time out | Kept for small/medium assets only (threshold below) |
| Git LFS | Pointer files in git, objects in LFS storage | Small git clone; versioned binaries | Requires git-lfs on every machine; no free bandwidth quota beyond the free tier; `.gitattributes` LFS filters break plain `git add` when git-lfs is missing (already documented in `.gitattributes`) | Rejected for the bulk tier; still allowed for a single future file between 50 and 100 MB |
| **GitHub Releases (chosen)** | Pipeline uploads the GLB as a release asset; `metadata.json` + preview stay in git; `asset_url` recorded | No client tooling; direct HTTPS URL; repo tree stays small; served by GitHub CDN; same licence governance; CI validates before upload | Binary is not in the git tree (clones get metadata + previews, assets download on demand); release assets are not counted in the repo size banner | **Chosen for bulk (default for new large sources)** |
| External object storage (S3, R2, Zenodo, university repository) | Metadata points at an external bucket or DOI | Unlimited size; long-term archiving | Requires an account, credentials in the pipeline and long-term maintenance; a dead bucket breaks the catalogue | Documented fallback if the repo ever approaches 2 GB or Releases change |

## Implemented architecture

1. **Storage tiers.** Each source in `acquisition_plan.json` has `"storage:"`:
   * `"repository"` (default) — the GLB is written into the git tree (used for
     the kayquer low-poly packs, the SimReady parts, the vinish.dev pack and the
     Khronos models: small files, ~250 MB in total).
   * `"github_release"` — the pipeline validates the GLB, uploads it to a themed
     release (`"release_tag"`, e.g. `assets-mint-vehicles-2026-12`), and writes
     only `metadata.json`, `preview.*` and attribution text into the tree.
     The metadata records `storage`, `release_tag`, `asset_url`,
     `download_status: "external_storage"`, `sha256` and `validation_status`.
2. **Manifest and download path.** `ASSET_INDEX.json` carries `asset_url`, `storage`,
   `local_path`, `preview_path`, `sha256`, licence and accuracy for every asset.
   Consumers resolve an asset as: `asset_url` if present, otherwise
   `https://raw.githubusercontent.com/elikhademi68-sketch/Global-Automotive-3D-Assets/main/<local_path>`.
   The viewer (`viewer/index.html`) implements exactly this resolution.
3. **No duplication.** The validator rejects an `external_storage` asset that also
   has a `local_path` in the tree, and requires `asset_url`, `sha256` and a valid
   GLB validation status for every release-stored asset.
4. **Licence and attribution unchanged.** Release assets carry the same CC0/CC BY
   records as tree assets; the release body points back to `metadata.json` and
   `ASSET_INDEX.json`.
5. **Thresholds used by the pipeline.** Per file ≤ 12 MB (the SimReady cap) and
   ≤ 4 MB for the Mint bulk source; per-source budgets (240 MB SimReady, 1.4 GB
   Mint bulk). A file over 50 MB would need Git LFS or a release asset; a file
   over 100 MB is rejected by the validator.

## Limits and next steps

* Git tree target: keep under ~1 GB. After Phase 3 the tree grows by metadata and
  previews only for the 612 Mint vehicles (a few MB), not by 1.17 GB.
* Release assets have no documentable total quota, but per-file upload is capped
  at 2 GB by GitHub.
* If the catalogue grows beyond a few thousand release assets, move the bulk tier
  to external object storage (documented above) and keep `asset_url` in the same
  field, so no consumer changes.
