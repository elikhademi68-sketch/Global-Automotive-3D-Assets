# Phase 1.3 — Fault Taxonomy Coverage Report

Baseline: **3 of 84** fault taxonomy sounds have a stored recording: `engine_start_failure` (1 suspected), `brake_squealing` (1 suspected), and `wheel_bearing_noise` (1 recording classified `unknown` because it is a Lingua Libre pronunciation file). There are **2 suspected_fault** and **0 confirmed_fault** recordings overall.

## Current classification split (53 recordings)

| Class | Recordings |
| --- | ---: |
| normal_operation | 41 |
| suspected_fault | 2 |
| confirmed_fault | 0 |
| unknown | 10 |
| synthetic | 0 |

## Phase 1.3 eligible fault candidates

| Candidate | Fault sound | Evidence | Classification after acquisition |
| --- | --- | --- | --- |
| p13_fs_481675 — R03-34-Large Old Car Starts and Stops with Brake Squeaks and Gears.wav | `gear_grinding` (04_TRANSMISSION) | Freesound description: “Good Brake squeaks and gear grinding”; vintage optical/mag effects from USC Cinema holdings | **suspected_fault** only |
| p13_fs_86234 — Car_Suspension_Creak.aif | `suspension_creaking` (07_SUSPENSION_STEERING) | Title and tags: car, creak, suspension | **suspected_fault** only |

Neither source states a diagnostic confirmation, so **confirmed_fault remains 0**. Existing `brake_squealing` also appears in p13_fs_481675’s description, but it does not count as a new fault sound.

## Projected fault coverage

| Measure | Baseline | After eligible fault acquisition |
| --- | ---: | ---: |
| Fault sounds with any recording | 3 / 84 | **5 / 84** |
| suspected_fault recordings | 2 | **4** |
| confirmed_fault recordings | 0 | **0** |
| fault sounds with only a suspected recording | 2 | **4** |

The remaining 79 fault sounds have no discovered candidate in this pass. High-priority next queries (using Openverse/Freesound tokens): misfire, engine knock/pinging, rod knock, lifter noise, timing-chain rattle, piston slap, compression problem, injector ticking, vacuum leak, boost leak, wastegate rattle, turbo surge, clutch slip, differential whine, CV joint clicking, wheel imbalance, brake grinding, rotor noise, ABS activation, suspension knocking, ball-joint noise, steering-rack noise, power-steering whine, alternator bearing, radiator-fan failure, heater-fan bearing, battery cooling and charging faults.

## Rules kept

- Titles, tags and search descriptions are evidence of a symptom only, never proof of a mechanical diagnosis.
- Both new fault candidates are `suspected_fault`; confirmation requires a documented source statement and an entry in `data/audio/confirmations.json`.
- No label or licence is changed silently; the classification and provenance notes are stored in `manifests/phase1_3_candidates.json`.

## Acquisition outcome (2026-12-18T15:07:13Z)

- Retained new fault recordings: p13_fs_86234 (suspension_creaking), p13_fs_481675 (gear_grinding)
- `confirmed_fault` remains 0; every new fault label is `suspected_fault`.
- Taxonomy sound ids with a retained recording: 30.

## Acquisition outcome (2026-12-21T18:44:04Z)

- Retained new fault recordings: 
- `confirmed_fault` remains 0; every new fault label is `suspected_fault`.
- Taxonomy sound ids with a retained recording: 30.
