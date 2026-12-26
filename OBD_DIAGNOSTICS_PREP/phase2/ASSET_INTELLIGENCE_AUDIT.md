# Asset Intelligence Audit — Phase 2

Generated: 2026-12-26. Evidence date: 2026-12-18.

Reads `ASSET_INDEX.json` and the committed `data/components/*.json` records read-only. No GLB was downloaded, re-hashed or re-validated by this audit.

## Coverage

Audited diagnostic assets: **1054** (expected 1,054).

| Category | Assets |
| --- | ---: |
| Complete_Vehicles | 709 |
| Engine_Components | 139 |
| Transmission_Components | 49 |
| Suspension_Components | 44 |
| Braking_Components | 38 |
| Electrical_Components | 29 |
| Cooling_System | 24 |
| Fuel_System | 16 |
| Sensors_And_Electronics | 6 |

| Usefulness | Assets |
| --- | ---: |
| vehicle_context_only | 709 |
| supporting_visual | 250 |
| primary_visual_for_diagnostic_component | 95 |

Useful for diagnostic illustration: **345**; vehicle-context only: **709**.

## Acquired vs discovered vs unverified

| Class | Assets |
| --- | ---: |
| acquired_release_asset | 612 |
| acquired_in_git_tree | 442 |

Discovered candidates (not acquired): **8** — verified-licence candidates: **1**; unverified/link-only references: **7**. Candidates are not counted as acquired.

## Diagnostic evidence

| Evidence item | Assets with it |
| --- | ---: |
| SHA-256 recorded in existing manifest | 1054 |
| Local file present | 442 |
| OEM part number | 0 |
| Documented compatible vehicles | 0 |

All 1,054 are generic visual assets with compatibility state C; none carries OEM fitment, connector pinout or measured sensor evidence.

## Missing diagnostic components

| Component | Status | Matches | Example asset ids |
| --- | --- | ---: | --- |
| Mass air flow (MAF) sensor | missing | 0 | — |
| MAP / manifold absolute pressure sensor | missing | 0 | — |
| Oxygen (O2/lambda) sensor | missing | 0 | — |
| Engine coolant temperature sensor | missing | 0 | — |
| Intake air temperature sensor | missing | 0 | — |
| Throttle position sensor | missing | 0 | — |
| Knock sensor | missing | 0 | — |
| Crankshaft position sensor | missing | 0 | — |
| Camshaft position sensor | missing | 0 | — |
| Wheel speed sensor | missing | 0 | — |
| Fuel pressure sensor | missing | 0 | — |
| Ignition coil | missing | 0 | — |
| Spark plug | present | 2 | G3D-MINT-COMP-SPARK-PLUG, G3D-SIMREADY-ENGINECOMPONENT-SPARK-PLUG-B01 |
| Fuel injector | present | 3 | G3D-SIMREADY-FUELSYSTEM-FUEL-INJECTOR-A01, G3D-SIMREADY-FUELSYSTEM-FUEL-INJECTOR-B01, G3D-SIMREADY-FUELSYSTEM-FUEL-INJECTOR-C01 |
| Fuel pump | present | 4 | G3D-MINT-VEH-MODERN-FUEL-PUMP, G3D-SIMREADY-FUELSYSTEM-FUEL-PUMP-ASSEMBLY-B01, G3D-SIMREADY-FUELSYSTEM-FUEL-PUMP-ASSEMBLY-C01, G3D-SIMREADY-FUELSYSTEM-FUEL-PUMP-ASSEMBLY-D01 |
| Thermostat | present | 2 | G3D-SIMREADY-COOLINGSYSTEM-THERMOSTAT-A01, G3D-SIMREADY-COOLINGSYSTEM-THERMOSTAT-B01 |
| Radiator | present | 12 | G3D-KAYQUER-CARPARTS-RADIATOR-N1, G3D-KAYQUER-CARPARTS-RADIATOR-N2, G3D-KAYQUER-CARPARTS-RADIATOR-N3, G3D-KAYQUER-CARPARTS-RADIATOR-N4, G3D-KAYQUER-CARPARTS-RADIATOR-N5 |
| Alternator | present | 3 | G3D-SIMREADY-ELECTRICALSYSTEM-ALTERNATOR-A01, G3D-SIMREADY-ELECTRICALSYSTEM-ALTERNATOR-C01, G3D-SIMREADY-ELECTRICALSYSTEM-ALTERNATOR-D01 |
| Starter | present | 4 | G3D-SIMREADY-ELECTRICALSYSTEM-STARTER-A01, G3D-SIMREADY-ELECTRICALSYSTEM-STARTER-B01, G3D-SIMREADY-ELECTRICALSYSTEM-STARTER-C01, G3D-SIMREADY-ELECTRICALSYSTEM-STARTER-D01 |
| Battery | present | 6 | G3D-MINT-COMP-CAR-BATTERY, G3D-MINT-COMP-EV-BATTERY-PACK, G3D-SIMREADY-ELECTRICALSYSTEM-BATTERY-A01, G3D-SIMREADY-ELECTRICALSYSTEM-BATTERY-C01, G3D-SIMREADY-ELECTRICALSYSTEM-BATTERY-D01 |
| Engine control module / unit (ECU) | present | 8 | G3D-KAYQUER-CARPARTS-ENGINE-CONTROL-UNIT-N1, G3D-KAYQUER-CARPARTS-ENGINE-CONTROL-UNIT-N2, G3D-KAYQUER-CARPARTS-ENGINE-CONTROL-UNIT-N3, G3D-KAYQUER-CARPARTS-ENGINE-CONTROL-UNIT-N4, G3D-KAYQUER-CARPARTS-ENGINE-CONTROL-UNIT-N5 |
| Transmission control module (TCM) | missing | 0 | — |
| ABS control module | missing | 0 | — |
| Idle air control valve | missing | 0 | — |
| EVAP purge valve | missing | 0 | — |

## Discovered candidates and unverified references

| Candidate | Reference class | Licence status | Validation |
| --- | --- | --- | --- |
| CAND-KHRONOS-TOYCAR | verified_licence_discovered_only | verified_in_source_readme | not_downloaded |
| CAND-KHRONOS-GEARBOXASSY | unverified_reference | unverified_no_licence_statement_in_readme | not_downloaded |
| CAND-KHRONOS-2CYLINDERENGINE | unverified_reference | unverified_no_licence_statement_in_readme | not_downloaded |
| CAND-SKETCHFAB-ENGINE-ASSEMBLY | unverified_reference | per_model_unverified | not_downloaded |
| CAND-SKETCHFAB-ECU | unverified_reference | per_model_unverified | not_downloaded |
| CAND-SKETCHFAB-MAF-SENSOR | unverified_reference | per_model_unverified | not_downloaded |
| CAND-SKETCHFAB-COILOVER | unverified_reference | per_model_unverified | not_downloaded |
| CAND-SKETCHFAB-BRAKE-CALIPER | unverified_reference | per_model_unverified | not_downloaded |

## Missing diagnostic evidence

- No asset in the diagnostic set carries an OEM part number (0 of 1054).
- No asset has a documented compatible vehicle list (0 of 1054); compatibility state is C (generic visual only).
- No asset metadata contains a sensor measurement, connector pinout or service-limit record.
- The library has no dedicated MAF, MAP, O2/lambda, coolant-temperature, intake-temperature, throttle-position, knock, crank/cam position, wheel-speed or fuel-pressure sensor assets.
- There is no dedicated transmission control module (TCM), ABS module, idle air control valve or EVAP purge valve asset.

## Limits

- Usefulness is a name/category heuristic for visual explanation; it is not a statement that an asset is accurate or suitable for a specific vehicle.
- All compatibility states are C (no OEM part number, no documented fitment).
- Discovered candidates have sha256 null and validation_status not_downloaded.
