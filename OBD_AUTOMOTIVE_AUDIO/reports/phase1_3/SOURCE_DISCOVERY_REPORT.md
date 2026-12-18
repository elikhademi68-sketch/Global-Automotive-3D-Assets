# Phase 1.3 — Source Discovery Report

Discovery only: **no audio was downloaded or acquired in this pass**. Baseline: 53 stored recordings, 53 SHA-256 verified, 5 quarantined (Phase 1.1 QA), 21/175 taxonomy sounds covered, 3/84 fault sounds covered, 11/16 categories populated.

Machine-readable candidate registry: `OBD_AUTOMOTIVE_AUDIO/manifests/phase1_3_candidates.json`.

## Result summary

| Measure | Count |
| --- | ---: |
| Candidates inspected | 35 |
| Acquisition-eligible with direct URL and confirmed commercial-use licence | **11** |
| Deferred or rejected | 24 |
| Eligible candidates in the five missing categories | **10** |
| Eligible candidates improving fault coverage in existing categories | **1** |
| Eligible candidates remaining after exact plan | **11** |

### Eligible candidates by missing category

| Category | Eligible | Proposed taxonomy event | Licence |
| --- | ---: | --- | --- |
| 05_DRIVETRAIN | **0** | — | — |
| 07_SUSPENSION_STEERING | **2** | `suspension_creaking` (existing), `suspension_height_adjustment` (proposed) | CC0, CC BY 3.0 |
| 10_TURBO_INTAKE | **3** | `blow_off_valve` (existing), `turbocharged_engine_operation` (proposed) | CC BY 3.0 ×3 |
| 11_COOLING_HVAC | **3** | `ac_blower` (existing), `cabin_ventilation` (existing) | CC0 ×3 |
| 15_HYBRID_EV | **2** | `ev_pedestrian_warning` (existing), `hybrid_engine_exhaust` (proposed) | CC BY 3.0 ×2 |
| 04_TRANSMISSION (fault) | **1** | `gear_grinding` (existing) | CC0 |

## Actual eligible candidates

| ID | Title | Source | Licence | Category / event |
| --- | --- | --- | --- | --- |
| p13_fs_86234 | Car_Suspension_Creak.aif | Freesound (Openverse) | CC0-1.0 | 07 / suspension_creaking (suspected_fault) |
| p13_wm_citroen_bx_suspension | Citroën BX – Suspension – Maximum to minimum | Wikimedia Commons | CC BY 3.0 | 07 / suspension_height_adjustment (proposed) |
| p13_wm_peugeot_406_turbo_blowoff | Peugeot 406 Turbo (HKS blow-off valve) | Wikimedia Commons | CC BY 3.0 | 10 / blow_off_valve |
| p13_wm_fiat_coupe_turbo | Fiat Coupé Turbo – engine and exhaust | Wikimedia Commons | CC BY 3.0 | 10 / turbocharged_engine_operation (proposed) |
| p13_wm_ford_mondeo_turbo | Ford Mondeo 2.5 Turbo – engine and exhaust | Wikimedia Commons | CC BY 3.0 | 10 / turbocharged_engine_operation (proposed) |
| p13_fs_431817 | Car air conditioner | Freesound (Openverse) | CC0-1.0 | 11 / ac_blower |
| p13_fs_431842 | Car air conditioner ventilation slot.wav | Freesound (Openverse) | CC0-1.0 | 11 / cabin_ventilation |
| p13_fs_50901 | Car Air Vent.wav | Freesound (Openverse) | CC0-1.0 | 11 / cabin_ventilation |
| p13_wm_renault_zoe_pedestrian | Avertisseur piétons Renault Zoe.opus | Wikimedia Commons | CC BY 3.0 | 15 / ev_pedestrian_warning |
| p13_wm_bmw_i8_exhaust | BMW i8 – engine and exhaust sound | Wikimedia Commons | CC BY 3.0 | 15 / hybrid_engine_exhaust (proposed) |
| p13_fs_481675 | R03-34-Large Old Car Starts and Stops with Brake Squeaks and Gears.wav | Freesound | CC0-1.0 | 04 / gear_grinding (suspected_fault) |

Every eligible candidate has a recorded source page, direct download/preview URL, creator, licence, licence URL, size/duration where available, and a provenance note in the candidate registry.

## Sources queried and limitations

- **Openverse audio API**: 10 queries succeeded; 3 returned HTTP 429 (`ev charging`, `driveshaft`, `shock absorber`). Anonymous quota was exhausted. Results supplied the Freesound CC0 candidates and rejected noise/toy/aircraft mismatches.
- **Wikimedia Commons**: CirrusSearch returned `cirrussearch-too-busy-error` for free-text searches; `categorymembers` and `imageinfo/extmetadata` succeeded. Categories inspected: `Audio files of automobiles`, `Sounds of automobiles`, `Sounds of racing automobiles`, `Citroën suspension`.
- **Freesound HTML**: used for discovery and preview URL resolution; 5 searches succeeded and 2 were throttled (HTTP 429). Sound pages confirmed licence and preview URLs without login.
- **Internet Archive**: 6 searches succeeded; results were mostly radio/podcast/music. Three car-sound items inspected (`FastCarSoundEffects`, two 78rpm motor-car noise records) have **no licenseurl** in metadata, so they are rejected under the licence policy until licence evidence is found.

## Deferred / rejected (24)

Reasons are recorded for every one in the candidate registry: 5 outside priority categories (valid sounds), 3 unknown licence (Internet Archive), 3 Lingua Libre pronunciation files, 6 wrong vehicle/source type (tram, toy, aircraft, synthetic creature, Tesla coil, vaporizer), 5 ambience/context mismatches, 1 non-specific squeak and 1 low-provenance turbo model. None is counted as eligible.

## Gap: 05_DRIVETRAIN

No eligible drivetrain recording was found in this pass. Openverse returned 0 for `car differential` and was throttled for `driveshaft`; Freesound searches for `car driveshaft` returned 0 and `differential noise` returned only noise/music results; Internet Archive returned podcasts/music. This is reported as **0 candidates**, not filled speculatively.

Next pass should use `OPENVERSE_ACCESS_TOKEN` / `FREESOUND_API_KEY` and the query set `differential whine`, `differential noise`, `driveshaft vibration`, `driveshaft noise`, `CV joint clicking`, `transfer case noise`, `axle whine`, plus the Freesound "Vehicles" category filters.
