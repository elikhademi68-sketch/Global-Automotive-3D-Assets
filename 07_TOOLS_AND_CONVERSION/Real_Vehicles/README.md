# Real Automotive GLB Master Collection

Phase goal: the largest possible archive of **real, accurate 3D car models** with
X-Ray and internal parts. A model is never presented as real from a name alone,
and an appearance-only or hollow-shell model is never marked X-Ray Ready.

## Milestone 1 — source discovery and registry

Status: registry, licensing evidence and coverage gaps are implemented; the phase
is **not COMPLETE** (no real brand-specific complete vehicle GLB is acquired or
verified yet).

Run in CI (`.github/workflows/real_vehicle_discovery.yml`) or locally:

```bash
GITHUB_TOKEN=... python3 07_TOOLS_AND_CONVERSION/Real_Vehicles/discover_real_sources.py --verify-remote
python3 07_TOOLS_AND_CONVERSION/Real_Vehicles/validate_real_registry.py --write
python3 -m unittest tests.test_real_vehicle_sources -v
```

The discovery script queries APIs/pages and HEAD-checks source URLs only; it never
downloads a 3D file. Outputs are written to `data/` and `reports/`:

| Deliverable | File |
| --- | --- |
| Source discovery database | [`data/source_discovery.json`](data/source_discovery.json) |
| Licensing matrix | [`data/licensing_matrix.json`](data/licensing_matrix.json) |
| Vehicle coverage matrix | [`data/vehicle_coverage_matrix.json`](data/vehicle_coverage_matrix.json) |
| Internal component coverage matrix | [`data/internal_component_coverage.json`](data/internal_component_coverage.json) |
| Acquisition-ready shortlist | [`data/acquisition_shortlist.json`](data/acquisition_shortlist.json) |
| Missing coverage report | [`data/missing_coverage_report.json`](data/missing_coverage_report.json) |
| Candidates (not downloaded) | [`data/candidates.json`](data/candidates.json) |
| Manifest and validation report | [`data/manifest.json`](data/manifest.json), [`data/validation_report.json`](data/validation_report.json) |
| Milestone 1 report | [`reports/MILESTONE_1_REPORT.md`](reports/MILESTONE_1_REPORT.md) |

The curated source registry is [`source_registry.json`](source_registry.json).
Unknown licensing stays `null` (never `true`). Account-gated and paid sources are
review-only. Every project vehicle is listed in the coverage matrices; every
missing part group is explicit.

## Later milestones

Milestone 2 acquires and converts real candidate files into
`ASSETS/VEHICLES/<BRAND>/<MODEL>/<GENERATION>/{vehicle.glb,manifest.json,preview.png,validation.json}`;
milestones 3-6 add automated GLB validation, real X-Ray rigs, licence/gap audits
and DTC linkage. Large GLB files use GitHub Release assets/LFS with `asset_url`
recorded; incomplete models stay in a separate group.
