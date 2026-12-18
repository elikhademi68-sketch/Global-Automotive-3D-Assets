# Phase 6.2 — Professional garage equipment and evidence-based fitment

Phase 6.2 extends the Garage without rebuilding it: Phase 6.0 (one room, 16
configurations, 287 placements, 15 features, 124 library options), Phase 6.1
(real acquired equipment, real PBR materials, attachment points and geometric
fitment) and the saved builds all still validate.

## Workstream A — professional equipment categories

`garage_real_sources.json` now carries the **16 professional workshop
categories** the phase asks for, each with its keywords, its category filter and
its storage slot:

| # | Category | Slot |
| --- | --- | --- |
| 1 | Two-post hydraulic vehicle lift | lifts_and_hoists |
| 2 | Four-post vehicle lift | lifts_and_hoists |
| 3 | Scissor lift | lifts_and_hoists |
| 4 | Motorcycle lift | lifts_and_hoists |
| 5 | Tyre changing machine | tyre_service |
| 6 | Wheel balancing machine | tyre_service |
| 7 | Professional OBD-II diagnostic scanner | electrical_diagnostics |
| 8 | Automotive oscilloscope and multimeter | electrical_diagnostics |
| 9 | Battery analyzer and charger | battery_service |
| 10 | Engine crane (shop hoist) | lifts_and_hoists |
| 11 | Engine stand | workbenches_and_tools |
| 12 | Rolling road / chassis dynamometer | dyno_and_tuning |
| 13 | Wheel alignment equipment | tyre_service |
| 14 | Brake service equipment | workbenches_and_tools |
| 15 | Automotive AC recovery and charging station | ventilation |
| 16 | Professional tool cabinet and workshop bench | tool_storage |

`acquire_garage_assets.py` now selects one candidate per professional category
against the Poly Haven public API (the source whose licence statement the
repository already holds), and for every candidate records the source URL, the
source asset URL, the creator, the licence, the download status, the validation
status, the SHA-256, the conversion history, the quality block and the accept or
reject reason. A record stored before Phase 6.2 is completed offline by
`refresh_stored_metadata` (no download: the GLB is re-read, the professional
category is matched against the stored name, tags and source category).

The three populations stay in separate places and are never mixed:

* generated placeholders — `data/garage_environments/garage_equipment/` (class D,
  `source_type: generated`);
* acquired real assets — `data/garage_environments/acquired/` (`source_type:
  acquired`, with the source's own licence);
* unverified candidates — `data/garage/discovery/` and the rejected rows in
  `data/garage/acquired/decisions.json`.

**Honest coverage.** Poly Haven publishes real workshop items (tool chests, bench
vices, compressors, cranes, multimeters, tyre pumps, barrels, lamps, hand tools)
but no machine of the vehicle-service kind: no two-post or four-post lift, no
scissor lift, no tyre changing machine, no wheel balancer, no OBD-II scan tool,
no rolling road, no alignment rig, no brake lathe and no AC recovery station.
Those categories therefore hold no real asset, and `MISSING_EQUIPMENT.md` lists
each one with its recorded reason (no catalogue match, or a rejected candidate)
and what a source would have to publish. No asset was fabricated or renamed to
fill them.

## Workstream B — evidence-based fitment fields

`build_equipment_functions.py` builds `data/garage/fitment/evidence/index.json`
(the documented evidence drop) and `data/garage/fitment/specifications.json` (the
per-vehicle structured fields):

* the fourteen fields: make, model, generation, model year, trim, wheel bolt
  pattern, centre bore, wheel diameter, wheel width, offset (ET), tyre size,
  suspension compatibility, brake clearance, OEM part references;
* every field carries its value, its unit, its status, its source URL, its source
  type, the vehicle range it applies to, its verification status, its confidence
  and its evidence quality;
* a field is **documented** only when an evidence entry names the value, a source
  URL, a source type and an applicable range with a verified status; otherwise it
  stays **unknown** with a null value;
* make and model are recorded from the repository's own vehicle record (status
  `recorded_in_repository`, source type `repository_vehicle_record`) and are not
  called documented fitment evidence;
* the evidence drop is empty today (`evidence_entries: 0`), so no field is
  documented and `confirmed_fitment_claimed` is false — a `geometric_match` from
  the Phase 6.1 attachment points is recorded separately and never promoted.

## Workstream C — functional equipment integration

`data/garage/equipment_functions.json` declares, for every placed item (generated
placeholder or acquired real asset), its function (lift, tyre_service,
diagnostic, battery_service, storage, workbench, dyno, lighting, furniture,
ventilation, fluid_service, air_service), its capability, its interaction states,
which of its fields are measured and which are a designed behaviour, and what is
**not** simulated. Every entry also says `operational_claim: "Declared behaviour
of the simulator, not a validated simulation"`, so a visible GLB is never reported
as operational.

Specific integration points:

* lifts carry their support height and lift range (0 → support height, read from
  the equipment record: 0.48 m low-rise scissor lift, 1.09 m two-post, 0.33 m dyno
  rollers) and state that the vehicle stays in the bay;
* the diagnostic items carry an `obd_interface` (port, vehicle anchor at the
  interior attachment point, and a connection note saying the OBD-II diagnostics
  project is separate and is not merged into this repository);
* the dyno items carry a vehicle positioning specification (anchor, support
  height, tie-down points);
* tyre service, battery service, tool storage and the workbench carry their
  interaction states.

## Workstream D — viewer and visual quality

No Phase 6.0/6.1 behaviour was changed by this phase: the app, the real-assets
toggle, the PBR material scale, the 16 configurations, the equipment selection,
the customization and the saved builds are untouched, and the Phase 6.2 tests
assert the app still contains every Phase 6.0 and Phase 6.1 entry point.

## Workstream E — automated validation

`validate_garage.py` now also checks:

* the function specs: one entry per placed item, all 16 professional categories
  listed with a slot and a status, a function and capability on every entry, the
  declared-behaviour operational claim, `not_simulated` present, an OBD interface
  on a diagnostic item, a vehicle positioning spec on a dyno item and a positive
  support height;
* the evidence integrity: the evidence count matches the drop, every evidence
  entry carries its value, source URL, source type and applicable range, a
  documented field has all of its evidence keys, an unknown field carries no
  value, the documented count matches the fields, and a confirmed fitment cannot
  be claimed while the drop is empty;
* the acquired records: the licence is a redistribution-permitted one, and the
  Phase 6.2 fields (professional category, download status, conversion history,
  quality block) are reported as a warning when the acquisition step did not
  complete them.

`tests/test_garage_phase6_2.py` adds six tests over the function specs, the 16
categories, the OBD and dyno integration points, the documented/unknown rule,
the acquired records and the Phase 6.2 reports.

## Reports

| Report | Content |
| --- | --- |
| `EQUIPMENT_ACQUISITION_REPORT.md` | candidates, accepted, rejected, skipped, coverage of the 16 categories and the decision counts by reason |
| `MISSING_EQUIPMENT.md` | each category without a real asset, its recorded reason and what a source must publish |
| `LICENSE_AUDIT.md` | licences held, commercial use, attribution, incomplete records and what is not claimed |
| `ASSET_QUALITY_REPORT.md` | per-asset triangles, dimensions, textures, materials, UV and the quality verdict |
| `FITMENT_EVIDENCE_REPORT.md` | the field table (documented vs unknown per vehicle), the evidence rule and the confirmed-fitment rule |
| `GARAGE_VALIDATION_REPORT.md` | the validator's counts and errors |

All six are generated by `report_phase6_2.py` from the stored data; nothing is
typed by hand and no candidate is counted as an asset.

## Honest limits

1. The professional machine categories (lifts, tyre changer, wheel balancer, OBD
   scanner, rolling road, alignment, brake lathe, AC recovery) have **no real
   asset**: no approved source publishes one under a redistribution-permitting
   licence. They stay placeholders and say so.
2. The evidence drop is empty: no documented bolt pattern, centre bore, offset,
   tyre size, suspension, brake clearance or OEM part reference exists in the
   repository, so every fitment field is unknown.
3. The functional specs are declared simulator behaviour, not a validated
   simulation: no hydraulics, forces, torque or electrical measurement is
   simulated.
4. The OBD interface is a reference point only; the OBD-II diagnostics project is
   a separate workstream and is not merged into the Garage.
