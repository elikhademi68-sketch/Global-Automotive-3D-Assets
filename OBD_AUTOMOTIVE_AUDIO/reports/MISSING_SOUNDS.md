# Missing Sounds Report

Generated: 2026-12-18T12:08:47Z

Taxonomy sounds with no stored recording: 154 of 175.

## 01_ENGINE_NORMAL — 7 missing

- `cold_engine_start` — Cold engine start (component: Engine_Start; queries: cold engine start, cold start car engine)
- `warm_engine_start` — Warm engine start (component: Engine_Start; queries: warm engine start, warm start car engine)
- `high_rpm_idle` — High RPM idle (component: Engine_Idle; queries: high rpm idle, fast idle car engine)
- `engine_deceleration` — Engine deceleration (component: Engine_Revving; queries: engine deceleration, car engine slowing down)
- `engine_under_load` — Engine under load (component: Engine_Revving; queries: engine under load, car engine load)
- `engine_shutdown` — Engine shutdown (component: Engine_Revving; queries: car engine shut down, engine turning off)
- `engine_vibration` — Engine vibration and resonance (component: Engine_Vibration; queries: engine vibration, car engine resonance)

## 02_ENGINE_FAILURES — 26 missing

- `rough_idle` — Rough idle (component: Engine_Idle_Fault; queries: rough idle engine, engine rough idle)
- `engine_misfire` — Misfiring engine (component: Misfire_Detonation; queries: engine misfire, car misfiring)
- `engine_knocking` — Engine knocking (component: Misfire_Detonation; queries: engine knocking, engine knock sound)
- `pinging_detonation` — Pinging / detonation (component: Misfire_Detonation; queries: engine pinging, engine detonation)
- `rod_knock` — Rod knock (component: Bearing_Fault; queries: rod knock, connecting rod knock)
- `crankshaft_bearing_noise` — Crankshaft bearing noise (component: Bearing_Fault; queries: crankshaft bearing noise, main bearing knock)
- `engine_bearing_failure` — Engine bearing failure (component: Bearing_Fault; queries: engine bearing failure, engine bearing noise)
- `lifter_noise` — Lifter noise (component: Valvetrain_Fault; queries: lifter noise, hydraulic lifter tick)
- `valve_train_fault` — Valve train faults (component: Valvetrain_Fault; queries: valve train noise, valve train fault)
- `timing_chain_rattle` — Timing chain rattle (component: Timing_Fault; queries: timing chain rattle, timing chain noise)
- `timing_chain_problem` — Timing chain problems (component: Timing_Fault; queries: timing chain problem, timing chain failure)
- `timing_belt_damage` — Timing belt damage / noise (component: Timing_Fault; queries: timing belt noise, timing belt damage)
- `piston_slap` — Piston slap (component: Cylinder_Compression_Fault; queries: piston slap, piston slap sound)
- `worn_piston_rings` — Worn piston rings (component: Cylinder_Compression_Fault; queries: worn piston rings, piston ring noise)
- `worn_cylinder_components` — Worn cylinder components (component: Cylinder_Compression_Fault; queries: cylinder wear noise, worn cylinder engine)
- `compression_problem` — Engine compression problems (component: Cylinder_Compression_Fault; queries: engine compression problem, low compression engine)
- `injector_ticking` — Injector ticking / malfunction (component: Fuel_Intake_Fault; queries: injector ticking, fuel injector noise)
- `fuel_pump_noise` — Fuel pump noise (component: Fuel_Intake_Fault; queries: fuel pump noise, fuel pump whining)
- `vacuum_leak` — Vacuum leak (component: Fuel_Intake_Fault; queries: vacuum leak, vacuum leak sound)
- `intake_leak` — Intake leak (component: Fuel_Intake_Fault; queries: intake leak, intake manifold leak)
- `low_oil_pressure` — Low oil pressure engine noise (component: Overheat_Oil_Fault; queries: low oil pressure engine noise, low oil pressure sound)
- `engine_overheating` — Overheating-related engine sound (component: Overheat_Oil_Fault; queries: engine overheating sound, overheating engine noise)
- `abnormal_engine_vibration` — Abnormal engine vibration (component: Overheat_Oil_Fault; queries: abnormal engine vibration, engine vibration noise)
- `turbocharger_whine` — Turbocharger whining (component: Forced_Induction_Fault; queries: turbocharger whine, turbo whining)
- `turbo_bearing_failure` — Turbocharger bearing failure (component: Forced_Induction_Fault; queries: turbo bearing failure, turbo bearing noise)
- `supercharger_noise` — Supercharger noise (component: Forced_Induction_Fault; queries: supercharger noise, supercharger rattle)

## 03_ENGINE_COMPONENTS — 7 missing

- `valve_ticking` — Ticking valves (component: Valvetrain; queries: valve ticking, valve tick engine)
- `timing_chain_normal` — Timing chain (fault status not stated) (component: Timing_Components; queries: timing chain sound, timing chain engine)
- `timing_belt_normal` — Timing belt (fault status not stated) (component: Timing_Components; queries: timing belt sound, timing belt engine)
- `camshaft_noise` — Camshaft noise (component: Timing_Components; queries: camshaft noise, camshaft sound)
- `fuel_pump_running` — Fuel pump running (normal) (component: Fuel_System; queries: fuel pump running, fuel pump sound)
- `engine_mount_noise` — Engine mount noise (component: Engine_Mounts; queries: engine mount noise, engine mount knock)
- `serpentine_belt_noise` — Serpentine / accessory belt noise (component: Accessory_Drive; queries: serpentine belt noise, accessory belt squeal)

## 04_TRANSMISSION — 10 missing

- `manual_transmission_shifting` — Manual transmission shifting (component: Manual_Transmission; queries: manual transmission shifting, manual gear shift car)
- `automatic_transmission_shifting` — Automatic transmission shifting (component: Automatic_Transmission; queries: automatic transmission shifting, automatic gear shift sound)
- `cvt_transmission` — CVT transmission sounds (component: Automatic_Transmission; queries: CVT transmission sound, CVT whine car)
- `dual_clutch_transmission` — Dual-clutch transmission sounds (component: Automatic_Transmission; queries: dual clutch transmission sound, DSG gear sound)
- `gear_grinding` — Gear grinding (component: Manual_Transmission; queries: gear grinding, car gear grind)
- `gearbox_whining` — Gearbox whining (component: Transmission_Fault; queries: gearbox whining, transmission whine)
- `transmission_bearing_noise` — Transmission bearing noise (component: Transmission_Fault; queries: transmission bearing noise, gearbox bearing noise)
- `clutch_slipping` — Clutch slipping (component: Clutch_Fault; queries: clutch slipping, slipping clutch sound)
- `clutch_release_bearing_noise` — Clutch release bearing noise (component: Clutch_Fault; queries: clutch release bearing noise, clutch bearing noise)
- `flywheel_rattling` — Flywheel rattling (component: Clutch_Fault; queries: flywheel rattle, flywheel noise)

## 05_DRIVETRAIN — 5 missing

- `differential_whining` — Differential whining (component: Differential; queries: differential whine, rear differential noise)
- `cv_joint_clicking` — CV joint clicking (component: CV_Joints; queries: CV joint clicking, CV joint noise)
- `driveshaft_vibration` — Driveshaft vibration (component: Driveshaft; queries: driveshaft vibration, driveshaft noise)
- `transfer_case_noise` — Transfer case noise (component: Transfer_Case; queries: transfer case noise, transfer case whine)
- `axle_noise` — Axle noise (component: Axles; queries: axle noise, axle whine)

## 06_BRAKES — 8 missing

- `brake_grinding` — Brake grinding (component: Brake_Pad_Fault; queries: brake grinding, grinding brakes)
- `worn_brake_pads` — Worn brake pads (component: Brake_Pad_Fault; queries: worn brake pads sound, brake pad wear noise)
- `rotor_noise` — Rotor noise (component: Brake_Pad_Fault; queries: brake rotor noise, rotor scraping)
- `brake_vibration` — Brake vibration (component: Brake_Pad_Fault; queries: brake vibration, braking vibration car)
- `hydraulic_brake_noise` — Hydraulic brake system noise (component: Hydraulic_Fault; queries: hydraulic brake noise, brake system noise)
- `brake_booster_noise` — Brake booster noise (component: Hydraulic_Fault; queries: brake booster noise, brake booster hiss)
- `abs_activation` — ABS activation (component: ABS; queries: ABS activation, ABS braking sound)
- `parking_brake` — Parking brake sounds (component: Parking_Brake; queries: parking brake sound, handbrake sound)

## 07_SUSPENSION_STEERING — 12 missing

- `shock_absorber_noise` — Shock absorber noise (component: Shock_Absorber; queries: shock absorber noise, shock absorber sound)
- `strut_noise` — Strut noise (component: Struts; queries: strut noise, car strut sound)
- `suspension_knocking` — Suspension knocking (component: Suspension_General; queries: suspension knocking, car suspension noise)
- `ball_joint_noise` — Ball joint noise (component: Ball_Joints; queries: ball joint noise, ball joint clunk)
- `control_arm_bushing_noise` — Control arm bushing noise (component: Control_Arms; queries: control arm bushing noise, bushing creak car)
- `stabilizer_link_noise` — Stabilizer link noise (component: Stabilizer_Links; queries: stabilizer link noise, sway bar link rattle)
- `steering_rack_noise` — Steering rack noise (component: Steering_Rack; queries: steering rack noise, steering rack knock)
- `power_steering_pump_whine` — Power steering pump whining (component: Power_Steering; queries: power steering pump whine, power steering whining)
- `electric_power_steering_noise` — Electric power steering noise (component: Power_Steering; queries: electric power steering noise, EPS steering sound)
- `steering_column_vibration` — Steering column vibration (component: Steering_Column; queries: steering column vibration, steering column noise)
- `suspension_creaking` — Suspension creaking (component: Suspension_General; queries: suspension creaking, car creaking suspension)
- `spring_noise` — Spring noise (component: Springs; queries: spring noise car, coil spring creak)

## 08_ELECTRICAL — 11 missing

- `starter_motor_failure` — Starter motor failure (component: Starting_System; queries: starter motor failure, starter clicking)
- `weak_battery_starting` — Weak battery starting (component: Starting_System; queries: weak battery starting, battery slow crank)
- `battery_relay_clicking` — Battery relay clicking (component: Starting_System; queries: battery relay clicking, relay click car)
- `alternator_bearing_noise` — Alternator bearing noise (component: Alternator; queries: alternator bearing noise, alternator whine)
- `alternator_belt_noise` — Alternator belt noise (component: Alternator; queries: alternator belt noise, alternator belt squeal)
- `electric_window_motor` — Electric window motor (component: Electric_Motors; queries: electric window motor, power window motor sound)
- `wiper_motor` — Wiper motor (component: Electric_Motors; queries: wiper motor sound, windshield wiper motor)
- `fuel_pump_priming` — Fuel pump priming (component: Relays_Electronics; queries: fuel pump priming, fuel pump prime sound)
- `relay_switching` — Relay switching (component: Relays_Electronics; queries: relay switching, relay click sound)
- `electrical_buzzing` — Electrical buzzing (component: Relays_Electronics; queries: electrical buzzing, electrical buzz car)
- `ecu_alerts` — ECU-related audible alerts (component: Relays_Electronics; queries: ECU audible alert, ECU beep)

## 09_EXHAUST — 10 missing

- `normal_exhaust_idle` — Normal exhaust idle (component: Exhaust_Operation; queries: exhaust idle, car exhaust idle)
- `exhaust_acceleration` — Exhaust acceleration (component: Exhaust_Operation; queries: exhaust acceleration, car exhaust rev)
- `exhaust_deceleration` — Exhaust deceleration (component: Exhaust_Operation; queries: exhaust deceleration, engine braking exhaust)
- `exhaust_vibration` — Exhaust vibration (component: Exhaust_Operation; queries: exhaust vibration, exhaust rattle)
- `exhaust_leak` — Exhaust leak (component: Exhaust_Leak; queries: exhaust leak, exhaust leak sound)
- `exhaust_manifold_leak` — Exhaust manifold leak (component: Exhaust_Leak; queries: exhaust manifold leak, manifold tick)
- `catalytic_converter_rattle` — Catalytic converter rattle (component: Exhaust_Components; queries: catalytic converter rattle, catalytic converter noise)
- `damaged_muffler` — Damaged muffler (component: Exhaust_Components; queries: damaged muffler, blown muffler sound)
- `resonator_noise` — Resonator noise (component: Exhaust_Components; queries: resonator noise, exhaust resonator drone)
- `dpf_regeneration` — Diesel particulate filter regeneration (component: Emission_Control; queries: DPF regeneration, diesel particulate filter regeneration)

## 10_TURBO_INTAKE — 10 missing

- `turbo_spool` — Normal turbo spool (component: Turbo_Normal; queries: turbo spool, turbo spooling sound)
- `turbo_whistle` — Turbo whistle (component: Turbo_Normal; queries: turbo whistle, turbo whistle sound)
- `turbo_surge` — Turbo surge (component: Turbo_Fault; queries: turbo surge, compressor surge)
- `compressor_noise` — Turbo compressor noise (component: Turbo_Fault; queries: turbo compressor noise, compressor noise turbo)
- `boost_leak` — Boost leak (component: Turbo_Fault; queries: boost leak, boost leak sound)
- `wastegate_rattle` — Wastegate rattle (component: Turbo_Fault; queries: wastegate rattle, wastegate noise)
- `blow_off_valve` — Blow-off valve sounds (component: Turbo_Normal; queries: blow off valve sound, BOV turbo sound)
- `intake_restriction` — Intake restriction (component: Intake; queries: intake restriction, intake noise restricted)
- `air_filter_restriction` — Air filter restriction (component: Intake; queries: air filter restriction, air filter noise)
- `intercooler_leak` — Intercooler leak (component: Intake; queries: intercooler leak, intercooler hiss)

## 11_COOLING_HVAC — 10 missing

- `radiator_fan` — Radiator fan (component: Cooling_Fan; queries: radiator fan sound, cooling fan car)
- `radiator_fan_failure` — Radiator fan failure (component: Cooling_Fan; queries: radiator fan failure, cooling fan noise)
- `water_pump` — Water pump (component: Coolant_System; queries: water pump sound, water pump noise car)
- `coolant_circulation` — Coolant circulation (component: Coolant_System; queries: coolant circulation, coolant flowing sound)
- `thermostat_abnormal` — Thermostat-related abnormal sound (component: Coolant_System; queries: thermostat noise, thermostat abnormal sound)
- `hvac_compressor` — HVAC compressor (component: HVAC; queries: AC compressor sound, HVAC compressor)
- `ac_clutch_engagement` — AC clutch engagement (component: HVAC; queries: AC clutch engagement, AC clutch click)
- `ac_blower` — AC blower (component: HVAC; queries: AC blower sound, HVAC blower noise)
- `cabin_ventilation` — Cabin ventilation (component: HVAC; queries: cabin ventilation, car vent airflow)
- `heater_fan_bearing_noise` — Heater fan bearing noise (component: HVAC; queries: heater fan bearing noise, heater blower whine)

## 12_TIRES_WHEELS — 3 missing

- `tire_road_noise` — Tire road noise (component: Tire_Road_Noise; queries: tire road noise, car tire noise)
- `uneven_tire_wear_noise` — Uneven tire wear noise (component: Tire_Road_Noise; queries: uneven tire wear noise, tire wear noise)
- `wheel_imbalance_vibration` — Wheel imbalance vibration (component: Wheel_Balance; queries: wheel imbalance vibration, wheel vibration car)

## 13_BODY_INTERIOR — 8 missing

- `wind_noise` — Wind noise (component: Wind_Noise; queries: car wind noise, wind noise car window)
- `door_seal_leak` — Door seal leaks (component: Wind_Noise; queries: door seal leak, door seal wind noise)
- `body_panel_rattling` — Body panel rattling (component: Body_Rattle; queries: body panel rattle, panel rattling car)
- `dashboard_rattling` — Dashboard rattling (component: Body_Rattle; queries: dashboard rattle, dash rattle car)
- `interior_trim_vibration` — Interior trim vibration (component: Body_Rattle; queries: interior trim vibration, trim rattle car)
- `cabin_squeaks_rattles` — Cabin squeaks and rattles (component: Body_Rattle; queries: cabin squeak, car interior rattle)
- `sunroof_noise` — Sunroof noise (component: Sunroof; queries: sunroof noise, sunroof rattle)
- `window_regulator_noise` — Window regulator noise (component: Window_Regulator; queries: window regulator noise, power window noise)

## 14_WARNING_ALERTS — 11 missing

- `check_engine_alert` — Check engine alert (component: Chimes; queries: check engine alert, check engine chime)
- `parking_sensors` — Parking sensors (component: Parking_Sensors; queries: parking sensor beep, parking sensor sound)
- `reverse_warning` — Reverse warning (component: Reverse_Warning; queries: reverse warning beep, reverse sensor sound)
- `collision_warning` — Collision warnings (component: Driver_Assist_Alerts; queries: collision warning sound, forward collision alert)
- `lane_departure` — Lane departure alerts (component: Driver_Assist_Alerts; queries: lane departure warning, lane assist beep)
- `abs_warning_alert` — ABS warning (component: Chimes; queries: ABS warning sound, ABS alert beep)
- `low_fuel_alert` — Low fuel alerts (component: Chimes; queries: low fuel alert, low fuel chime)
- `door_open_warning` — Door open warnings (component: Chimes; queries: door open warning, door ajar chime)
- `key_detection_alert` — Key detection alerts (component: Chimes; queries: key detection alert, key in ignition chime)
- `hybrid_ev_warning` — Hybrid and EV warning sounds (component: Hybrid_EV_Warning; queries: hybrid warning sound, EV warning chime)
- `instrument_cluster_startup` — Instrument cluster startup sounds (component: Chimes; queries: instrument cluster startup, car startup chime)

## 15_HYBRID_EV — 10 missing

- `electric_motor_startup` — Electric motor startup (component: Electric_Motor; queries: electric car startup, EV startup sound)
- `electric_motor_acceleration` — Electric motor acceleration (component: Electric_Motor; queries: electric car acceleration, EV motor whine)
- `regenerative_braking_sound` — Regenerative braking (component: Electric_Motor; queries: regenerative braking sound, EV regen braking)
- `inverter_whine` — Inverter whine (component: Inverter; queries: inverter whine, EV inverter noise)
- `high_voltage_cooling_pump` — High-voltage cooling pump (component: EV_Cooling; queries: high voltage cooling pump, EV coolant pump)
- `battery_cooling_fan` — Battery cooling fan (component: EV_Cooling; queries: battery cooling fan, EV battery fan)
- `ev_drivetrain_vibration` — Electric drivetrain vibration (component: EV_Drivetrain; queries: EV drivetrain vibration, electric drivetrain noise)
- `ev_pedestrian_warning` — EV pedestrian warning sounds (component: Pedestrian_Warning; queries: EV pedestrian warning, electric car pedestrian alert)
- `charging_system_sound` — Charging system sounds (component: Charging; queries: EV charging sound, electric car charging)
- `charging_connector_alert` — Charging connector alerts (component: Charging; queries: charging connector alert, EV plug alert)

## 16_ENVIRONMENTAL — 6 missing

- `vehicle_pass_by` — Vehicle pass-by (component: Traffic_Ambience; queries: car pass by, car drive by sound)
- `highway_traffic` — Highway traffic (component: Traffic_Ambience; queries: highway traffic sound, freeway traffic)
- `parking_lot_ambience` — Parking lot ambience (component: Parking_Lot; queries: parking lot ambience, parking garage ambience)
- `idling_traffic` — Idling in traffic (component: Traffic_Ambience; queries: idling in traffic, traffic jam idling)
- `car_horn_traffic` — Horn in traffic (component: Traffic_Ambience; queries: traffic horn, street car horn)
- `wet_road_tire_noise` — Wet road tire noise (component: Wet_Road; queries: wet road tires, rain road vehicle)
