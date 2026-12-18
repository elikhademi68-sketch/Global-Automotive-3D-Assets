# Workstream D — Iran Vehicle Coverage report

Workstream: D (Iran vehicle coverage).
Evidence date: 2026-12-18.
Dataset: [`../data/workstream_d/iran_vehicle_coverage.json`](../data/workstream_d/iran_vehicle_coverage.json)
Source register: [`../data/source_manifest.json`](../data/source_manifest.json)

## What was produced

An evidence-backed coverage dataset of **37 vehicle records** (24 preserved existing
`data/iran_vehicles` records + 13 new records) plus **16 additional model-name evidence
entries**, grouped as domestic, Chinese, European, Japanese and Korean. Every record
carries make, model, model year (where existing), generation state, engines, ECU
variants, supported protocols, evidence refs, evidence quality, verification status and
`compatibility_claim: "none"`.

Counts:

| Group | Records | Notes |
| --- | ---: | --- |
| Domestic | 20 | IKCO, SAIPA, Pars Khodro, Bahman Motor, Fownix, Lamari |
| Chinese | 7 | Chery, MVM, JAC, KMC, Haima, BYD |
| European | 6 | Peugeot 206/207/405/407, Renault Logan/Sandero |
| Japanese | 2 | Suzuki Grand Vitara, Nissan Teana |
| Korean | 2 | Kia Cerato, Kia Forte |
| **Total** | **37** | 24 existing records + 13 new |

Evidence coverage: engine evidence for **8** records, ECU calibration-family evidence
for **4** records, vehicle-specific protocol evidence for **0** records, generation
evidence for **0** records.

## Evidence sources used

| Source | Type / quality | What it supports here | Limitations |
| --- | --- | --- | --- |
| `src-wikipedia-iran-khodro` | Wikipedia, maintenance notice | IKCO model timeline and production ranges; Peugeot 206/207i/405/407/ROA/RD/Pars; Renault Tondar 90/Captur; Suzuki Grand Vitara/Kizashi; Haima S7/S5/8S/7X; engine family names | Unsourced statements and suspected LLM text flagged on the page; no ECU or protocol data |
| `src-wikipedia-ikco-samand` | Wikipedia, citations | Samand 2001-2022; engines XU7JP/L3, XU7JP4/L4, TU5JP4, EF7; 5-speed manual; 405 platform | Does not state ECU calibration or protocol |
| `src-wikipedia-ikco-ef-engines` | Wikipedia, maintenance notice | EF7/EF7-TC/EF7P/EF4/EFD families; application to Samand, Soren, Dena, Dena Plus, Reera, Tara, Runna; EF7 ECU calibration-family names (Bosch ME 7.4.9NG / FC34ME; Siemens SIM2K-48VR) | Article needs updating/citations; ECU strings are calibration-family names, not part numbers or field-verified; EF4 application conflicts with article text |
| `src-wikipedia-saipa` | Wikipedia, maintenance notice | SAIPA current models (Saina, Quik, Shahin, Aria, Atlas, Sahand, Pride/151), Pars Khodro models, Kia Cerato/Forte, Nissan Teana/Roniz/Qashqai/Koleos/Maxima, Citroën C3/C3-XR, Changan Eado, Dongfeng Rich, Jinbei Haise | Models section explicitly unsourced; no engines, ECU or protocols |
| `src-wikipedia-iran-automotive-industry` | Wikipedia, citations | Manufacturer landscape, joint ventures and import context (macro only) | No model-level diagnostics; some uncited statements |
| `src-repo-iran-records` | existing repository records | Identity and existing record ids; 24 covered vehicles | Most engine/ECU fields were null by design |

## Model and engine evidence

Engine candidates are recorded only where a cited source names them. They are model-level
candidates, not a claim for every trim/year/market.

| Vehicle | Engine candidate(s) | Source |
| --- | --- | --- |
| Samand | 1.8 L XU7JP/L3, 1.8 L XU7JP4/L4, 1.6 L TU5JP4, 1.7 L EF7 (petrol/CNG) | Wikipedia IKCO Samand |
| Dena | EF7-NA | Wikipedia IKCO EF engines |
| Dena Plus | EF7-NA, EF7-TC, EF7P-NA, EF7P-TC | Wikipedia IKCO EF engines |
| Soren | EF7-NA, EF7-TC, EFD-NA (diesel) | Wikipedia IKCO EF engines |
| Reera | EF7P-TC | Wikipedia IKCO EF engines |
| Tara | EF7P-TC | Wikipedia IKCO EF engines |
| Runna | EF4-NA — **conflicting**: same page says EF4 never entered production | Wikipedia IKCO EF engines |
| Suzuki Grand Vitara | 2.0 L I4 and 2.4 L I4 (automatic/manual per page) | Wikipedia Iran Khodro |

All other 29 records have `engines: []` with missing evidence. The Tiba page mentions a
"1,500 cc four-cylinder engine" without naming an engine family, so `engines` stays
empty; this is recorded in the Tiba notes.

## ECU variants

Only EF7-family vehicles have any ECU calibration-family names:

- Bosch **ME 7.4.9NG / FC34ME** (calibration family named under EF7 technical details).
- Siemens **SIM2K-48VR** (calibration family named under EF7 technical details).

These are recorded for Samand, Dena, Dena Plus and Soren with status
`secondary_calibration_family_not_field_verified`. They are **not** ECU part numbers and
do not identify a software level, VIN-specific calibration or OBD protocol. All other
records have `ecu_variants: []`.

## Supported diagnostic protocols

**No vehicle-specific protocol evidence was found in any reviewed source.** Every record
has `supported_protocols: []` and `protocol_state: "missing_evidence"`.

The dataset records the generic OBD-II protocol candidates from the Wikipedia OBD page
(SAE J1850 PWM/VPW, ISO 9141-2, ISO 14230-4 KWP2000, ISO 15765-4 CAN 250/500 kbit/s and
CAN 29-bit) as **candidates to probe**, plus the runtime identification procedure:

1. Let the adapter auto-detect and report the protocol.
2. Read Mode 09 PIDs 02 (VIN), 04 (CALID), 06 (CVN), 0A (ECU name) where supported.
3. Read Mode 01 PID 1C (OBD standard reported by the ECU) and store the reported value.
4. Store adapter, firmware, protocol, timestamp; treat a missing answer as "not supported
   by this ECU/adapter", not "not compatible".

## Gaps and cautions

- No ECU part number, software level, calibration ID or OBD protocol is verified for any
  listed vehicle. A runtime scan or OEM service document is needed.
- Generation/trim split is missing across the board; generation is never inferred from a
  model name.
- Imported Japanese/Korean/European coverage is identity/model-name level only. The 13
  initial foreign vehicles in `01_FOREIGN_VEHICLES` were not treated as Iran-market
  compatibility evidence.
- Iranian-market models from `additional_model_evidence` (Haima S5/8S/7X, Kia Rio,
  Citroën C3/C3-XR, Nissan Maxima/Qashqai/Roniz, Renault Koleos, Changan Eado,
  Dongfeng Rich, Jinbei Haise, Peugeot 508/2008/301) carry model names only.
- The EF4/Runna association conflicts inside the Wikipedia article and is recorded as
  conflicting, not resolved.
- Some Wikipedia pages carry maintenance notices (unsourced statements, suspected LLM
  text). All engine/ECU/vehicle claims are secondary and not field-verified.
- Compatibility is not claimed for any vehicle (`compatibility_claim: none`).
