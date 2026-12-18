# Phase 6.1 — Real-world garage asset upgrade

Upgrade of the Phase 6.0 garage simulator from generated class-D placeholders to
real acquired assets, a real fitment system and real environment materials. The
Phase 6.0 module is preserved: one room architecture, 16 configurations on it,
287 placements, 15 customization features and 124 library options all still
validate (0 errors), and every Phase 6.0 check still runs in CI.

## Workstream A — real equipment acquisition

`07_TOOLS_AND_CONVERSION/Garage/acquire_garage_assets.py` queries the Poly Haven
public API (CC0) against the selection rules in `garage_real_sources.json`. For
every candidate it records an explicit decision in
`data/garage/acquired/decisions.json`: accepted only when the licence was read
from the source's own statement, the 1k glTF bundle downloaded, was packed into
one self-contained GLB, passed the repository's GLB parser, stayed inside the
size and triangle limits and did not repeat an existing SHA-256.

Real assets live in `data/garage_environments/acquired/`, apart from:

* the generated placeholders in `data/garage_environments/garage_equipment/`
  (39 GLBs, class D, `source_type: generated`), and
* the unverified discovery candidates in `data/garage/discovery/`
  (`accepted: false`).

Each accepted asset carries `source_url`, `creator`, `license` (+ licence
evidence URL), the source-stated `dimensions_m`, the measured GLB bounds, the
triangle count, the SHA-256, `validation_status`, a preview image and its own
`metadata.json`. The generator is never presented as a real asset and no
candidate is counted as stored.

Latest stored state (`data/garage/validation.json`, `reports/phase6_1/`):

* **15 real equipment GLBs** stored, from Poly Haven (CC0), e.g. the old military
  compressor, bench vice, metal tool chest, portable generator, welding cart,
  power box, retro multimeter, modular electric cables, air ducts, jerrycan, tire
  pump, overhead crane, barrels, crowbar, hammers, pipe wrench, old tyre, lamps.
* **9 real PBR material sets** stored (colour, OpenGL normal, AO/roughness/metal
  at 1k): 3 for the floor, 3 for the walls, 3 for the ceiling.
* **7 of 12 equipment slots** now hold a real asset; **5 slots are
  placeholder-only** and say so with the reason: electrical diagnostics, battery
  service, dyno and tuning equipment, industrial furniture, ventilation (see
  `reports/phase6_1/MISSING_ASSETS.md`). Poly Haven publishes no two-post or
  four-post lift, scissor lift, tyre changer, wheel balancer, OBD-II scanner or
  rolling road, and its furniture candidates were rejected by the run budget or
  the per-slot cap — all recorded, none hidden.

## Workstream B — real vehicle fitment

`07_TOOLS_AND_CONVERSION/Garage/build_fitment.py` (with `vehicle_geometry.py`)
measures every vehicle's own GLB and every stored customization part's GLB:

* **local coordinate system** per vehicle: metres, +Y up, right-handed, the
  vehicle's own origin, the forward axis taken from the tail-light meshes when
  the GLB has them (otherwise recorded as assumed at +Z), plus the measured
  bounds and the ground height;
* **attachment points** computed from the GLB's own mesh boxes: four wheel hubs
  (centre, diameter, thickness), front and rear bumper lines, rear top for a
  spoiler, rear underside for an exhaust, left and right side skirts, the roof,
  mirror / headlight / tail-light clusters and an interior anchor. Every point
  carries its envelope, its evidence mesh names and `confidence: computed`;
* **fitment verdicts** for every stored part against every vehicle: the scale
  from the part's own size to the attachment envelope, the proportion delta and
  the interference depth into the vehicle's body box (seat tolerance 0.08 m,
  proportion tolerance 0.35).

Latest state: **97 vehicles** with fitment records, **1326 attachment points**,
and **13 289 part/attachment verdicts**: 4848 `geometric_match`, 3553
`scale_unknown` (KHR_mesh_quantization parts whose accessor bounds are not in
metres), 2746 `interference`, 2132 `no_attachment`, 10 `proportion_mismatch`.

**No confirmed fitment is claimed.** `documented_compatibility_entries` is 0 (no
OEM fitment or part-number evidence exists in the repository), so every record
says `confirmed_fitment: false` and `documented_compatibility: none_recorded`,
and the validator fails if a confirmed fitment ever appears without an evidence
entry. A part whose accessors are quantized is recorded as `scale_known: false`
instead of being given a guessed metric size.

## Workstream C — realistic garage environments

The environment side is evaluated against the same rule: nothing is accepted
automatically. The three surface slots (floor, wall, ceiling) each hold three
accepted real Poly Haven CC0 PBR sets, with source URL, creator, licence,
per-map SHA-256, resolution and size in `metadata.json`; rejected candidates are
recorded with their reason in `data/garage/acquired/decisions.json`.

The generated room shell now writes `TEXCOORD_0` with UVs in metres, so a
1/tile-metre repeat maps a real texture at real scale: the app writes
`repeat = 1/4 m` on the floor and ceiling and `1/3 m` on the walls.

## Application

`garage/index.html` keeps every Phase 6.0 feature and adds:

* a **Real assets** toggle: when on, every generated placeholder whose slot has a
  real acquired model is replaced at its slot by that real model (the
  placeholder→real map is built from `slot_to_placeholders`), and the accepted
  PBR maps are applied to the floor, the walls and the ceiling — the textured
  surfaces render the real texture as authored, and switching the toggle off puts
  the configuration's own palette back;
* **attachment-point placement**: a wheel or tyre swap is placed at the four
  computed wheel hubs with the builder's scale, and a spoiler, bumper, side skirt
  or exhaust is placed at its attachment point instead of the Phase 6.0 bounds
  heuristic (the heuristic is still the fallback when a vehicle has no fitment
  record);
* a **fitment note** under the customization panel that states the verdict, the
  scale, the interference and that it is a geometric check, not a confirmed
  fitment;
* the equipment panel states whether the item on screen is a generated
  placeholder (class D) or a real acquired asset, with its creator and licence.

## Browser verification

Driven in the browser at a pinned commit
(`garage/index.html?config=mechanical_design_01&vehicle=G3D-KHRONOS-CARCONCEPT-001`):

* fitment loaded for the concept car: 15 attachment points (`wheel_FL`,
  `wheel_FR`, `wheel_RL`, `wheel_RR`, `bumper_front`, `bumper_rear`,
  `spoiler_rear_top`, `exhaust_rear`, `side_skirt_L`, `side_skirt_R`, `roof`,
  `interior_anchor`, `mirror_pair`, `headlight_pair`, `taillight_pair`), forward
  axis `+Z`, rear taken from the 2 tail-light meshes, bounds
  `[-1.363, -0.159, -1.94]` … `[1.353, 1.149, 2.417]`;
* 8 real equipment assets and 7 material sets were offered at that moment, with
  the placeholder→real map built from the acquired slots;
* with **Real assets on**: 17 real placements on the floor, textured roles
  `floor`, `wall`, `ceiling`, and the component swaps placed at
  `wheel_FL/FR/RL/RR`, `spoiler_rear_top`, `side_skirt_L/R` (the scene summary
  reported 8 added component GLBs and the attachment ids used);
* the fitment note read: *"fitment: wheel_FL · geometric_match · scale 0.8056 ·
  interference 0 m — the scaled part fits the attachment envelope … (a geometric
  check, not a confirmed fitment)"*;
* with **Real assets off**: the generated placeholders stay on screen and the
  Phase 6.0 behaviour is unchanged (19 placements, 3 component GLBs from the
  bounds heuristic, saved build and load still work).

## CI

`validate.yml` now runs, in order: generate the garage GLBs, build the garage
data, build the fitment records, acquire the real assets (`continue-on-error`,
15 min timeout), write the missing-assets report, validate the garage module
(Phase 6.0 + fitment + acquired), rebuild the index, run the test suite, commit.

Tests added: `tests/test_garage_fitment.py` (real assets kept apart, evidence,
hashes, material maps, decisions, UVs, fitment records, attachment points inside
the vehicle, no confirmed fitment without evidence, verdict counts, app markers)
and the Phase 6.0 suite is unchanged.

## Still open

1. Five equipment slots have no real asset yet: electrical diagnostics, battery
   service, dyno and tuning equipment, industrial furniture, ventilation. Each
   needs a source that publishes it under a redistribution-permitting licence.
2. No real two-post or four-post lift, scissor lift, tyre changer, wheel balancer,
   OBD-II scanner or rolling road exists in the repository.
3. Fitment is geometric only: no OEM dimension, bolt pattern, offset or tolerance
   is recorded, so no fitment is confirmed.
4. An acquired model stands at a placeholder's slot as a real object of that
   role; it is not the same product and the app says so.
5. The acquired equipment is not part of the vehicle asset pipeline's taxonomy:
   it lives in the garage folders, and the garage validator validates it.
