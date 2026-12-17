# Viewer improvements (Phase 4)

`viewer/index.html` is the single-page Three.js viewer. Phase 4 adds the intelligence data on top
of the Phase 3 viewer without removing any existing behaviour (`window.__viewerState` and
`window.__viewerApi.loadAssetId` keep working).

| Feature | Data source |
| --- | --- |
| Manufacturer, vehicle model, production year, component category and compatibility filters | `data/vehicles/index.json`, `data/manufacturers/index.json`, `data/compatibility/index.json` |
| Search by OEM part number, component name or vehicle model | `ASSET_INDEX.json`, `data/vehicles/index.json` (`data/compatibility/index.json` oem_part_number, empty in Phase 4) |
| Vehicle component navigation panel (vehicle -> component category -> compatible generic assets) | `data/compatibility/vehicles/<vehicle_id>.json` |
| Part highlight on click (raycast pick, emissive tint) | loaded GLB materials |
| Exploded view slider | `data/exploded/index.json` -> `06_METADATA/Exploded_Views/*_exploded_assembly.json` |
| Component metadata panel (accuracy, scale confidence, compatibility state, licence, attribution, source, storage) | `data/components/<Category>.json` |
| Mobile layout: compact header, scrollable side panel, touch-friendly controls | viewer CSS |

Exploded-view offsets are a radial visualisation computed from each node's world transform. The
assembly record states `mechanical_relationship_claimed: false`: the view never labels an offset as
a mechanical connection.

Live loading checks are made in a browser against the published `viewer/index.html`; the viewer's
`window.__viewerState` reports load status, meshopt readiness, size in metres, mesh/material/texture
counts, pick state and exploded offset.
