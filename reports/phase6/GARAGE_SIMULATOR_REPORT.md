# Phase 6.0 — Interactive 3D garage and vehicle tuning simulator

Built inside AIGAMERIA as a new module. The vehicle asset pipeline (collection,
validation, discovery, acquisition) keeps running unchanged: this phase adds its
own tooling, its own data folders and its own page, and it does not touch the
classification, licence or metadata of any stored vehicle or component.

## What is in the repository now

| Part | Where |
| --- | --- |
| One standardised room architecture (12 × 18 × 6 m) | `data/garage_environments/base_room/garage_room_shell_v1/` |
| 16 garage configurations (4 categories × 4 designs) | `data/garage_environments/{oil_change,electrical,mechanical,tuning}/<config_id>/` |
| Generated garage equipment library (39 GLBs) | `data/garage_environments/garage_equipment/<folder>/<equipment_id>/` |
| Vehicle customization options (stored assets) | `data/garage_environments/customization/<category>/<asset_id>/` |
| Material presets, starter builds, compatibility scores | `data/garage_environments/vehicle_customization/` |
| Index, equipment list, feature list, vehicle list | `data/garage/index.json`, `equipment.json`, `customization.json`, `vehicles/` |
| The interactive application | `garage/index.html` |
| Spec, generator, builder, discovery, validation | `07_TOOLS_AND_CONVERSION/Garage/`, `07_TOOLS_AND_CONVERSION/Validation/validate_garage.py` |
| Tests | `tests/test_garage_module.py` |
| Validation and discovery reports (generated) | `reports/phase6/GARAGE_VALIDATION.md`, `reports/phase6/GARAGE_DISCOVERY.md` |

## Workstream 1 — modular garage environments

`garage_spec.py` defines **one** room: interior 12.0 m wide (x), 18.0 m long (z),
6.0 m high (y), walls 0.25 m thick outside the interior surface, floor slab
0.15 m, ceiling slab 0.20 m, six ceiling beams. The vehicle entrance is a real
4.4 × 3.8 m opening cut out of the front wall (the wall boxes stop at 3.8 m and
resume above it, so the clearance is the geometry, not a label); the main
entrance is a 1.2 × 2.2 m opening cut out of the right wall.

The coordinate system, the vehicle position and the camera are stated once and
used by every configuration:

* units metres, Y-up, right-handed glTF 2.0 handedness;
* origin on the floor at the room centre, the vehicle at `[0, 0, 0]` with its
  nose toward the vehicle entrance on the front wall;
* camera position `[5.4, 3.6, 8.4]` inside the room, target `[0, 1.2, 0]`, 45° field of view,
  orbit distance 2.5 – 28 m.

The 16 configurations are **not** 16 rooms. Every one points at the same room
id (`GARAGE-ROOM-BASE-V1`), the same room GLB and the same three dimensions, and
differs only in:

* palette — floor colour/material/roughness, lower and upper wall colours,
  ceiling, trim, door, and the equipment roles (steel, accent, panel, rubber, LED);
* lighting — key/fill colour temperature, intensities, ambient level, LED colour
  and how many ceiling battens are placed;
* furniture — bench, stool, office chair, tyre stack, and the small wall items;
* equipment — which items stand on which wall slot, and where the bay items go.

| Category | Designs |
| --- | --- |
| Oil change | Pit Lane Industrial · Clean White Service · Graphite Workshop · Classic Yellow & Black |
| Automotive electrical | Diagnostic Lab Blue · High-Vis Voltage Bay · Dark Technical Studio · Workshop Grey & Orange |
| Mechanical repair | Heavy Repair Grey · Steel Workshop Blue · Competition Red · Rally Sand |
| Tuning studio | Neon Black Studio · White Performance Lab · Showroom Gloss · Motorsport Carbon & Red |

Wall placements are computed from each item's own part bounds, so the back of an
item is flush with its wall and no two wall placements overlap; bay items (a
low-rise or two-post lift, a drain unit, a transmission jack, an engine crane,
the dyno rollers) stay inside the 6.4 × 7.2 m vehicle bay. `validate_garage.py`
checks every one of those placements against the room bounds on every run.

## Workstream 2 — the GLB library

The library is stored locally and is resolved from the repository at runtime
(no external URL is needed to open a garage):

* **The room shell and 39 equipment GLBs** are modelled in this repository by
  `generate_garage_glbs.py` from the part lists in `garage_spec.py`: a pure
  standard-library glTF 2.0 writer that emits one node and one mesh per part,
  each part stored in its assembled position (so the GLB bounds are the bounds of
  the whole asset and the measured extents match the metadata), with the part's
  own centre kept in its node extras and named material roles.
* **The customization library** points at automotive parts that were already
  stored in this repository (wheels, tyres, spoilers, bumpers, side skirts and
  mud flaps, exhausts, headlights, taillights, interior parts). No binary is
  copied: a record references the stored asset, its licence, its SHA-256 and its
  triangle count, so one asset still lives in one folder.

What each asset is, it says. A generated GLB carries `source_type: generated`,
its generator path as `source_url`, accuracy class D and a note that it is a
visual stand-in modelled from boxes and cylinders, not a measured model. A
customization option carries the licence, source URL and attribution text of the
stored asset it points at. Nothing is downloaded by the build, and no missing
asset is represented as complete.

Discovery for what the repository does not model yet (garage architecture, paint
booths, tyre changers, wheel balancers, garage doors) is a separate workstream:
`discover_garage_assets.py` reads `garage_discovery_sources.json`, HEAD-checks
each source when asked, and writes candidates that are all marked
`accepted: false`. The workflow `Garage asset discovery` runs it on a schedule
and uploads the candidates as an artifact; it commits nothing, so it never
contends with the acquisition workflows.

## Workstream 3 — the vehicle customization engine

`garage/index.html` loads a vehicle GLB as it is and works on the parts that
GLB names. Nothing is renamed and no geometry is invented.

| Feature | What the app does |
| --- | --- |
| Body paint colour, metallic/matte finish | colour, metalness and roughness of the body material |
| Roof colour, mirror colour | recolours the roof / mirror meshes when the GLB has them |
| Window tint | colour, opacity and transparency of the glass material |
| Wheel replacement, tyre replacement | hides the vehicle's own mesh and places a real component GLB at the same point, scaled to it |
| Spoiler, front bumper, rear bumper, body kit, exhaust | places a real component GLB at the position computed from the vehicle's own bounds |
| Suspension height | moves the body meshes against the wheels (a stance change, not a measurement) |
| Headlight, taillight colour | emissive colour of the light meshes |
| Interior colour | recolours the interior meshes |

A replacement is never a colour change: the vehicle's mesh is hidden and a
component GLB from `data/garage_environments/customization/` is loaded and
placed. A feature whose part the vehicle does not have is disabled in the panel
with the reason, rather than being faked.

## Workstream 4 — GLB quality and structure

Every stored garage GLB is parsed by the repository's own parser on every run,
which checks the container, the JSON document, the accessor and bufferView
references, the mesh/triangle counts and the bounds. On top of that the
validation checks:

* each generated GLB parses, is self-contained (no external image URIs), has one
  mesh per spec part, and its byte size, SHA-256 and triangle count match its
  `metadata.json`;
* the measured extents of the GLB match the dimensions recorded in the metadata
  and in the spec;
* the room shell's measured size matches the stated interior plus the wall
  thickness;
* each record carries the fields the garage directory requires: asset id, name,
  category, source URL, licence, dimensions, triangle count, SHA-256 and
  validation status;
* every customization option matches `ASSET_INDEX.json` on SHA-256, triangle
  count and path, and carries a licence.

For vehicles, the separable parts come from the mesh names in the GLB itself.
The builder records which roles exist (body, roof, mirror, glass, wheel, tyre,
headlight, taillight, interior, bumper, spoiler, exhaust, skirt) and gives each
vehicle a **customization compatibility score** out of 100: 20 for a separate
body mesh, 20 for separate wheel meshes, 10 each for a separate roof, mirror,
glass and interior, 5 each for headlights and taillights, 5 for several body
panels and 5 for a licence that permits commercial use. The score is described
as what it is: how many of the vehicle's parts are independently selectable, not
a fitment or quality claim.

## Workstream 5 — interaction

The application has the eight sections the brief asks for: Garage Selection,
Oil Change, Electrical Repair, Mechanical Repair, Tuning Studio, Vehicle
Selection, Vehicle Customization and Saved Builds.

A session goes: open a configuration (the room shell loads once and is reused),
walk around the room with the orbit controls, click a piece of workshop
equipment to highlight it and read its record (name, library folder, size,
triangle count, wall slot, purpose), pick a vehicle (only vehicles with a GLB in
the git tree are listed), put the vehicle on the bay lift with the lift button
(the support height comes from the equipment record — 0.48 m for the low-rise
scissor lift, 1.09 m for the two-post lift, 0.33 m for the dyno rollers), open
the customization panel, change paint, finish, tint, lights, interior, swap
wheels and tyres, fit a spoiler, bumper, body kit or exhaust, adjust the stance,
then save the build. A saved build stores the configuration id, the vehicle
asset id and the choices made — not a copy of any GLB — and can be opened again
or exported as JSON.

The URL carries the state so a session can be shared:
`garage/index.html?config=oil_change_design_01&vehicle=G3D-KHRONOS-CARCONCEPT-001&nav=tuning`.

## Workstream 6 — the asset directory

```
data/garage_environments/
├── base_room/garage_room_shell_v1/            room shell GLB + metadata.json
├── oil_change/<config_id>/                    config.json + metadata.json (×4)
├── electrical/<config_id>/                    (×4)
├── mechanical/<config_id>/                    (×4)
├── tuning/<config_id>/                        (×4)
├── garage_equipment/
│   ├── oil_service/      oil_drain_unit, low_rise_scissor_lift, oil_storage_tank,
│   │                     oil_dispensing_station, oil_filter_rack, storage_cabinet
│   ├── electrical/       diagnostic_scanner, battery_tester, battery_charger,
│   │                     oscilloscope, electrical_cabinet, wiring_station, electrical_bench
│   ├── mechanical/       two_post_lift, engine_hoist, transmission_jack, engine_stand,
│   │                     tool_cabinet, parts_rack
│   ├── tuning/           ecu_tuning_station, rolling_road, dyno_console,
│   │                     wheel_display_rack, body_kit_display, spoiler_display,
│   │                     exhaust_display, customization_bench, light_tunnel_rig,
│   │                     tyre_changer, wheel_balancer
│   ├── lighting/         led_ceiling_light, inspection_lamp
│   └── furniture/        workbench, stool, office_chair, tyre_stack, wall_clock,
│                         fire_extinguisher, air_hose_reel
├── customization/
│   ├── wheels/  tires/  spoilers/  bumpers/  body_kits/  exhausts/
│   └── headlights/  taillights/  interior/     one metadata.json per stored option
└── vehicle_customization/
    ├── material_presets/      presets.json + metadata.json
    ├── configurations/        presets.json (starter saved builds)
    └── compatibility/         index.json (per-vehicle scores)
```

Every asset `metadata.json` carries the asset id, name, category, source URL,
licence, dimensions, triangle count, SHA-256 and validation status.

## Workstream 7 — interface

A dark, three-column simulator: navigation and lists on the left, the 3D
viewport in the middle with a status bar, and the room, vehicle and
customization panels on the right. The room panel states the room id, its
dimensions and the openings; the vehicle panel states the licence, triangle
count, compatibility score, the roles found and how many features are enabled.
The customization panel is built from the data, so it lists exactly the features
the repository defines.

## Workstream 8 — performance

* GLBs are cached by URL with a promise cache, so a file is loaded once and every
  placement, swap or added component is a clone that shares its geometry and
  materials.
* One room shell is loaded and reused by all 16 configurations; only the
  equipment of the active configuration is loaded, and switching configuration
  clears the previous placements.
* A vehicle's detail file is read lazily when it is selected, and the vehicle GLB
  is loaded only then.
* Only the vehicles that ship a GLB in the git tree are listed; the list stops at
  the first matching entries and the search narrows it.
* The renderer caps the pixel ratio at 2, casts no shadows, uses no post
  processing, and decodes the SimReady meshopt/quantized components with
  `MeshoptDecoder`, exactly as the main viewer does.

## What was checked, and what the checks found

CI (`validate.yml`) runs the generator, the builder, the garage validator and the
repository test suite on every push. The first run reported 69 errors and they
were all one real defect: the generated GLBs kept each part's offset in the node
translation, so the accessor bounds described a single part instead of the whole
asset and the measured extents did not match the metadata. The generator now
stores every part in its assembled position, the part centre stays in the node
extras, and the validator checks the GLB bounds min/max and the part names
against the spec. The library then validated clean: 0 errors, 16 configurations
on 1 room, 39 equipment GLBs, 15 features, 124 library options, 97 vehicles and
287 placements checked (no overlap, every wall item flush, every bay item inside
the bay).

The application was then driven in a browser at a pinned commit
(`garage/index.html?config=oil_change_design_01`):

* the page loaded the index (16 designs, 15 features, 124 options, 97 vehicles)
  and the shared room, then the 17 placements of that configuration — 12 GLBs in
  the cache, no error; a first run from the live page returned 404 for the
  configuration because the repo-root paths in the data resolved one folder too
  deep from `/garage/`, which is why the app now reads them through `dataUrl`
  (`../data/...`);
* opening the tuning studio and selecting the Khronos concept car loaded its
  GLB (213,347 triangles, 97 meshes) with 8 separable roles — body 15, glass 5,
  headlight 2, interior 34, mirror 6, roof 1, taillight 2, wheel 12 — and 11 of
  the 15 customizations enabled;
* the customization panel reported 6 active changes (body paint, metallic
  finish, medium tint, interior colour, wheel replacement, −0.04 m stance) and
  the scene summary confirmed they were real: **16 component GLBs added** to the
  scene (12 wheel replacements, 1 spoiler, 2 side skirts, 1 exhaust) while **12
  original wheel meshes were hidden** — a mesh swap, not a colour change;
* the rear of the vehicle was taken from its two taillight meshes
  (`rear taken from the taillight meshes (2 mesh(es))`, sign −1), which is what
  the spoiler and exhaust placement uses;
* clicking the two-post lift selected it (`equipmentPanel`: "Two-post vehicle
  lift · mechanical · 3.5 × 3.76 × 1.7 m · 132 triangles · vehicle_bay at 0, 0,
  0 m") and highlighted it with a bounding box in the room;
* the lift button moved the vehicle onto the lift: `liftForDesign` read 1.09 m
  from the equipment record, the vehicle anchor rose to 1.09 m and the button
  switched to "Lower the vehicle (Two-post vehicle lift)";
* a saved build ("Blue clubsport test") stored the configuration, the vehicle
  and the two choices, was listed back and reloaded with the same paint and roof
  colour.

## CI

`validate.yml` now also generates the garage GLBs, builds the garage data and
validates the garage module on every push, before the test suite and the commit
step, so the generated GLBs and the data are committed with the regenerated
index. `tests/test_garage_module.py` checks the shared room, the 16
configurations, every stored GLB, the customization library, the vehicle records
and the markers the application needs. `garage_discovery.yml` runs the discovery
workstream on a schedule and uploads the candidates.

## What is still open

1. No external garage architecture GLB (a real workshop building, a paint booth,
   a tyre changer) has been acquired yet: the candidates in
   `data/garage/discovery/candidates.json` are places to look, not assets.
2. The equipment GLBs are generated stand-ins (accuracy class D), not measured
   equipment models.
3. A bumper, spoiler, body kit or exhaust is placed from the vehicle's own bounds
   and is not a fitment: it overlaps the body mesh rather than replacing a body
   panel, because most vehicles in this repository ship one body mesh.
4. Wheel and tyre swaps are scaled to the vehicle's own wheel mesh by its largest
   dimension; the fitment itself (bolt pattern, offset) is not measured.
5. The room shell has no texture: material roles are flat colours by design, so a
   configuration can recolour them at runtime.
