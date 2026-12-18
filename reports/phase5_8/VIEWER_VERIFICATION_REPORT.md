# Viewer verification report (Phase 5.8, hand-checked)

Checked in the in-app browser on the published viewer at commit `f3f210a`
(https://raw.githack.com/elikhademi68-sketch/Global-Automotive-3D-Assets/f3f210a/viewer/index.html?tab=vehicles),
after the Phase 5.8 collect run committed `f3f210a`.

## Vehicles tab header

`819 of 819 vehicle(s) — real photographs 282, model preview images 99, complete
GLB 196 · catalog: 94 of 96 with photographs, 3 with a GLB`

This matches `data/collection/index.json` (counts: vehicles 819, images 381 = 282
real + 99 previews, glb_models 196, catalog_vehicles_with_glb 3).

## Lamborghini Aventador LP 700-4 (new production match)

- Row: `Lamborghini Aventador LP 700-4 supercar · petrol · Italy · images + GLB · 3 image(s) · GLB`.
- Detail panel: canonical vehicle id `lamborghini-aventador-lp700-4`, Lamborghini /
  Aventador / LP 700-4, 2011–2022, coupe, supercar, petrol, Italy, Europe,
  3 photographs, **Asset class: production vehicle (catalog match)**.
- Complete GLB: `assets/vehicles/Europe/Lamborghini/Aventador/LP-700-4/3d/lamborghini-aventador-lp700-4.glb
  · 1037826 triangles · CC-BY-4.0`.
- GLB licence basis shown: README.md licence statement — "( FREE ) Lamborghini
  Aventador LP 700-4" by SDC PERFORMANCE™️, licensed under CC BY 4.0.
- GLB source shown: `https://github.com/gilddelgado/aurelion/blob/main/assets/models/aventador-lp700-4.glb`.
- "Show 3D model" loaded it: status
  `loaded assets/vehicles/Europe/Lamborghini/Aventador/LP-700-4/3d/lamborghini-aventador-lp700-4.glb
  (meshopt decoder active)`; the model panel reported 1037826 triangles,
  101 meshes, CC-BY-4.0 and the raw GitHub source URL.

## Volkswagen Passat B8 (not misrepresented)

- Row: `Volkswagen Passat B8 passenger_car · diesel · Germany · images only · 3 image(s)`.
- Detail panel: **Asset class: no GLB yet**. After the Mudkip plush (an Easter egg
  stored in that project) was rejected as not the Passat, the Passat holds only
  its three Commons photographs and is not shown as a GLB or catalog match.

## Earlier matches

BMW M3 E30 and Tesla Model 3 were verified live in Phase 5.7 (commit `aaab331`);
their records and files are unchanged in this commit, and the header above still
counts them (catalog 3 with a GLB = BMW M3 E30, Tesla Model 3, Lamborghini
Aventador LP 700-4).

## Notes

- The Vehicles tab lists only vehicles with a photograph or a GLB they actually
  hold; the 196 complete GLBs include the 193 generic vehicles that are never
  labelled production (the generic detail still says "generic vehicle (complete
  GLB; not a catalog production-car match)").
- No viewer code was changed in Phase 5.8; the viewer read the regenerated index
  and vehicle metadata written by the collect run.
