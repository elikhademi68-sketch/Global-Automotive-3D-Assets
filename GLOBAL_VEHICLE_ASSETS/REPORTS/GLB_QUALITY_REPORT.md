# GLB Quality Report

Generated: 2026-12-22T19:28:58Z

## Quality classes

- A — Engineering-grade: real production vehicle, all strict exterior checks passed and high named-part/material detail.
- B — Manufacturer-grade detailed: real production vehicle, all strict exterior checks passed with multi-part/material detail.
- C — Complete visual exterior: real production vehicle with all strict Complete exterior checks passed.
- D — Generic/approximate, partial real, or concept: never counted as Complete exterior real coverage.

- A: **1** (new: 1)
- B: **0** (new: 0)
- C: **139** (new: 0)
- D: **299** (new: 11)
- Strict-reverified Complete real assets: **3**

Strict Complete exterior checks cover: GLB container validity, geometry validity, >=1,000 triangles, plausible car bounding box, vehicle scale, positive dimensions, body part, wheels/tyres, major exterior parts, textures or materials, and render-performance budget. Interior/engine/gearbox accuracy is NOT required for Complete exterior and is tracked separately in `mechanical_completeness`.

## Phase 3 new models in detail

### Ferrari 458 Italia — `real-github-mrdoob-threejs-ferrari-458-italia`
- Classification: COMPLETE_REAL_VEHICLE; quality class: A; quality grade: good; exterior: complete_exterior
- Triangles: 358788; meshes: 51; materials: 17; textures: 0; images: 0; bytes: 1681572
- GLB generator: FBX2glTF; glTF version: 2.0
- Strict Complete exterior checks failed: none
- Named parts: trim, steering_trim, lights_red, brakes, steering_red_lights, plastic_gray, metal, wheel, rim_rr, brake, brake, wheel, rim_rl, rim_fl, brake, wheel, brake, wheel, rim_fr, steering_metal, lights, leds, leather, steering_leather, interior_light, nuts, nuts, nuts, nuts, steering_column, grills, wipers, tire, tire, tire, tire, glass, chrome, carpet, carbon_fibre_trim
- Mechanical completeness (tracked separately): separated groups = interior, suspension_brakes, lights_mirrors, wheels_tyres; interior=True; engine bay=False
- SHA-256: `cafe3f48da6797aa9bde75ca768bc5b57db366575fd233e90df186ae988a876e`; asset: `FERRARI_458_ITALIA_YEAR_UNKNOWN_UNSPECIFIED.glb`

### Peugeot 207 — `real-github-esmailkeyhan24-car-showroom-3d-peugeot-207-car`
- Classification: PARTIAL_REAL_VEHICLE; quality class: D; quality grade: good; exterior: partial_exterior
- Triangles: 332825; meshes: 202; materials: 60; textures: 8; images: 5; bytes: 2322224
- GLB generator: Khronos glTF Blender I/O v3.6.27; glTF version: 2.0
- Strict Complete exterior checks failed: bounding_box_plausible_car_size, vehicle_scale_meters, body_parts, wheels_tires, major_exterior_parts
- Named parts: Mesh, Mesh, Mesh, Mesh, Mesh, Mesh, Mesh, Mesh, Mesh, Plane.067, Mesh, Mesh, Mesh, Mesh, Mesh, Mesh, Mesh, Mesh, Mesh, Mesh, Mesh, Mesh, Mesh, Mesh, Mesh, Mesh, Mesh, Mesh, Mesh, Mesh, Plane.014, Cylinder, Mesh, Mesh, Mesh, Mesh, Mesh, Mesh, Plane.097, Text
- Mechanical completeness (tracked separately): separated groups = none; interior=False; engine bay=False
- SHA-256: `e24c1346eb0e9f4401dd4213c9df12e12d4bd813e0a14d0fbc6548af3e13eb37`; asset: `PEUGEOT_207_YEAR_UNKNOWN_UNSPECIFIED_E24C1346.glb`

### Ford Mustang RTR Spec 5 — `concept-github-esmailkeyhan24-car-showroom-3d-ford-mustang-rtr-spec-5-concept`
- Classification: CONCEPT_VEHICLE; quality class: D; quality grade: excellent; exterior: not_applicable_generic_or_concept
- Triangles: 71515; meshes: 419; materials: 27; textures: 20; images: 20; bytes: 4978624
- GLB generator: Sketchfab-16.74.0; glTF version: 2.0
- Strict Complete exterior checks failed: none
- Named parts: Ford:DoorL_Glass4_Mesh_002_M_Opaque_PlasticRoughBlack_Max_Ford:M_Opaque_PlasticRoughBlack_Max1_0, Ford:DoorL_Glass4_Mesh_002_M_Opaque_PlasticRoughBlack_Max1_Ford:M_Glass_WindowFront_Low1_0, Ford:DoorL4_Mesh_001_M_Interior_Max_Ford:M_Interior_Max1_0, Ford:DoorL4_Mesh_001_M_Interior_Max1_Ford:M_Opaque_PlasticSmoothBlack_Max1_0, Ford:DoorL4_Mesh_001_M_Interior_Max2_Ford:M_CarPaint_Max_016_0, Ford:Chassis7_Mesh_M_Opaque_PlasticSmoothBlack_Max_Ford:M_Opaque_PlasticSmoothBlack_Max1_0, Ford:Chassis7_Mesh_M_Opaque_PlasticSmoothBlack_Max_Ford:M_LightGlass_Red_Low_006_0, Ford:Chassis7_Mesh_M_Opaque_PlasticSmoothBlack_Max_Ford:M_Opaque_PlasticRoughBlack_Max1_0, Ford:Chassis7_Mesh_M_Opaque_PlasticSmoothBlack_Max_Ford:M_Light_Max1_0, Ford:Chassis7_Mesh_M_Opaque_PlasticSmoothBlack_Max_Ford:M_CarPaint_Max_016_0, Ford:Chassis7_Mesh_M_Opaque_PlasticSmoothBlack_Max_Ford:M_Chassis_Max1_0, Ford:Chassis7_Mesh_M_Opaque_PlasticSmoothBlack_Max_Ford:M_Interior_Max1_0, Ford:Chassis7_Mesh_M_Opaque_PlasticSmoothBlack_Max_Ford:M_CarPaintNormal_Max1_0, Ford:Chassis7_Mesh_M_Opaque_PlasticSmoothBlack_Max_Ford:M_Engine_Max1_0, Ford:DoorR_Glass4_Mesh_004_M_Opaque_PlasticRoughBlack_Max_Ford:M_Opaque_PlasticRoughBlack_Max1_0, Ford:DoorR_Glass4_Mesh_004_M_Opaque_PlasticRoughBlack_Max1_Ford:M_Glass_WindowFront_Low1_0, Ford:DoorR4_Mesh_003_M_Interior_Max_Ford:M_Interior_Max1_0, Ford:DoorR4_Mesh_003_M_Interior_Max1_Ford:M_Opaque_PlasticSmoothBlack_Max1_0, Ford:DoorR4_Mesh_003_M_Interior_Max2_Ford:M_CarPaint_Max_016_0, Ford:Glass6_Mesh_005_M_Opaque_PlasticRoughBlack_Max_Ford:M_Opaque_PlasticRoughBlack_Max1_0, Ford:Glass6_Mesh_005_M_Opaque_PlasticRoughBlack_Max1_Ford:M_Glass_WindowSurroundFront_Low1_0, Ford:Glass6_Mesh_005_M_Opaque_PlasticRoughBlack_Max2_Ford:M_Glass_WindowFront_Low1_0, Ford:Glass6_Mesh_005_M_Opaque_PlasticRoughBlack_Max3_Ford:M_Glass_WindowSurroundFront_Low1_0, Ford:Glass6_Mesh_005_M_Opaque_PlasticRoughBlack_Max4_Ford:M_Glass_WindowFront_Low1_0, Ford:Glass6_Mesh_005_M_Opaque_PlasticRoughBlack_Max5_Ford:M_Glass_WindowSurroundFront_Low1_0, Ford:Glass6_Mesh_005_M_Opaque_PlasticRoughBlack_Max6_Ford:M_Glass_WindowFront_Low1_0, Ford:Glass6_Mesh_005_M_Opaque_PlasticRoughBlack_Max7_Ford:M_Glass_WindowSurroundFront_Low1_0, Ford:Glass6_Mesh_005_M_Opaque_PlasticRoughBlack_Max8_Ford:M_Glass_WindowFront_Low1_0, Ford:SteeringWheel5_Mesh_007_M_Interior_Max_Ford:M_Interior_Max1_0, Ford:Interior5_Mesh_006_M_Interior_Max_Ford:M_Interior_Max1_0, Ford:Interior5_Mesh_006_M_Interior_Max1_rtr:M_Opaque_ChromeSmooth_Max1_0, Ford:Boot6_Mesh_008_M_Opaque_PlasticRoughBlack_Max_001_Ford:M_Opaque_PlasticRoughBlack_Max1_0, Ford:Boot6_Mesh_008_M_Opaque_PlasticRoughBlack_Max_002_Ford:M_Opaque_PlasticSmoothBlack_Max1_0, Ford:Boot6_Mesh_008_M_Opaque_PlasticRoughBlack_Max_004_Ford:M_CarPaint_Max_016_0, Ford:Boot6_Mesh_008_M_Opaque_PlasticRoughBlack_Max_005_Ford:M_CarPaint_Trim_PianoBlack_Max1_0, Ford:BumperChassisR5_Mesh_010_M_Chassis_Max_002_Ford:M_Chassis_Max1_0, Ford:BumperR6_Mesh_012_M_LicensePlate_Max_Ford:M_Opaque_PlasticRoughBlack_Max1_0, Ford:BumperR6_Mesh_012_M_LicensePlate_Max1_Ford:M_Opaque_PlasticRoughBlack_Max1_0, Ford:BumperR6_Mesh_012_M_LicensePlate_Max2_Ford:M_Glass_WindowFront_Low1_0, Ford:BumperR6_Mesh_012_M_LicensePlate_Max3_Ford:M_Light_Max1_0
- Mechanical completeness (tracked separately): separated groups = interior, engine_bay, lights_mirrors, chassis_frame, wheels_tyres; interior=True; engine bay=True
- SHA-256: `1b6d75e56a39b0d9a4bdbca86eb1375031fe50f60b0703c638eed0b85530b48d`; asset: `FORD_MUSTANG_RTR_SPEC_5_2015_RTR_SPEC_5_CONCEPT.glb`

### Peugeot 207 Saloon — `real-github-esmailkeyhan24-car-showroom-3d-peugeot-207-saloon`
- Classification: PARTIAL_REAL_VEHICLE; quality class: D; quality grade: good; exterior: partial_exterior
- Triangles: 45336; meshes: 69; materials: 27; textures: 10; images: 7; bytes: 794112
- GLB generator: Khronos glTF Blender I/O v3.6.27; glTF version: 2.0
- Strict Complete exterior checks failed: bounding_box_plausible_car_size, vehicle_scale_meters, body_parts, wheels_tires, major_exterior_parts
- Named parts: Cube.049, Plane.100, Plane.101, Plane.105, Plane.106, Plane.107, Plane.109, Plane.154, Plane.166, Cube.050, Plane.112, Plane.118, Plane.119, Plane.120, Cylinder.010, Cylinder.011, Plane.114, Cylinder.012, Plane.116, Plane.117, Mesh, Cube.067, Cube.068, Cube.069, Cube.070, Cube.085, Cube.086, Cube.087, Cube.089, Cube.064, Cube.065, Cube.066, Mesh, Mesh, Plane.155, Plane.156, Cube.072, Cube.073, Cube.074, Cube.075
- Mechanical completeness (tracked separately): separated groups = none; interior=False; engine bay=False
- SHA-256: `ed258e8c5d5a1749f9b02019f2f9291aeaeaf5940e9151e3e0c27d6d5f442ec6`; asset: `PEUGEOT_207_SALOON_YEAR_UNKNOWN_SALOON.glb`

### Nissan Skyline GT-R — `real-github-crazycompanyinc-nexus-3d-showcase-nissan-skyline-gt-r`
- Classification: PARTIAL_REAL_VEHICLE; quality class: D; quality grade: good; exterior: partial_exterior
- Triangles: 24612; meshes: 24; materials: 24; textures: 5; images: 5; bytes: 2578744
- GLB generator: Sketchfab-15.42.0; glTF version: 2.0
- Strict Complete exterior checks failed: bounding_box_plausible_car_size, vehicle_scale_meters, body_parts, wheels_tires, major_exterior_parts
- Named parts: Object_0, Object_1, Object_2, Object_3, Object_4, Object_5, Object_6, Object_7, Object_8, Object_9, Object_10, Object_11, Object_12, Object_13, Object_14, Object_15, Object_16, Object_17, Object_18, Object_19, Object_20, Object_21, Object_22, Object_23
- Mechanical completeness (tracked separately): separated groups = none; interior=False; engine bay=False
- SHA-256: `cf0bf1a958bce222a67f83295032272fe86dd414d5d1a61cbfa000cf58fa43d5`; asset: `NISSAN_SKYLINE_GT_R_YEAR_UNKNOWN_UNSPECIFIED.glb`

### Generic car — `generic-github-akshaygadadharan-apex-loop-racing-car`
- Classification: GENERIC_VEHICLE; quality class: D; quality grade: good; exterior: not_applicable_generic_or_concept
- Triangles: 10252; meshes: 6; materials: 2; textures: 2; images: 2; bytes: 1829316
- GLB generator: obj2gltf; glTF version: 2.0
- Strict Complete exterior checks failed: bounding_box_plausible_car_size, vehicle_scale_meters
- Named parts: Lamborghini_Aventador_Body_1, Lamborghini_Aventador_Glass_1, Lamborghini_Aventador_Wheel_FL_1, Lamborghini_Aventador_Wheel_FR_1, Lamborghini_Aventador_Wheel_RL_1, Lamborghini_Aventador_Wheel_RR_1
- Mechanical completeness (tracked separately): separated groups = wheels_tyres; interior=False; engine bay=False
- SHA-256: `c04bb20bce55ea878e4b340ed23492a1d6834bd40fdafc5512c06abd7c7079eb`; asset: `GENERIC_CAR_YEAR_UNKNOWN_UNSPECIFIED.glb`

### Generic classic saloon — `generic-github-octopodas-carkit-classic-saloon`
- Classification: GENERIC_VEHICLE; quality class: D; quality grade: good; exterior: not_applicable_generic_or_concept
- Triangles: 269362; meshes: 12; materials: 18; textures: 2; images: 2; bytes: 4105064
- GLB generator: glTF-Transform v4.5.1; glTF version: 2.0
- Strict Complete exterior checks failed: bounding_box_plausible_car_size, vehicle_scale_meters
- Named parts: Body shell, Door skin, Door skin.001, Bonnet, Door skin.002, Door skin.003, Steering wheel rim, Tail lid, Wheel tyre, Wheel tyre.002, Wheel tyre.001, Wheel tyre.003
- Mechanical completeness (tracked separately): separated groups = interior, engine_bay, doors_movable_parts, wheels_tyres; interior=True; engine bay=True
- SHA-256: `78520b8f70894b3f698a63ef48bd9c6062e2c590571dd60a905d36ecf4dce91a`; asset: `GENERIC_CLASSIC_SALOON_YEAR_UNKNOWN_UNSPECIFIED.glb`

### Generic classic saloon portable — `generic-github-octopodas-carkit-classic-saloon-portable`
- Classification: GENERIC_VEHICLE; quality class: D; quality grade: excellent; exterior: not_applicable_generic_or_concept
- Triangles: 269362; meshes: 12; materials: 18; textures: 18; images: 2; bytes: 21358692
- GLB generator: Khronos glTF Blender I/O v5.2.40; glTF version: 2.0
- Strict Complete exterior checks failed: none
- Named parts: Body shell, Door skin, Door skin.001, Bonnet, Door skin.002, Door skin.003, Steering wheel rim, Tail lid, Wheel tyre, Wheel tyre.002, Wheel tyre.001, Wheel tyre.003
- Mechanical completeness (tracked separately): separated groups = interior, engine_bay, doors_movable_parts, wheels_tyres; interior=True; engine bay=True
- SHA-256: `04e2ca84e91610d791e1b5d366dfba7388c15608ae9781b3364592d4ea56fd7b`; asset: `GENERIC_CLASSIC_SALOON_PORTABLE_YEAR_UNKNOWN_UNSPECIFIED.glb`

### Generic car concept — `generic-github-minaryhub-wind-tunnel-3d-car-concept`
- Classification: GENERIC_VEHICLE; quality class: D; quality grade: good; exterior: not_applicable_generic_or_concept
- Triangles: 168668; meshes: 1; materials: 16; textures: 0; images: 0; bytes: 4082800
- GLB generator: AERO LAB 3D Exterior Optimizer; glTF version: 2.0
- Strict Complete exterior checks failed: wheels_tires, major_exterior_parts
- Named parts: CarConceptExterior
- Mechanical completeness (tracked separately): separated groups = none; interior=False; engine bay=False
- SHA-256: `ac9a165a371ba50df904797da77ecf521ddfdd4d729c9c8ba831b8cfd9502096`; asset: `GENERIC_CAR_CONCEPT_YEAR_UNKNOWN_UNSPECIFIED.glb`

### Generic car — `generic-github-manashwebdev-mustang-car`
- Classification: GENERIC_VEHICLE; quality class: D; quality grade: good; exterior: not_applicable_generic_or_concept
- Triangles: 71002; meshes: 20; materials: 8; textures: 0; images: 0; bytes: 1723432
- GLB generator: None; glTF version: 2.0
- Strict Complete exterior checks failed: wheels_tires
- Named parts: paint, glass, gloss, gloss, gloss, gloss, gloss, matte, matte, matte, matte, matte, metal, metal, metal, metal, metal, chrome, lamp, caliper
- Mechanical completeness (tracked separately): separated groups = suspension_brakes, lights_mirrors; interior=False; engine bay=False
- SHA-256: `0edead756a37c3a5310b4beed3c5c41edfd14560f4ad15a0edfac417a36b7302`; asset: `GENERIC_CAR_YEAR_UNKNOWN_UNSPECIFIED_0EDEAD75.glb`

### Generic model — `generic-github-coffeeeeffoc-carding-car-assets-model`
- Classification: GENERIC_VEHICLE; quality class: D; quality grade: good; exterior: not_applicable_generic_or_concept
- Triangles: 5000; meshes: 1; materials: 1; textures: 1; images: 1; bytes: 3372808
- GLB generator: Khronos glTF Blender I/O v4.3.47; glTF version: 2.0
- Strict Complete exterior checks failed: body_parts, wheels_tires, major_exterior_parts
- Named parts: model
- Mechanical completeness (tracked separately): separated groups = none; interior=False; engine bay=False
- SHA-256: `f3b7860d3c2bdde4b434502816fd7d718c088bc4ebdd55ea3af91b3234accbfa`; asset: `GENERIC_MODEL_YEAR_UNKNOWN_UNSPECIFIED.glb`

### Generic forklift — `generic-github-metasongi-automotive-factory-twin-world-forklift`
- Classification: GENERIC_VEHICLE; quality class: D; quality grade: good; exterior: not_applicable_generic_or_concept
- Triangles: 1590; meshes: 1; materials: 4; textures: 0; images: 0; bytes: 137564
- GLB generator: FBX2glTF v0.9.7; glTF version: 2.0
- Strict Complete exterior checks failed: bounding_box_plausible_car_size, vehicle_scale_meters, body_parts, wheels_tires, major_exterior_parts
- Named parts: Cylinder.002
- Mechanical completeness (tracked separately): separated groups = none; interior=False; engine bay=False
- SHA-256: `beb36c008b8af3e361b18eb3d5d5e1f2efd5a33d533795daed1836242c26ce91`; asset: `GENERIC_FORKLIFT_YEAR_UNKNOWN_UNSPECIFIED_BEB36C00.glb`

## Honesty notes

- No fake GLB or placeholder is counted; every record has a parsed GLB container with geometry.
- Generic/concept models are classified separately and never inflate real coverage.
- A high triangle count alone is not treated as engineering-grade; the quality class also requires strict Complete exterior checks and named parts/materials.
- X-Ray Ready remains false; see X_RAY_READINESS_REPORT.md.

