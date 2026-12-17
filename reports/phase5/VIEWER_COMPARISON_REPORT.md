# Viewer and comparison report

`viewer/index.html` is one page: the sidebar (filters, manufacturer tree, asset list) and
the 3D viewport with its HUD. Nothing here is a claim that the viewer rendered without
error: the checks that ran are named at the end.

## Comparison mode

- Two stored assets are loaded into one scene at a shared scale and placed side by side.
- One camera and one orbit control, so rotation and zoom stay synchronised.
- The panel compares, row by row, with `null` where a field has no value:

| Compared field | Where it comes from |
| --- | --- |
| Asset id, name, category, subcategory | `ASSET_INDEX.json` and `data/components/<Category>.json` |
| World size in metres | the loaded GLB, measured from the scene (Box3), not the accessor bounds |
| Documented dimensions | the component record's `technical_accuracy.known_dimensions` |
| Triangles, meshes, materials, textures | counted from the loaded GLB as it renders |
| Accuracy class, scale confidence, geometry source | the derived component record |
| Licence and attribution required | `metadata.json` |
| Compatibility state and evidence | `data/components/<Category>.json` (state A, B or C) |
| OEM, alternative and superseded part numbers | the accepted OEM cross-reference entry, `null` when none |
| Metadata available, source | `metadata.json` presence and the source URL |

**The comparison states its own limit in the panel:** `Visual comparison only - not an
interchangeability or fitment claim.` Two parts that look alike are not therefore
interchangeable, and a matching bounding box is not a fitment. No comparison result sets or
changes a compatibility state; only an evidence-backed OEM cross-reference entry does that.

## The shareable link

The filters are written into the page URL as they change and restored on load:

`?brand=`, `?vehicle=`, `?year=`, `?category=`, `?accuracy=`, `?licence=`,
`?compatibility=`, `?part=` (the search text), `?asset=`, `?tab=` (compare or assemblies).
`?compat=` is still read when a link uses it, and `?q=` still works in place of `?part=`.
A copy-link button copies the current URL.

## The rest of the page

| Area | Behaviour |
| --- | --- |
| Filters | manufacturer, vehicle, year, category, accuracy, licence, compatibility state, search text |
| Manufacturer tree | manufacturer -> vehicle model -> component categories -> components, from `data/hierarchy/index.json`; a node with no stored data shows an empty state, selecting a node filters the list |
| X-Ray | opacity slider over the loaded materials |
| Part pick | raycast on click, the picked mesh is highlighted and named |
| Exploded view | slider over the assembly record from `data/exploded/index.json`, labelled as a computed visualisation |
| Compatibility panel | state badge, confidence, OEM and alternative part numbers, compatible vehicles, evidence |
| Iranian-market panel | the 21 Iranian vehicles from `data/iran_vehicles/index.json` |
| Mobile layout | single column, scrollable sidebar, touch-sized controls |

The list and the compare picker cover 1435 stored assets, 726 of them components;
a whole vehicle can be compared with a component, which is how a generic stand-in is judged
against a real model.

## What was checked, and what was not

- The report data the viewer reads (`ASSET_INDEX.json`, `data/hierarchy`, `data/vehicles`,
  `data/compatibility`, `data/exploded`, `data/iran_vehicles`, `data/components`) is validated
  by `07_TOOLS_AND_CONVERSION/Intelligence/validate_intelligence.py` and
  `07_TOOLS_AND_CONVERSION/Validation/validate_repo.py` on every push.
- The viewer itself is checked by loading it in a browser and reading
  `window.__viewerState` and `window.__viewerApi`; a claim about how a particular page
  rendered belongs in the changelog or commit message where that check was made, not here.
