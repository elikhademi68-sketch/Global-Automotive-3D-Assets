# Dataset Readiness Report

Generated: 2026-12-18T15:07:14Z

No model has been trained; this report only measures whether the collected audio is suitable for future sound classification, anomaly detection, engine/component fault recognition and audio similarity search.

## Class distribution

| Class | Recordings | Share |
| --- | --- | --- |
| normal_operation | 50 | 78.1% |
| suspected_fault | 4 | 6.2% |
| confirmed_fault | 0 | 0.0% |
| unknown | 10 | 15.6% |
| synthetic | 0 | 0.0% |

## Normal vs abnormal

| Group | Recordings |
| --- | --- |
| Normal operating recordings | 50 |
| Suspected / confirmed abnormal recordings | 4 |
| Unknown / unlabelled | 10 |
| Synthetic / recreated | 0 |

## Fault category coverage

| Fault taxonomy sound | Fault type | Recordings | Classification |
| --- | --- | --- | --- |
| Engine vibration and resonance | engine_vibration | 0 | missing |
| Rough idle | rough_idle | 0 | missing |
| Failed / false engine start attempt | engine_start_failure | 1 | suspected_fault |
| Misfiring engine | misfire | 0 | missing |
| Engine knocking | engine_knock | 0 | missing |
| Pinging / detonation | pinging_detonation | 0 | missing |
| Rod knock | rod_knock | 0 | missing |
| Crankshaft bearing noise | crankshaft_bearing_noise | 0 | missing |
| Engine bearing failure | engine_bearing_failure | 0 | missing |
| Lifter noise | lifter_noise | 0 | missing |
| Valve train faults | valve_train_fault | 0 | missing |
| Timing chain rattle | timing_chain_rattle | 0 | missing |
| Timing chain problems | timing_chain_problem | 0 | missing |
| Timing belt damage / noise | timing_belt_damage | 0 | missing |
| Piston slap | piston_slap | 0 | missing |
| Worn piston rings | worn_piston_rings | 0 | missing |
| Worn cylinder components | worn_cylinder_components | 0 | missing |
| Engine compression problems | compression_problem | 0 | missing |
| Injector ticking / malfunction | injector_ticking | 0 | missing |
| Fuel pump noise | fuel_pump_noise | 0 | missing |
| Vacuum leak | vacuum_leak | 0 | missing |
| Intake leak | intake_leak | 0 | missing |
| Low oil pressure engine noise | low_oil_pressure | 0 | missing |
| Overheating-related engine sound | engine_overheating | 0 | missing |
| Abnormal engine vibration | abnormal_engine_vibration | 0 | missing |
| Turbocharger whining | turbocharger_whine | 0 | missing |
| Turbocharger bearing failure | turbo_bearing_failure | 0 | missing |
| Supercharger noise | supercharger_noise | 0 | missing |
| Gear grinding | gear_grinding | 1 | suspected_fault |
| Gearbox whining | gearbox_whine | 0 | missing |
| Transmission bearing noise | transmission_bearing_noise | 0 | missing |
| Clutch slipping | clutch_slipping | 0 | missing |
| Clutch release bearing noise | clutch_release_bearing_noise | 0 | missing |
| Flywheel rattling | flywheel_rattling | 0 | missing |
| Differential whining | differential_whine | 0 | missing |
| CV joint clicking | cv_joint_clicking | 0 | missing |
| Driveshaft vibration | driveshaft_vibration | 0 | missing |
| Transfer case noise | transfer_case_noise | 0 | missing |
| Brake squealing | brake_squeal | 1 | suspected_fault |
| Brake grinding | brake_grinding | 0 | missing |
| Worn brake pads | worn_brake_pads | 0 | missing |
| Rotor noise | rotor_noise | 0 | missing |
| Brake vibration | brake_vibration | 0 | missing |
| Brake booster noise | brake_booster_noise | 0 | missing |
| Shock absorber noise | shock_absorber_noise | 0 | missing |
| Strut noise | strut_noise | 0 | missing |
| Suspension knocking | suspension_knocking | 0 | missing |
| Ball joint noise | ball_joint_noise | 0 | missing |
| Control arm bushing noise | control_arm_bushing_noise | 0 | missing |
| Stabilizer link noise | stabilizer_link_noise | 0 | missing |
| Steering rack noise | steering_rack_noise | 0 | missing |
| Power steering pump whining | power_steering_pump_whine | 0 | missing |
| Steering column vibration | steering_column_vibration | 0 | missing |
| Suspension creaking | suspension_creaking | 1 | suspected_fault |
| Spring noise | spring_noise | 0 | missing |
| Starter motor failure | starter_failure | 0 | missing |
| Weak battery starting | weak_battery | 0 | missing |
| Alternator bearing noise | alternator_bearing_noise | 0 | missing |
| Alternator belt noise | alternator_belt_noise | 0 | missing |
| Electrical buzzing | electrical_buzzing | 0 | missing |
| Exhaust vibration | exhaust_vibration | 0 | missing |
| Exhaust leak | exhaust_leak | 0 | missing |
| Exhaust manifold leak | exhaust_manifold_leak | 0 | missing |
| Catalytic converter rattle | catalytic_converter_rattle | 0 | missing |
| Damaged muffler | damaged_muffler | 0 | missing |
| Resonator noise | resonator_noise | 0 | missing |
| Turbo surge | turbo_surge | 0 | missing |
| Turbo compressor noise | compressor_noise | 0 | missing |
| Boost leak | boost_leak | 0 | missing |
| Wastegate rattle | wastegate_rattle | 0 | missing |
| Intercooler leak | intercooler_leak | 0 | missing |
| Radiator fan failure | radiator_fan_failure | 0 | missing |
| Thermostat-related abnormal sound | thermostat_abnormal | 0 | missing |
| Heater fan bearing noise | heater_fan_bearing_noise | 0 | missing |
| Uneven tire wear noise | uneven_tire_wear_noise | 0 | missing |
| Wheel imbalance vibration | wheel_imbalance_vibration | 0 | missing |
| Wheel bearing noise / failure | wheel_bearing_failure | 1 | unknown |
| Door seal leaks | door_seal_leak | 0 | missing |
| Body panel rattling | body_panel_rattling | 0 | missing |
| Dashboard rattling | dashboard_rattling | 0 | missing |
| Interior trim vibration | interior_trim_vibration | 0 | missing |
| Cabin squeaks and rattles | cabin_squeaks_rattles | 0 | missing |
| Sunroof noise | sunroof_noise | 0 | missing |
| Window regulator noise | window_regulator_noise | 0 | missing |

## Vehicle type coverage

| Engine type | Recordings |
| --- | --- |
| not stated | 55 |
| diesel (tag) | 3 |
| diesel (title and tag) | 2 |
| electric (title and tag) | 1 |
| petrol (tag gasoline) | 1 |
| diesel (dCi135) | 1 |
| petrol V8 (tag) | 1 |

- Vehicle makes present: 14 (BMW, Ford, Honda, Jaguar, Kia, Lamborghini, Maserati, Mitsubishi, Opel, Porsche, Renault, Subaru, Toyota, Volkswagen)
- Vehicle models present: 16 (BMW M5 Competition, Ford Edge, Ford LTL 9000, Ford Sierra RS Cosworth, Jaguar E-Type, Kia Stinger GT, Lamborghini Countach, Maserati GranTurismo, Maserati Levante GTS, Mitsubishi i-MiEV, Opel Astra, Porsche Cayman, Renault Grand Scenic, Renault Master, Subaru Impreza WRX, Volkswagen Transporter)

## Recording quality

| Metric | Value |
| --- | --- |
| Lossless originals | 2 |
| Lossy originals | 62 |
| Recordings with waveform preview | 64 |
| Recordings with spectrogram preview | 64 |
| Recordings with SHA-256 verified | 64 |

## Metadata completeness

- Required metadata fields tracked: 25
- Recordings missing attribution text despite an attribution licence: 0
- Unknown values remain null; the fill rates for every field are in `QUALITY_REPORT.md`.

## Duplicate and licence reports

- Duplicate records: 0 (see `DUPLICATES_REPORT.md`).
- Licences present: CC0-1.0 (34), CC-BY-3.0 (15), CC-BY-4.0 (11), Public-Domain (2), CC-BY-SA-4.0 (2).
- Stored recordings on non-commercial licences: 0.

## Missing categories

| Category | Status |
| --- | --- |
| 01_ENGINE_NORMAL | populated |
| 02_ENGINE_FAILURES | populated |
| 03_ENGINE_COMPONENTS | populated |
| 04_TRANSMISSION | populated |
| 05_DRIVETRAIN | missing |
| 06_BRAKES | populated |
| 07_SUSPENSION_STEERING | populated |
| 08_ELECTRICAL | populated |
| 09_EXHAUST | populated |
| 10_TURBO_INTAKE | populated |
| 11_COOLING_HVAC | populated |
| 12_TIRES_WHEELS | populated |
| 13_BODY_INTERIOR | populated |
| 14_WARNING_ALERTS | populated |
| 15_HYBRID_EV | populated |
| 16_ENVIRONMENTAL | populated |
