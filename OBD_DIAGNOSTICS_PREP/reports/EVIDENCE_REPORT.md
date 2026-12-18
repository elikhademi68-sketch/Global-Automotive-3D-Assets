# Evidence report — OBD-II AI Diagnostics preparation

Consolidated evidence register for Workstreams A-D.
Evidence date: 2026-12-18.
Workstream branch: `workstream/obd-ai-diagnostics-prep`.
Source register: [`../data/source_manifest.json`](../data/source_manifest.json)
Verification vocabulary: [`../data/workstream_b/verification_model.json`](../data/workstream_b/verification_model.json)

## Summary

This workstream is **preparation only**. It did not download any new asset, did not run
an OBD adapter, did not run a vehicle test, and did not change any existing backend,
viewer, garage or audio file. All outputs are new files under
`OBD_DIAGNOSTICS_PREP/` on the dedicated branch.

| Workstream | Delivered | Verified how | Not verified |
| --- | --- | --- | --- |
| A — Visual asset library | Priority index of 14 existing assets across all requested groups; 8 discovered candidates; 1,054 diagnostic-relevant existing assets inventoried by count; builder script for full index | Existing `metadata.json` fields read in repo (source URL, creator, licence, format, dimensions, SHA-256, validation, compatibility) | No new candidate downloaded; no GLB re-hashed or re-validated here; builder script not executed here; no fitment |
| B — Fault knowledge base | 36 generic DTC records with possible causes, tests, source refs, evidence quality, verification status | Generic names/PID meanings checked against the public Wikipedia OBD/OBD-II PIDs pages; repo asset IDs checked against existing metadata | No OEM service-data check; no vehicle-specific test; `confirmed_fault` null everywhere; official SAE texts not read |
| C — Diagnostic UX | 7 screen contracts, UX spec, static HTML wireframe deck, sample report | Written against Workstream A-D data contracts; no backend changed | No browser rendering/accessibility-tool check was run here; adapter/session store/report exporter not built |
| D — Iran vehicle coverage | 37 vehicle records (24 existing + 13 new), 16 additional model-name entries, generic protocol research, runtime identification plan | Model/engine/ECU claims tied to fetched Wikipedia pages; existing record ids preserved | Zero vehicle-specific protocol evidence; only 8 engine-evidence and 4 ECU calibration-family records; no OEM scan; no fitment |

## What was actually read from the web

Fetched and read on 2026-12-18 (see source IDs in `data/source_manifest.json`):

| Source ID | Page | Freshness quality | What it anchors |
| --- | --- | --- | --- |
| `src-wikipedia-obd` | [On-board diagnostics](https://en.wikipedia.org/wiki/On-board_diagnostics) | Secondary, with citations | J1962 pins, five OBD-II protocols, service/mode list, DTC category layout, standards list |
| `src-wikipedia-obd-pids` | [OBD-II PIDs](https://en.wikipedia.org/wiki/OBD-II_PIDs) | Secondary, with citations | Service names, PID names/units, Mode 09 VIN/CALID/CVN/ECU name, PID 1C OBD-standard values, DTC bit encoding |
| `src-wikipedia-iran-khodro` | [Iran Khodro](https://en.wikipedia.org/wiki/Iran_Khodro) | Secondary, maintenance notice | IKCO model timeline, engine families, Peugeot/Renault/Suzuki/Haima model presence |
| `src-wikipedia-ikco-samand` | [IKCO Samand](https://en.wikipedia.org/wiki/IKCO_Samand) | Secondary, citations | Samand engines and transmission/platform |
| `src-wikipedia-ikco-ef-engines` | [IKCO EF engines](https://en.wikipedia.org/wiki/IKCO_EF_engines) | Secondary, maintenance notice | EF7/EF7-TC/EF7P/EF4/EFD families and EF7 ECU calibration-family names |
| `src-wikipedia-saipa` | [SAIPA](https://en.wikipedia.org/wiki/SAIPA) | Secondary, maintenance notice | SAIPA current models, Pars Khodro/Brilliance models, other Kia/Nissan/Citroen/Changan/Dongfeng/Jinbei names |
| `src-wikipedia-iran-automotive-industry` | [Automotive industry in Iran](https://en.wikipedia.org/wiki/Automotive_industry_in_Iran) | Secondary, citations | Market/manufacturer/joint-venture context |
| `src-khronos-carconcept-readme` | Khronos `Models/CarConcept/README.md` | Official repository asset README | CarConcept CC BY 4.0 licence, creator, named parts/pivots |
| `src-khronos-toycar-readme` | Khronos `Models/ToyCar/README.md` | Official repository asset README | ToyCar CC0 1.0 licence, creator |
| `src-khronos-sample-models-gearbox-readme` | Khronos legacy `GearboxAssy/README.md` | README with no licence statement | Model existence; conversion credit only |
| `src-khronos-sample-models-2cylinder-readme` | Khronos legacy `2CylinderEngine/README.md` | README with no licence statement | Model existence; conversion credit only |

GitHub API listing calls for the Khronos and CodePawl repositories returned HTTP 403
(rate limit); those listings were not used. The raw README URLs above succeeded.

## In-repository evidence

Read from committed files (not re-hashed):

- `README.md` library status table and category counts.
- `data/components/*.json` (Engine, Transmission, Sensors, Fuel, Cooling, Braking,
  Suspension, Electrical; note Complete_Vehicles.json has `asset_count: 0`).
- Existing per-asset `metadata.json` files for the 14 priority assets, including their
  SHA-256, source URL, author, licence, dimensions, GLB validation status and
  compatibility state.
- `data/iran_vehicles/index.json` (24 vehicles), individual vehicle JSONs,
  `data/manufacturers/index.json` (47 manufacturers) and sampled manufacturer records
  (`fownix`, `lamari`, `kmc`).
- `07_TOOLS_AND_CONVERSION/Discovery/sources.json` for source licence policy.

## Confirmed vs possible vs missing (what not to overread)

### Asset library

- **Confirmed as repository records:** 14 priority assets exist with valid GLB status,
  recorded SHA-256, licence, creator and compatibility state C; 1,054 diagnostic-relevant
  assets are counted in the generated README/component data.
- **Not verified here:** file bytes/hashes, upstream licence text (except the two
  Khronos READMEs that were fetched), dimensions for SimReady assets (quantized-space
  bounds are not metres until dequantized), and any fitment.
- **Discovered only (not acquired):** ToyCar, GearboxAssy, 2CylinderEngine, and five
  Sketchfab search links. SHA-256 is null; validation is `not_downloaded`.

### Fault knowledge base

- **Generic definitions only:** every code has `evidence_quality:
  standard_definition_secondary`, `verification_status: generic_definition_only` and
  `confirmed_fault: null`.
- **Possible causes:** every cause has `confirmed: false`.
- **Not verified:** OEM-specific definitions, service limits, and any vehicle-specific
  confirmation.

### Iran vehicle coverage

- **Secondary model/engine evidence:** Samand, Dena, Dena Plus, Soren, Reera, Tara,
  Runna (conflicting EF4), Suzuki Grand Vitara.
- **Secondary ECU calibration-family evidence (EF7 only):** Bosch ME 7.4.9NG / FC34ME;
  Siemens SIM2K-48VR — not part numbers, not field-verified.
- **Zero protocol evidence:** every record has `supported_protocols: []` and
  `protocol_state: missing_evidence`.
- **Zero generation evidence.**
- **No compatibility claim:** every record has `compatibility_claim: "none"`.

## Conflicts and caveats

1. **EF4/Runna conflict:** the IKCO EF Wikipedia article lists EF4-NA against Runna in
   its performance table, but also states the EF4 never made it to production or was
   installed in any vehicle. The dataset records the conflict; do not present EF4 as
   fitted to Runna.
2. **Wikipedia maintenance notices:** the IKCO, SAIPA, EF engines and Iran Khodro pages
   carry maintenance notices (needs citations/updating; suspected LLM text on the IKCO
   page). Every claim from them is secondary and not field-verified.
3. **Complete_Vehicles count mismatch:** `data/components/Complete_Vehicles.json` has
   `asset_count: 0` while the generated README reports 709 complete vehicles stored in
   `05_GLB_ASSETS/Complete_Vehicles/Complete_Vehicles/`. The Workstream A count uses the
   README and metadata tree, and the discrepancy is recorded.
4. **Khronos legacy licence gap:** `GearboxAssy` and `2CylinderEngine` READMEs credit
   conversion but state no licence; they remain `licence: null` candidates.
5. **SimReady quantization:** SimReady GLB accessor bounds are integer quantization-space
   values, not metres; the viewer/component map must use loaded scene scale (as the
   existing viewer does) and not raw accessor bounds.
6. **Adapter limitations:** generic OBD-II may not expose transmission, ABS or network
   codes; the UX says "not supported by this ECU" and recommends enhanced/OEM scans.

## What was not checked, and why

- **No new asset acquisition:** the request asks for discovery/indexing and says not to
  count discovered as acquired. No downloads were made.
- **No adapter/vehicle read:** this environment has no OBD hardware; Workstream C's
  connection and session layers are specifications, not working code.
- **No script execution:** the phone environment has no shell. `build_workstream_a_index.py`
  and `validate_workstream.py` were written but not run. Run them on a machine with
  Python 3.10+ (standard library only) before relying on the generated full index or
  structural validation.
- **No browser rendering check:** the HTML wireframe deck was not opened in a browser
  here.
- **No official SAE/ISO standards text:** SAE J2012 and J1979 are cited via Wikipedia;
  official text was not accessed.

## Review checklist

1. Read the source register and this evidence report first.
2. Confirm the new branch contains only `OBD_DIAGNOSTICS_PREP/` changes (`git diff --stat main...HEAD`).
3. Run `python3 OBD_DIAGNOSTICS_PREP/tools/validate_workstream.py` and
   `python3 OBD_DIAGNOSTICS_PREP/tools/build_workstream_a_index.py` (optional full index).
4. Spot-check that `garage/`, `OBD_AUTOMOTIVE_AUDIO/` and `.github/workflows/` are untouched.
5. Review the UX wireframe HTML in a browser (dark/mobile + RTL check) before implementation.
6. Treat every compatibility, ECU, protocol and cause claim as preparation evidence,
   not a verified vehicle fact.
