# Iran Vehicle Compatibility Evidence Matrix — Phase 2

Generated: 2026-12-23. Evidence date: 2026-12-18.

No compatibility is claimed from a vehicle or engine name alone. Every row has `compatibility_claimed: false`; ECU and protocol entries are evidence leads with explicit source confidence and applicability confidence.

## Confidence levels

| Level | Meaning |
| --- | --- |
| high | Primary manufacturer/regulator document or vehicle read (not achieved in this phase). |
| medium | Specific model/engine table or encyclopedic source naming the system; not field-verified for an Iran-market ECU. |
| low | Search overview/snippet, seller/parts listing or general statement; a lead needing confirmation. |
| none | No ECU or protocol evidence found in reviewed sources. |

## Summary

Vehicles in matrix: **37**. With ECU evidence: **7**. With protocol evidence: **6**. With any evidence: **11**. Claims of compatibility: **0**.

## Priority vehicles

| Rank | Vehicle | Engine variants (Workstream D evidence) | ECU evidence | Protocol evidence | Confidence | Gaps |
| ---: | --- | --- | --- | --- | --- | --- |
| 1 | Samand | 1.8 L PSA XU7JP/L3 I4 (100 hp); 1.8 L PSA XU7JP4/L4 I4 (110 hp); 1.6 L PSA TU5JP4 I4 (110 hp); 1.7 L IKCO EF7 I4 (113 hp; petrol and CNG variants) | ev-samand-ef7-calibration; ev-samand-ef7-service-doc-title; ev-samand-cng-siemens-ci4 | ev-samand-ef7-kwp2000; ev-samand-non-siemens-iso | low | all evidence is low applicability (not verified for this exact vehicle/ECU) |
| 2 | Dena | EF7-NA (petrol/CNG bi-fuel) | ev-dena-ef7-calibration | none | low | no OBD protocol evidence found in reviewed sources; all evidence is low applicability (not verified for this exact vehicle/ECU) |
| 3 | IKCO_Dena_Plus | EF7-NA; EF7-TC; EF7P-NA; EF7P-TC | ev-dena-plus-ef7-calibration | none | low | no OBD protocol evidence found in reviewed sources; all evidence is low applicability (not verified for this exact vehicle/ECU) |
| 4 | Tara | EF7P-TC | ev-tara-ef7p-calibration | none | low | no OBD protocol evidence found in reviewed sources; all evidence is low applicability (not verified for this exact vehicle/ECU) |
| 5 | Runna | EF4-NA (conflict: EF4 table lists Runna, but the same article says EF4 never entered production) | none | none | none | no ECU family or calibration evidence found in reviewed sources; no OBD protocol evidence found in reviewed sources |
| 6 | IKCO_Soren | EF7-NA; EF7-TC; EFD-NA (diesel) | ev-soren-ef7-calibration | none | low | no OBD protocol evidence found in reviewed sources; all evidence is low applicability (not verified for this exact vehicle/ECU) |
| 7 | IKCO_Reera | EF7P-TC | none | none | none | no ECU family or calibration evidence found in reviewed sources; no OBD protocol evidence found in reviewed sources |
| 8 | Pride | — | ev-pride-ecu-variants | none | low | no OBD protocol evidence found in reviewed sources; all evidence is low applicability (not verified for this exact vehicle/ECU) |
| 9 | Tiba | — | none | none | none | no ECU family or calibration evidence found in reviewed sources; no OBD protocol evidence found in reviewed sources |
| 10 | Quick | — | none | none | none | no ECU family or calibration evidence found in reviewed sources; no OBD protocol evidence found in reviewed sources |
| 11 | Shahin | — | none | none | none | no ECU family or calibration evidence found in reviewed sources; no OBD protocol evidence found in reviewed sources |
| 12 | SAIPA_Saina | — | none | none | none | no ECU family or calibration evidence found in reviewed sources; no OBD protocol evidence found in reviewed sources |
| 13 | SAIPA_Aria | — | none | none | none | no ECU family or calibration evidence found in reviewed sources; no OBD protocol evidence found in reviewed sources |
| 14 | SAIPA_Atlas | — | none | none | none | no ECU family or calibration evidence found in reviewed sources; no OBD protocol evidence found in reviewed sources |
| 15 | SAIPA_Sahand | — | none | none | none | no ECU family or calibration evidence found in reviewed sources; no OBD protocol evidence found in reviewed sources |
| 16 | Peugeot_206 | — | none | ev-p206-kwp; ev-p206-2008-can | low | no ECU family or calibration evidence found in reviewed sources; all evidence is low applicability (not verified for this exact vehicle/ECU) |
| 17 | Peugeot_Pars | — | none | ev-pars-kline | low | no ECU family or calibration evidence found in reviewed sources; all evidence is low applicability (not verified for this exact vehicle/ECU) |
| 18 | Peugeot_207 | — | none | ev-p207-kwp; ev-p207-can | low | no ECU family or calibration evidence found in reviewed sources; all evidence is low applicability (not verified for this exact vehicle/ECU) |
| 20 | Peugeot_407 | — | none | ev-p407-kwp; ev-p407-can | low | no ECU family or calibration evidence found in reviewed sources; all evidence is low applicability (not verified for this exact vehicle/ECU) |
| 23 | MVM_X22 | — | ev-mvm-x22-ecu-family | ev-mvm-x22-can | low | all evidence is low applicability (not verified for this exact vehicle/ECU) |

## Evidence details

### Samand (IKCO Samand)

- **ev-samand-ef7-calibration** (ecu_calibration_family) — Wikipedia IKCO EF engines lists ECM/calibration families under EF7 technical details: Bosch ME 7.4.9NG / FC34ME and Siemens SIM2K-48VR
  - source: `src-wikipedia-ikco-ef-engines`; source confidence: medium; applicability confidence: low; status: secondary_tertiary_not_field_verified
  - scope: Samand with EF7 engine family
  - limitations: The article carries a maintenance notice. These are calibration-family names, not ECU part numbers; they apply to the EF7 engine family in a Samand and are not confirmed for every year or trim.
- **ev-samand-ef7-service-doc-title** (ecu_family) — Search result snippet names a Scribd document: '0101044-Fuel Injection System-Samand LX Petrol EF7 Bosch ME7.4.9'
  - source: `src-google-search-samand-ef7`; source confidence: low; applicability confidence: low; status: search_result_snippet_unverified
  - scope: Samand LX petrol EF7
  - limitations: The Scribd document was not opened; only its search result title is visible. Treat as a lead for a Samand LX petrol EF7 service document.
- **ev-samand-cng-siemens-ci4** (ecu_family) — Search snippet: hobDrive changelog lists 'IKCO Samand CNG units Siemens CI4 (DTC only)'
  - source: `src-google-search-samand-kwp`; source confidence: low; applicability confidence: low; status: search_result_snippet_unverified
  - scope: Samand CNG units per snippet
  - limitations: Snippet only, source page not read. The snippet names CNG units and says DTC only; it is not a full OBD-II capability claim.
- **ev-samand-ef7-kwp2000** (obd_protocol) — AI overview states the Bosch ME7.4.9 ECU in the IKCO Samand EF7 communicates via ISO 14230-4 (KWP2000) over K-Line
  - source: `src-google-search-samand-ef7`; source confidence: low; applicability confidence: low; status: search_engine_ai_overview_unverified
  - scope: Samand EF7 with Bosch ME7.4.9 per overview
  - limitations: AI overview is generated text, not a fetched primary document. Confirm with adapter protocol detection and Mode 01 PID 1C; no compatibility claim.
- **ev-samand-non-siemens-iso** (obd_protocol) — Search snippet: trip-computer compatibility PDFs list Samand (except Siemens) 2006 1.8 under ISO 9141/ISO 14230 columns
  - source: `src-google-search-samand-kwp`; source confidence: low; applicability confidence: low; status: search_result_snippet_unverified
  - scope: Samand (except Siemens) 2006 1.8 per snippet
  - limitations: The PDFs were not read; the table column context is not confirmed. Do not treat as a verified ECU or model-specific protocol.

### Dena (IKCO Dena)

- **ev-dena-ef7-calibration** (ecu_calibration_family) — EF7 calibration-family names from the IKCO EF engines page; the same page lists EF7-NA as used on Dena
  - source: `src-wikipedia-ikco-ef-engines`; source confidence: medium; applicability confidence: low; status: secondary_tertiary_not_field_verified
  - scope: Dena with EF7 engine family
  - limitations: Calibration family is listed under EF7, not specifically for Dena; the page carries a maintenance notice. Not an ECU part number and not confirmed on a Dena vehicle.

### IKCO_Dena_Plus (IKCO Dena Plus)

- **ev-dena-plus-ef7-calibration** (ecu_calibration_family) — EF7 calibration-family names from the IKCO EF engines page; EF7-NA, EF7-TC and EF7P variants are listed for Dena Plus
  - source: `src-wikipedia-ikco-ef-engines`; source confidence: medium; applicability confidence: low; status: secondary_tertiary_not_field_verified
  - scope: Dena Plus with EF7 family
  - limitations: Calibration names are listed under the EF7 family; applicability to a particular Dena Plus engine/software is not verified.

### Tara (IKCO Tara)

- **ev-tara-ef7p-calibration** (ecu_calibration_family) — EF7 calibration-family names from the IKCO EF engines page; EF7P-TC lists IKCO Tara as an application
  - source: `src-wikipedia-ikco-ef-engines`; source confidence: medium; applicability confidence: low; status: secondary_tertiary_not_field_verified
  - scope: Tara with EF7P-TC per EF page
  - limitations: The calibration names are described under EF7 technical details, not confirmed for the EF7P-TC application; article has a maintenance notice.

### IKCO_Soren (IKCO Soren)

- **ev-soren-ef7-calibration** (ecu_calibration_family) — EF7 calibration-family names from the IKCO EF engines page; EF7-NA and EF7-TC are listed for Soren ELX
  - source: `src-wikipedia-ikco-ef-engines`; source confidence: medium; applicability confidence: low; status: secondary_tertiary_not_field_verified
  - scope: Soren ELX with EF7 family
  - limitations: Calibration names are listed under EF7; applicability to a particular Soren year/engine is not verified.

### Pride (SAIPA Pride)

- **ev-pride-ecu-variants** (ecu_family) — AI overview states Pride ECU variants include Siemens, Valeo, Sagem or locally produced units and that OBD-II support varies
  - source: `src-google-search-pride`; source confidence: low; applicability confidence: low; status: search_engine_ai_overview_unverified
  - scope: SAIPA/Kia Pride generic per AI overview
  - limitations: AI overview only; no specific ECU part number or year and no confirmed protocol. The referenced Arduino forum thread was not read.

### Peugeot_206 (Peugeot 206)

- **ev-p206-kwp** (obd_protocol) — PinoutGuide Peugeot 206 compatibility table lists 1999-2005 variants as KWP SLOW/KWP FAST/ISO 14230-4/ISO 9141-2
  - source: `src-pinoutguide-peugeot-obd`; source confidence: medium; applicability confidence: low; status: secondary_community_pinout_table_not_iran_specific
  - scope: Global Peugeot 206 table, engine/year rows
  - limitations: The page itself says the list is not 100% complete (updated 2022-05-11; pinout status +1/-0 from 3 reports). The table is global Peugeot 206 data; Iran-built ECUs may differ and no engine/year is confirmed for Iran.
- **ev-p206-2008-can** (obd_protocol) — PinoutGuide Peugeot 206 table lists a 2008 1.4 HDi 70HP row as CAN 11bit (500kb)
  - source: `src-pinoutguide-peugeot-obd`; source confidence: medium; applicability confidence: low; status: secondary_community_pinout_table_not_iran_specific
  - scope: Global Peugeot 206 2008 1.4 HDi 70HP row
  - limitations: Global Peugeot 206 table only; not verified for an Iran-built Peugeot 206 or a specific ECU calibration.

### Peugeot_Pars (Pars Khodro Peugeot Pars)

- **ev-pars-kline** (obd_protocol) — AI overview states most Peugeot Pars ECUs communicate over K-Line (ISO 14230-4/KWP2000) and some older/PSA-derived builds use ISO 9141-2 rather than CAN on pins 6/14
  - source: `src-google-search-pars-obd`; source confidence: low; applicability confidence: low; status: search_engine_ai_overview_unverified
  - scope: Peugeot Pars generic per AI overview
  - limitations: AI overview only; the overview itself says exact protocol depends on the ECU hardware fitted. Not confirmed by a primary source or adapter read.

### Peugeot_207 (Peugeot 207)

- **ev-p207-kwp** (obd_protocol) — PinoutGuide Peugeot 207 table lists some 2006-2010 diesel/petrol variants as KWP FAST (e.g. 2006 1.6 HDi 90/110HP; 2009/2010 1.4 variant) and others as ISO 14230-4
  - source: `src-pinoutguide-peugeot-obd`; source confidence: medium; applicability confidence: low; status: secondary_community_pinout_table_not_iran_specific
  - scope: Global Peugeot 207 table rows
  - limitations: Global Peugeot 207 table; list is not 100% complete and Iran-built 207i ECUs may differ. Not model-year-specific for Iran.
- **ev-p207-can** (obd_protocol) — PinoutGuide Peugeot 207 table lists several 2007-2009 variants (e.g. 1.4 16v diesel, 1.6 16V VTi, 1.6 THP, RC Cup) as CAN 11bit (500kb)
  - source: `src-pinoutguide-peugeot-obd`; source confidence: medium; applicability confidence: low; status: secondary_community_pinout_table_not_iran_specific
  - scope: Global Peugeot 207 table rows
  - limitations: Global Peugeot 207 table only; not verified against an Iran-built 207i ECU calibration.

### Peugeot_407 (Peugeot 407)

- **ev-p407-kwp** (obd_protocol) — PinoutGuide Peugeot 407 table lists 2004-2007 1.8/2.0/2.2 petrol and diesel rows as KWP FAST and some 407 SW rows as ISO 14230-4/ISO 9141-2
  - source: `src-pinoutguide-peugeot-obd`; source confidence: medium; applicability confidence: low; status: secondary_community_pinout_table_not_iran_specific
  - scope: Global Peugeot 407 table rows
  - limitations: Global Peugeot 407 table only; the page says its list is not 100% complete. Iran CBU import may have its own ECU calibration; not verified.
- **ev-p407-can** (obd_protocol) — PinoutGuide Peugeot 407 table lists a 2006 2.0 HDi 136HP row as CAN 11bit (500kb)
  - source: `src-pinoutguide-peugeot-obd`; source confidence: medium; applicability confidence: low; status: secondary_community_pinout_table_not_iran_specific
  - scope: Global Peugeot 407 table row
  - limitations: Global Peugeot 407 table only; not verified for an Iran-market 407 or a particular ECU.

### MVM_X22 (MVM X22)

- **ev-mvm-x22-ecu-family** (ecu_family) — AI overview states most MVM X22 (also sold as Chery Tiggo 2 / Tiggo 3x) use a Bosch or UAES ECU with K-Line fallback on Pin 7 for some older modules
  - source: `src-google-search-mvm-x22`; source confidence: low; applicability confidence: low; status: search_engine_ai_overview_unverified
  - scope: MVM X22 generic per AI overview
  - limitations: AI overview only; ECU make and Chery model equivalence are not confirmed in a primary document. No ECU part number.
- **ev-mvm-x22-can** (obd_protocol) — AI overview states MVM X22 uses ISO 15765-4 CAN, 11-bit ID, 500 kbaud (ELM327 protocol 6)
  - source: `src-google-search-mvm-x22`; source confidence: low; applicability confidence: low; status: search_engine_ai_overview_unverified
  - scope: MVM X22 generic per AI overview
  - limitations: AI overview only; not verified on an Iran-market MVM X22. Non-engine modules may need manufacturer-specific diagnostics.
- **ev-mvm-x22-chery-equivalence** (model_equivalence) — Search snippets state MVM X22 Pro is sold/assembled in Iran under the Chery brand as Chery Tiggo 2 Pro, and the AI overview calls X22 the Chery Tiggo 2 / 3x
  - source: `src-google-search-mvm-x22`; source confidence: low; applicability confidence: low; status: search_result_snippet_unverified
  - scope: MVM X22 / Chery Tiggo 2 family
  - limitations: Part/seller snippets and an AI overview, not a primary homologation document. Even if equivalent, ECU calibration may differ by market.

## Vehicles without ECU/protocol evidence

| Vehicle | Group | Engine variants in Workstream D | Missing evidence |
| --- | --- | --- | --- |
| Runna | domestic | EF4-NA (conflict: EF4 table lists Runna, but the same article says EF4 never entered production) | no ECU family or calibration evidence found in reviewed sources; no OBD protocol evidence found in reviewed sources |
| IKCO_Reera | domestic | EF7P-TC | no ECU family or calibration evidence found in reviewed sources; no OBD protocol evidence found in reviewed sources |
| Tiba | domestic | — | no ECU family or calibration evidence found in reviewed sources; no OBD protocol evidence found in reviewed sources |
| Quick | domestic | — | no ECU family or calibration evidence found in reviewed sources; no OBD protocol evidence found in reviewed sources |
| Shahin | domestic | — | no ECU family or calibration evidence found in reviewed sources; no OBD protocol evidence found in reviewed sources |
| SAIPA_Saina | domestic | — | no ECU family or calibration evidence found in reviewed sources; no OBD protocol evidence found in reviewed sources |
| SAIPA_Aria | domestic | — | no ECU family or calibration evidence found in reviewed sources; no OBD protocol evidence found in reviewed sources |
| SAIPA_Atlas | domestic | — | no ECU family or calibration evidence found in reviewed sources; no OBD protocol evidence found in reviewed sources |
| SAIPA_Sahand | domestic | — | no ECU family or calibration evidence found in reviewed sources; no OBD protocol evidence found in reviewed sources |
| Peugeot_405 | european | — | no ECU family or calibration evidence found in reviewed sources; no OBD protocol evidence found in reviewed sources |
| Renault_Logan | european | — | no ECU family or calibration evidence found in reviewed sources; no OBD protocol evidence found in reviewed sources |
| Renault_Sandero | european | — | no ECU family or calibration evidence found in reviewed sources; no OBD protocol evidence found in reviewed sources |
| MVM_X33 | chinese | — | no ECU family or calibration evidence found in reviewed sources; no OBD protocol evidence found in reviewed sources |
| Chery_Tiggo | chinese | — | no ECU family or calibration evidence found in reviewed sources; no OBD protocol evidence found in reviewed sources |
| JAC_S5 | chinese | — | no ECU family or calibration evidence found in reviewed sources; no OBD protocol evidence found in reviewed sources |
| KMC_J7 | chinese | — | no ECU family or calibration evidence found in reviewed sources; no OBD protocol evidence found in reviewed sources |
| Haima_S7 | chinese | — | no ECU family or calibration evidence found in reviewed sources; no OBD protocol evidence found in reviewed sources |
| BYD_Iran_Lineup | chinese | — | no ECU family or calibration evidence found in reviewed sources; no OBD protocol evidence found in reviewed sources |
| Bahman_Motor_Lineup | domestic | — | no ECU family or calibration evidence found in reviewed sources; no OBD protocol evidence found in reviewed sources |
| Fownix_Lineup | domestic | — | no ECU family or calibration evidence found in reviewed sources; no OBD protocol evidence found in reviewed sources |
| Lamari_Lineup | domestic | — | no ECU family or calibration evidence found in reviewed sources; no OBD protocol evidence found in reviewed sources |
| Suzuki_Grand_Vitara | japanese | 2.0 L I4 (4-speed automatic or 5-speed manual per source); 2.4 L I4 (4-speed automatic or 5-speed manual per source) | no ECU family or calibration evidence found in reviewed sources; no OBD protocol evidence found in reviewed sources |
| Nissan_Teana | japanese | — | no ECU family or calibration evidence found in reviewed sources; no OBD protocol evidence found in reviewed sources |
| Kia_Cerato | korean | — | no ECU family or calibration evidence found in reviewed sources; no OBD protocol evidence found in reviewed sources |
| Kia_Forte | korean | — | no ECU family or calibration evidence found in reviewed sources; no OBD protocol evidence found in reviewed sources |
| IKCO_Arisun | domestic | — | no ECU family or calibration evidence found in reviewed sources; no OBD protocol evidence found in reviewed sources |

## Limits

- All ECU/protocol evidence in this phase is low or medium applicability; none is a vehicle read or OEM service document.
- Peugeot 206/207/407 protocol rows come from a global Peugeot community table; they are not Iran-built ECU calibration evidence.
- Samand EF7 protocol evidence is an AI-overview lead; the Scribd/PDF leads were not opened.
- MVM X22 protocol/ECU evidence is an AI-overview lead; the Chery Tiggo 2/3x equivalence is a lead, not a homologation fact.
- Adapter runtime detection and Mode 09 (VIN/CALID/CVN/ECU name) plus Mode 01 PID 1C remain required before any vehicle is shown as protocol-confirmed.
