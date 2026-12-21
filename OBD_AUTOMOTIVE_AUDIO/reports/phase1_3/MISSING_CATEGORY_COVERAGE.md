# Phase 1.3 — Missing-Category Coverage Report

Baseline: 11 of 16 categories populated (53 recordings). Five categories are empty: `05_DRIVETRAIN`, `07_SUSPENSION_STEERING`, `10_TURBO_INTAKE`, `11_COOLING_HVAC`, `15_HYBRID_EV`.

## Current vs. eligible candidates (discovery only)

| Category | Current recordings | Eligible candidates | After planned acquisition | New taxonomy events |
| --- | ---: | ---: | ---: | --- |
| 05_DRIVETRAIN | 0 | 0 | **0** | none found |
| 07_SUSPENSION_STEERING | 0 | 2 | **2** | suspension_creaking (existing), suspension_height_adjustment (proposed) |
| 10_TURBO_INTAKE | 0 | 3 | **3** | blow_off_valve (existing), turbocharged_engine_operation (proposed) |
| 11_COOLING_HVAC | 0 | 3 | **3** | ac_blower, cabin_ventilation (existing) |
| 15_HYBRID_EV | 0 | 2 | **2** | ev_pedestrian_warning (existing), hybrid_engine_exhaust (proposed) |
| **Total** | **0** | **10** | **10** | 4 categories populated (05 remains empty) |

If all 10 missing-category candidates are acquired: **15 of 16 categories populated**, stored recordings **53 → 63**. The additional CC0 fault candidate (p13_fs_481675, gear grinding) brings the total planned acquisition to **11 recordings**, so the maximum after Phase 1.3 is **64 stored recordings**; it does not add a new category.

## Component breakdown of candidates

- **07_SUSPENSION_STEERING**: suspension creak (Freesound CC0, suspected fault); Citroën BX hydropneumatic height change (Commons CC BY 3.0, normal). No shock-absorber, ball-joint, steering-rack or electric-power-steering candidates found yet.
- **10_TURBO_INTAKE**: blow-off valve (Peugeot 406 Turbo, Commons CC BY 3.0); turbocharged engine/exhaust operation (Fiat Coupé Turbo, Ford Mondeo 2.5 Turbo, Commons CC BY 3.0). No boost-leak, wastegate-rattle, turbo-surge or intercooler-leak candidates found yet.
- **11_COOLING_HVAC**: AC blower/conditioner hum (Freesound CC0); cabin ventilation / air-vent recordings (two Freesound CC0). No radiator-fan, water-pump, thermostat or AC-clutch candidates found yet.
- **15_HYBRID_EV**: Renault Zoe pedestrian warning (Commons CC BY 3.0, strong); BMW i8 engine/exhaust (Commons CC BY 3.0, hybrid powertrain flagged as model knowledge). No charging, inverter, regen-braking or battery-cooling candidates found yet.
- **05_DRIVETRAIN**: no candidates; see SOURCE_DISCOVERY_REPORT.md.

## Coverage honesty

No empty folder is counted as covered. The 53 protected recordings remain the baseline; planned counts are labelled “after planned acquisition” and are not counted until acquisition, hashing, validation and labels are complete. No original is modified, replaced or deleted by this plan.

## Acquisition outcome (2026-12-18T15:07:13Z)

- Actual retained additions by category: 07=2, 10=3, 11=3, 15=2, 05=0.
- Manifest entries total: 64; retained: 64; categories populated: 15/16.

## Acquisition outcome (2026-12-21T18:44:04Z)

- Actual retained additions by category: 07=0, 10=0, 11=0, 15=0, 05=0.
- Manifest entries total: 64; retained: 64; categories populated: 15/16.
