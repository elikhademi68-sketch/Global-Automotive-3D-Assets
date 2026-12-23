# GLB Quality Report — Phase 5

Generated: 2026-12-23T14:09:46Z

## Quality grades

- A — Excellent production-ready exterior: real production vehicle, all strict exterior checks pass, high named-part/material detail.
- B — Good production-ready exterior: real production vehicle, all strict exterior checks pass.
- C — Usable with limitations: real production vehicle with a valid exterior-sized mesh but incomplete strict named-part/mechanical checks, or a valid generic/concept exterior asset.
- D — Poor quality or unsuitable: invalid, too small, implausible dimensions, or otherwise unsuitable.

- Mechanical completeness is tracked separately in `mechanical_completeness`; it is not required for Complete exterior.
- Thumbnails: deterministic metadata-card SVGs stored under `GLOBAL_VEHICLE_ASSETS/THUMBNAILS/phase5/`; they are metadata cards, not rendered preview images.

- Phase 5 new: A=**1**, B=**0**, C=**9**, D=**12**
- All records: A=**27**, B=**139**, C=**241**, D=**617**

## Separate classifications

- Complete exterior production vehicles: **166**
- Partial production vehicles: **612**
- Generic vehicles: **156**
- Concept vehicles: **90**
- Mechanical component and interior assembly completeness are tracked separately in `mechanical_completeness` on each record; they are not required for Complete exterior.

## Strict Complete exterior checks and geometric / mesh-structure evidence

Strict checks cover GLB container validity, geometry validity, >=1,000 triangles, plausible car bounding box, vehicle scale, positive dimensions, body part, wheels/tyres, major exterior parts, textures or materials, and render-performance budget. Each record also keeps its triangle count, mesh count, material count, texture count, bounding-box dimensions and part groups as its geometric and mesh-structure evidence. A single-mesh decimated library model can be valid real production coverage while still missing named wheel/body parts; that is reported as Partial production, never inflated as Complete.

## Phase 5 records

- `real-github-rohitnivale-3d-sports-car-2014-lamborghini-veneno-roadster` — Lamborghini 2014 veneno roadster · COMPLETE_REAL_VEHICLE · P5 grade A · 191867 tri · 997 mesh · 22 mat · failed checks: none · mechanical groups: lights_mirrors, wheels_tyres
- `generic-github-khronos-gltf-sample-assets-khronos-carconcept` — Generic CarConcept · GENERIC_VEHICLE · P5 grade C · 213347 tri · 97 mesh · 29 mat · failed checks: major_exterior_parts · mechanical groups: engine_bay, wheels_tyres
- `generic-github-lukebuss-rocket88-1-zero-car-shell-top` — Generic 1 Zero Car Shell Top · GENERIC_VEHICLE · P5 grade D · 206236 tri · 1 mesh · 0 mat · failed checks: bounding_box_plausible_car_size, vehicle_scale_meters, body_parts, wheels_tires, major_exterior_parts, textures_or_materials · mechanical groups: none
- `generic-github-lukebuss-rocket88-1-zero-car-shell-bottom` — Generic 1 Zero Car Shell Bottom · GENERIC_VEHICLE · P5 grade D · 108258 tri · 1 mesh · 0 mat · failed checks: bounding_box_plausible_car_size, vehicle_scale_meters, body_parts, wheels_tires, major_exterior_parts, textures_or_materials · mechanical groups: none
- `generic-github-eraofjavascript-sports-car-3d-model-sportscar` — Generic sportsCar. · GENERIC_VEHICLE · P5 grade C · 105353 tri · 60 mesh · 60 mat · failed checks: body_parts, wheels_tires, major_exterior_parts · mechanical groups: none
- `real-github-rohitnivale-3d-sports-car-1925-rolls-royce-phantom-i-jonckheere-coupe` — Rolls-Royce 1925 phantom i jonckheere coupe · PARTIAL_REAL_VEHICLE · P5 grade D · 78762 tri · 192 mesh · 9 mat · failed checks: bounding_box_plausible_car_size, vehicle_scale_meters, body_parts, wheels_tires, major_exterior_parts · mechanical groups: none
- `generic-github-nhunguyendev-threejs-3d-models-gltf-loader-scene` — Generic scene · GENERIC_VEHICLE · P5 grade C · 10206 tri · 1 mesh · 1 mat · failed checks: body_parts, wheels_tires, major_exterior_parts · mechanical groups: none
- `generic-github-viktorvelizarov-custom-cars-3d-car` — Generic car · GENERIC_VEHICLE · P5 grade D · 3588 tri · 27 mesh · 15 mat · failed checks: bounding_box_plausible_car_size, vehicle_scale_meters · mechanical groups: cooling_exhaust, lights_mirrors, wheels_tyres
- `generic-github-emreasni-collab-traffic-chaos-assets-garbage-truck` — Generic garbage truck · GENERIC_VEHICLE · P5 grade C · 3124 tri · 7 mesh · 1 mat · failed checks: none · mechanical groups: wheels_tyres
- `generic-github-khronos-gltf-sample-assets-khronos-cesiummilktruck` — Generic CesiumMilkTruck · GENERIC_VEHICLE · P5 grade C · 2856 tri · 2 mesh · 4 mat · failed checks: body_parts, major_exterior_parts · mechanical groups: wheels_tyres
- `generic-github-emreasni-collab-traffic-chaos-assets-delivery` — Generic delivery · GENERIC_VEHICLE · P5 grade C · 2476 tri · 6 mesh · 1 mat · failed checks: none · mechanical groups: doors_movable_parts, wheels_tyres
- `generic-github-emreasni-collab-traffic-chaos-assets-hatchback-sports` — Generic hatchback sports · GENERIC_VEHICLE · P5 grade C · 2088 tri · 5 mesh · 1 mat · failed checks: none · mechanical groups: wheels_tyres
- `generic-github-lsk12345-free-glb-3d-destruction-models-08-monorail-car` — Generic 08 Monorail Car · GENERIC_VEHICLE · P5 grade D · 704 tri · 12 mesh · 9 mat · failed checks: geometry_valid, triangles_minimum, bounding_box_plausible_car_size, vehicle_scale_meters, body_parts, wheels_tires, major_exterior_parts · mechanical groups: none
- `generic-github-lukebuss-rocket88-1-launch-dog` — Generic 1 Launch Dog · GENERIC_VEHICLE · P5 grade D · 572 tri · 1 mesh · 0 mat · failed checks: geometry_valid, triangles_minimum, bounding_box_plausible_car_size, vehicle_scale_meters, body_parts, wheels_tires, major_exterior_parts, textures_or_materials · mechanical groups: none
- `generic-github-lukebuss-rocket88-1-catchcar` — Generic 1 Catchcar · GENERIC_VEHICLE · P5 grade D · 496 tri · 1 mesh · 0 mat · failed checks: geometry_valid, triangles_minimum, bounding_box_plausible_car_size, vehicle_scale_meters, body_parts, wheels_tires, major_exterior_parts, textures_or_materials · mechanical groups: none
- `generic-github-elikhademi68-sketch-global-automotive-3d-assets-brakesystem-caliper-b01` — Generic brakesystem caliper b01 · GENERIC_VEHICLE · P5 grade D · 121626 tri · 1 mesh · 8 mat · failed checks: bounding_box_plausible_car_size, vehicle_scale_meters, body_parts, wheels_tires, major_exterior_parts · mechanical groups: suspension_brakes
- `generic-github-satheeshks10-3d-car-animation-with-three-js-sedan` — Generic sedan · GENERIC_VEHICLE · P5 grade D · 30802 tri · 1 mesh · 0 mat · failed checks: body_parts, wheels_tires, major_exterior_parts, textures_or_materials · mechanical groups: none
- `generic-github-sameerabit-godot-vehicle-models-driver` — Generic driver · GENERIC_VEHICLE · P5 grade C · 13744 tri · 1 mesh · 2 mat · failed checks: body_parts, wheels_tires, major_exterior_parts · mechanical groups: none
- `generic-github-shadowx29-threejs-3d-model-viewer-car` — Generic car · GENERIC_VEHICLE · P5 grade C · 3924 tri · 19 mesh · 19 mat · failed checks: body_parts, wheels_tires, major_exterior_parts · mechanical groups: none
- `generic-github-elikhademi68-sketch-global-automotive-3d-assets-handbrake-n4` — Generic handbrake n4 · GENERIC_VEHICLE · P5 grade D · 274 tri · 1 mesh · 2 mat · failed checks: geometry_valid, triangles_minimum, bounding_box_plausible_car_size, vehicle_scale_meters, body_parts, wheels_tires, major_exterior_parts · mechanical groups: none
- `generic-github-elikhademi68-sketch-global-automotive-3d-assets-handbrake-n3` — Generic handbrake n3 · GENERIC_VEHICLE · P5 grade D · 242 tri · 1 mesh · 2 mat · failed checks: geometry_valid, triangles_minimum, bounding_box_plausible_car_size, vehicle_scale_meters, body_parts, wheels_tires, major_exterior_parts · mechanical groups: none
- `generic-github-elikhademi68-sketch-global-automotive-3d-assets-handbrake-n2` — Generic handbrake n2 · GENERIC_VEHICLE · P5 grade D · 184 tri · 1 mesh · 2 mat · failed checks: geometry_valid, triangles_minimum, bounding_box_plausible_car_size, vehicle_scale_meters, body_parts, wheels_tires, major_exterior_parts · mechanical groups: none

No fake GLB, placeholder GLB or rendered thumbnail is counted as an acquired model. Generic/concept assets are never counted in the real vehicle metric.

## CI verification

- CI status: `pending`; run: not provided; commit: `21b9fcde2a5d298d8a675e96b9f9271bf0d8a8d7`; release: https://github.com/elikhademi68-sketch/Global-Automotive-3D-Assets/releases/tag/global-vehicle-glb-v5
- Headless-browser rendering test status: passed (viewer and garage loaded and rendered a real Phase 5 release GLB in Chromium).

## CI verification

- CI status: `passed`; run: https://github.com/elikhademi68-sketch/Global-Automotive-3D-Assets/actions/runs/51352006700; commit: `21b9fcde2a5d298d8a675e96b9f9271bf0d8a8d7`; release: https://github.com/elikhademi68-sketch/Global-Automotive-3D-Assets/releases/tag/global-vehicle-glb-v5
- Headless-browser rendering test status: passed (viewer and garage loaded and rendered a real Phase 5 release GLB in Chromium).
