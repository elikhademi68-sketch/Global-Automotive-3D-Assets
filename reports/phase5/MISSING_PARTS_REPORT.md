# Missing parts report (generated)

Source: `data/discovery/missing_parts_candidates.json` (scan of the approved SimReady mirror).
Candidates are file names from the directory listing: none was downloaded, so its licence,
SHA-256 and geometry are not verified and nothing was acquired in Phase 5.

| Scan measure | Value |
| --- | --- |
| GLB files in glb/ | 2595 |
| Files under mapped prefixes | 0 |
| Files under excluded prefixes | 0 |
| Unclassified files | 2595 |
| Unclassified prefixes | 192 |
| Probe pages read | 3 |

## Candidate groups

| Group | Candidates | Rule |
| --- | --- | --- |
| Fasteners (bolts, nuts, washers, screws, clips, brackets, connectors, rivets, studs, clamps) | 27 | token in FASTENER_TOKENS unless the name is a windshield-washer system part |
| AC compressor | 0 | name has a 'compressor' token and an air/ac/condition token |
| Condenser | 0 | name has a 'condenser' token |
| Evaporator | 0 | name has an 'evaporator' token |
| Blower motor | 0 | name has a 'blower' token |
| Expansion valve | 0 | name has both 'expansion' and 'valve' tokens |
| Wiring harness | 0 | name has a 'harness' token, or 'wiring'/'wire' with 'harness' |
| EV inverter | 0 | name has an 'inverter' token |
| CVT transmission | 0 | name has a 'cvt' token, or 'continuously' with 'variable' |
| Torque converter | 0 | name has both 'torque' and 'converter' tokens |

### Fasteners (bolts, nuts, washers, screws, clips, brackets, connectors, rivets, studs, clamps)

| Candidate id | Prefix | Bytes | Prefix in plan | Dataset licence | File licence verified | Downloaded |
| --- | --- | --- | --- | --- | --- | --- |
| equipment_parts_washer_rotary_a01 | equipment | 3233248 | no | CC-BY-4.0 | no | no |
| tool_clamp_c01 | tool | 2205036 | no | CC-BY-4.0 | no | no |
| equipment_parts_washer_cabinet_b01 | equipment | 1936320 | no | CC-BY-4.0 | no | no |
| equipment_parts_washer_manual_c01 | equipment | 1401228 | no | CC-BY-4.0 | no | no |
| hardware_bracket_smallCorner_a01 | hardware | 814520 | no | CC-BY-4.0 | no | no |
| testingTool_multimeter_clamp_b01 | testingtool | 682736 | no | CC-BY-4.0 | no | no |
| hardware_screw_99_physics_a01 | hardware | 388500 | no | CC-BY-4.0 | no | no |
| factory_bolt_m04_tight | factory | 360068 | no | CC-BY-4.0 | no | no |
| factory_bolt_m04_loose | factory | 355148 | no | CC-BY-4.0 | no | no |
| screw_high_res | screw | 338552 | no | CC-BY-4.0 | no | no |
| factory_bolt_m20_tight | factory | 317500 | no | CC-BY-4.0 | no | no |
| instrument_bone_clamp_b01 | instrument | 315132 | no | CC-BY-4.0 | no | no |
| instrument_clamp_a01 | instrument | 274884 | no | CC-BY-4.0 | no | no |
| factory_bolt_m8_tight | factory | 186556 | no | CC-BY-4.0 | no | no |
| factory_bolt_m8_loose | factory | 183196 | no | CC-BY-4.0 | no | no |
| factory_nut_m20_tight | factory | 141692 | no | CC-BY-4.0 | no | no |
| factory_nut_m20_loose | factory | 134240 | no | CC-BY-4.0 | no | no |
| factory_nut_m8_loose | factory | 126484 | no | CC-BY-4.0 | no | no |
| factory_nut_m8_tight | factory | 118304 | no | CC-BY-4.0 | no | no |
| factory_nut_m16_loose | factory | 115120 | no | CC-BY-4.0 | no | no |

## Unclassified prefixes

| Prefix | Files | Bytes | Example ids |
| --- | --- | --- | --- |
| food | 531 | 146104036 | food_beverage_beerBottle_a01, food_beverage_beerBottle_b01, food_beverage_beerBottle_c01, food_beverage_beerBottle_e01, food_beverage_beerBottle_f01 |
| kitchenware | 179 | 32508016 | kitchenware_bowl_b01, kitchenware_bowl_c01, kitchenware_bowl_d01, kitchenware_bowl_e01, kitchenware_bowl_f01 |
| box | 154 | 68337652 | box_blue_a01, box_cardboard_a01, box_cardboard_a02, box_cardboard_a03, box_cardboard_b01 |
| handtool | 97 | 57351888 | handTool_air_ratchet_a01, handTool_air_ratchet_b01, handTool_air_ratchet_c01, handTool_breakerBar_long_a01, handTool_extension_bar_a01 |
| consumable | 77 | 83843124 | consumable_absorbent_pad_stack_a01, consumable_absorbent_roll_b01, consumable_additive_dpf_cleaner_a01, consumable_additive_egr_cleaner_a01, consumable_additive_oil_smoke_stop_a01 |
| paint | 68 | 39802500 | paint_container_bottle_blue_a01, paint_container_bottle_blue_a02, paint_container_bottle_blue_a03, paint_container_bottle_blue_a04, paint_container_bottle_green_a01 |
| bodypart | 67 | 118863332 | bodyPart_boot_lid_a01, bodyPart_boot_lid_b01, bodyPart_boot_lid_c01, bodyPart_bumper_front_a01, bodyPart_bumper_front_c01 |
| pallet | 64 | 94184392 | pallet_a01, pallet_assembly_a02, pallet_assembly_a03, pallet_assembly_a05, pallet_assembly_a06 |
| equipment | 59 | 318690700 | equipment_3d_printer_a01, equipment_3d_printer_b01, equipment_airCompressor_a01, equipment_airCompressor_b01, equipment_airDryer_a01 |
| servicetool | 57 | 134697980 | serviceTool_ac_recharge_recovery_machine_a01, serviceTool_ac_recharge_recovery_machine_b01, serviceTool_ac_recharge_recovery_machine_c01, serviceTool_brakeCaliper_pistonWindBackKit_a01, serviceTool_brake_lathe_a01 |
| enginecomponent | 52 | 57088544 | engineComponent_belt_serpentine_a01, engineComponent_belt_tensioner_a01, engineComponent_camshaft_a01, engineComponent_camshaft_b01, engineComponent_crankshaft_b01 |
| container | 44 | 20449044 | container_black_c04, container_bottle_clay_a01, container_bottle_glass_a01, container_can_tin_open_a01, container_can_tin_open_a02 |
| instrument | 38 | 5433464 | instrument_adams_pliers_b01, instrument_artery_forceps_b01, instrument_artery_forceps_curved_b01, instrument_bipolar_dissecting_scissors_a01, instrument_bone_clamp_b01 |
| stationery | 36 | 12809056 | stationery_chalk_stick_a01, stationery_chalk_stick_a02, stationery_chalk_stick_a03, stationery_chalk_stick_a04, stationery_chalk_stick_a05 |
| crate | 29 | 19740412 | crate_black_a02, crate_black_a08, crate_black_a14, crate_blue_a01, crate_blue_a02 |
| cleaning | 28 | 11975380 | cleaning_abrasivePowder_a01, cleaning_barSoap_a01, cleaning_barSoap_b01, cleaning_barSoap_c01, cleaning_barSoap_d01 |
| misc | 28 | 10681592 | misc_basket_plastic_a01, misc_boards_wooden_a01, misc_boards_wooden_a02, misc_bottle_corked_a01, misc_cube_3in_a01 |
| sign | 25 | 5256240 | sign_floor_movable_a01, sign_hospital_board_a01, sign_hospital_board_b01, sign_hospital_board_b02, sign_hospital_doNotEnter_a01 |
| testingtool | 25 | 83886196 | testingTool_advanced_code_reader_a01, testingTool_advanced_code_reader_b01, testingTool_alignment_machine_a01, testingTool_battery_analyzer_a01, testingTool_battery_analyzer_b01 |
| cabinet | 23 | 40890576 | cabinet_drum_flammable_a02, cabinet_file_a01, cabinet_file_a02, cabinet_file_a03, cabinet_file_a04 |
| rack | 22 | 193111464 | rack_bulk_storage_a03, rack_composition_a04, rack_composition_a05, rack_composition_a06, rack_composition_a08 |
| suspension | 22 | 33784688 | suspension_coilover_front_remoteReservoir_b01, suspension_coilover_rear_b01, suspension_controlArm_upper_a01, suspension_control_arm_link_left_a01, suspension_control_arm_link_right_a01 |
| vehiclesupport | 22 | 77596972 | vehicleSupport_axle_differential_stand_a01, vehicleSupport_axle_differential_stand_b01, vehicleSupport_axle_differential_stand_c01, vehicleSupport_axle_differential_stand_d01, vehicleSupport_floor_jack_a01 |
| powertool | 20 | 37066924 | powerTool_cutting_tool_a01, powerTool_cutting_tool_b01, powerTool_cutting_tool_c01, powerTool_cutting_tool_d01, powerTool_cutting_tool_e01 |
| storage | 20 | 41443448 | storage_basket_fruitHanger_a01, storage_basket_plastic_a01, storage_basket_plastic_mini_a01, storage_box_a01, storage_box_b01 |
| dishware | 18 | 2929144 | dishware_bowl_a01, dishware_cup_paper_a01, dishware_cup_paper_stacked_a01, dishware_cup_tea_a01, dishware_glass_8oz_a01 |
| lighting | 17 | 19839940 | lighting_candles_tea_a01, lighting_main_light_a01, lighting_main_mount_a01, lighting_overheadLed_hexGrid_a01, lighting_overheadLed_hexGrid_a02 |
| tape | 17 | 2375572 | tape_clear_a01, tape_clear_a02, tape_dispenser_a02, tape_dispenser_a03, tape_safety_white_2m10cm_b01 |
| interiorpart | 16 | 35934764 | interiorPart_armrest_assembly_a01, interiorPart_armrest_assembly_b01, interiorPart_armrest_assembly_c01, interiorPart_armrest_assembly_d01, interiorPart_bucket_seat_c01 |
| decor | 15 | 2520608 | decor_candle_a01, decor_candle_b01, decor_candle_c01, decor_candle_d01, decor_candle_e01 |
| drivetrain | 15 | 37677680 | drivetrain_axle_shaft_a01, drivetrain_axle_shaft_b01, drivetrain_axle_shaft_d01, drivetrain_clutch_plate_a01, drivetrain_differential_a01 |
| factory | 15 | 2586524 | factory_bolt_m04_loose, factory_bolt_m04_tight, factory_bolt_m20_tight, factory_bolt_m8_loose, factory_bolt_m8_tight |
| structure | 15 | 17802796 | structure_beam_a01, structure_beam_center_a01, structure_beam_center_a02, structure_beam_center_a03, structure_beam_center_a04 |
| coolingsystem | 14 | 38880808 | coolingSystem_coolant_reservoir_tank_a01, coolingSystem_coolant_reservoir_tank_c01, coolingSystem_coolant_reservoir_tank_e01, coolingSystem_fan_shroud_a01, coolingSystem_fan_shroud_b01 |
| drum | 14 | 6480844 | drum_fiber_a02, drum_fiber_a04, drum_fiber_a05, drum_plastic_black_a05, drum_plastic_blue_a01 |
| fixture | 13 | 14750620 | fixture_cabinet_a01, fixture_cabinet_b01, fixture_cabinet_d01, fixture_counter_a01, fixture_faucet_singleLever_a01 |
| fuelsystem | 13 | 18179396 | fuelSystem_carburetor_a01, fuelSystem_fuel_injector_a01, fuelSystem_fuel_injector_b01, fuelSystem_fuel_injector_c01, fuelSystem_fuel_pump_assembly_b01 |
| ladder | 13 | 17316028 | ladder_extention_fiberglass_a03, ladder_multiPurpose_aluminium_a03, ladder_multiPurpose_aluminium_a05, ladder_rolling_yellow_a02, ladder_step_aluminium_a06 |
| ppe | 13 | 13297232 | ppe_eyeProtection_goggles_a01, ppe_eyeProtection_safetyGlasses_a01, ppe_faceProtection_faceShield_a01, ppe_gloves_chemical_a01, ppe_gloves_cloth_a01 |
| trolley | 13 | 20946480 | trolley_catering_a01, trolley_catering_b01, trolley_cleaning_a01, trolley_cleaning_b01, trolley_emergency_a01 |
| brakesystem | 12 | 12291592 | brakeSystem_brake_booster_a01, brakeSystem_brake_booster_b01, brakeSystem_brake_master_cylinder_a01, brakeSystem_brake_master_cylinder_b01, brakeSystem_brake_pad_a01 |
| cart | 12 | 31715244 | cart_computer_a01, cart_equipment_diagnostic_a01, cart_luggage_platform_a01, cart_medical_utility_a01, cart_medical_utility_a02 |
| computer | 12 | 7157352 | computer_desktop_tower_a01, computer_keyboard_a01, computer_monitor_office_a01, computer_mouse_office_b01, computer_printer_barcode_a01 |
| electricalsystem | 12 | 29619448 | electricalSystem_alternator_a01, electricalSystem_alternator_c01, electricalSystem_alternator_d01, electricalSystem_battery_a01, electricalSystem_battery_c01 |
| safety | 12 | 18096948 | safety_eyewashStation_combo_shower_a01, safety_eyewashStation_stand_selfContained_a01, safety_firstAidCabinet_wallMounted_a01, safety_firstAidKit_box_plastic_a01, safety_firstAidKit_case_plastic_a01 |
| steeringsystem | 12 | 22264104 | steeringSystem_power_steering_pump_a01, steeringSystem_power_steering_pump_b01, steeringSystem_power_steering_pump_c01, steeringSystem_power_steering_pump_d01, steeringSystem_steering_gearbox_a01 |
| device | 11 | 11741080 | device_blood_pressure_monitor_a01, device_catheter_positioning_system_a01, device_endoscope_a01, device_endoscopy_system_b01, device_inhaler_a01 |
| medicine | 11 | 2091148 | medicine_a03, medicine_b01, medicine_b02, medicine_b03, medicine_b04 |
| tool | 11 | 16061116 | tool_clamp_c01, tool_cutting_hobbyknife_a01, tool_hammer_a01, tool_hammer_a02, tool_hammer_a03 |
| toy | 11 | 820148 | toy_marble_a01, toy_marble_a02, toy_marble_a03, toy_marble_a04, toy_marble_a05 |
| utensil | 11 | 2645472 | utensil_fork_wooden_b01, utensil_spatula_silicone_a01, utensil_spatula_silicone_b01, utensil_spatula_silicone_c01, utensil_spatula_silicone_d01 |
| blinds | 10 | 26349680 | blinds_window_2m_closed_a01, blinds_window_2m_closed_a02, blinds_window_2m_closed_a03, blinds_window_2m_open_a01, blinds_window_2m_open_a02 |
| exhaustsystem | 10 | 15578512 | exhaustSystem_catalytic_converter_c01, exhaustSystem_catalytic_converter_d01, exhaustSystem_exhaust_assembly_a01, exhaustSystem_exhaust_assembly_b01, exhaustSystem_exhaust_manifold_c01 |
| pail | 10 | 1996212 | pail_closedHead_blue_a01, pail_closedHead_natural_a01, pail_plastic_green_a02, pail_plastic_red_a02, pail_plastic_yellow_a02 |
| screen | 10 | 36040296 | screen_hospital_a01, screen_hospital_b01, screen_hospital_b02, screen_hospital_b03, screen_hospital_b04 |
| utensils | 10 | 1601952 | utensils_scissors_a01, utensils_scissors_b01, utensils_scissors_c01, utensils_scissors_e01, utensils_scissors_f01 |
| airsystem | 9 | 11685648 | airSystem_air_filter_a01, airSystem_air_filter_box_a01, airSystem_air_filter_box_c01, airSystem_air_filter_box_d01, airSystem_air_filter_c01 |
| chair | 9 | 55398792 | chair_hospital_a01, chair_hospital_b01, chair_hospital_b02, chair_hospital_b03, chair_office_amf_black_a01 |
| lamp | 9 | 4510200 | lamp_ceiling_1m_rectangle_a01, lamp_ceiling_1m_rectangle_a02, lamp_ceiling_50cm_square_a01, lamp_ceiling_50cm_square_a02, lamp_ceiling_corner_a01 |
| monitor | 9 | 7267536 | monitor_a01, monitor_a02, monitor_a03, monitor_b01, monitor_c01 |

… 132 more prefixes in the data file.

## Next steps for a candidate

1. Download the file through an acquisition source entry (with its budget), then record
   SHA-256, geometry validation, duplicate check and the exact licence with its evidence.
2. Only after that does it become a stored asset; a file name is never evidence of a licence.
