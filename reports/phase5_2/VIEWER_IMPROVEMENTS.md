# Viewer improvements (Phase 5.2, Workstream F)

`viewer/index.html` was extended, not replaced: the Phase 3 viewer, the Phase 4
intelligence panels, the Phase 5.1 paging and previews, the compare mode, the
shareable links and the test hooks (`window.__viewerState`, `window.__viewerApi`)
all keep working. This file lists what Phase 5.2 added, which data each feature
reads, and what it does not claim.

## What was added

| Feature | Behaviour | Data source |
| --- | --- | --- |
| Search by manufacturer | The brand select lists the 46 curated manufacturers; the search box also matches the brand field and the vehicle names that list an asset | `data/manufacturers/index.json`, `data/vehicles/*.json` |
| Search by vehicle brand, model and year | The vehicle and year selects and the search box (vehicle names come from the vehicle records' applicable and proxy lists) | `data/vehicles/<id>.json` |
| Search by component or part | The search box matches asset id, component name, category, system and OEM part numbers | `ASSET_INDEX.json`, `data/components/*.json` |
| Filter by mechanical system | A new `system` filter with the 14 systems of `data/systems/index.json` and their asset counts; the chosen system is written to the URL as `?system=` | `data/systems/index.json` |
| Entity kind badges | A badge names what is loaded: `complete vehicle` or `individual component`, plus `exploded assembly` when the asset has an exploded record; a component assembly is the node group of an asset in the tree | `ASSET_INDEX.json`, `data/exploded/index.json` |
| Interactive component tree | Every node of the loaded exploded assembly is listed with its id, level, child count and mesh index; a parent edge is shown as a glTF scene-graph edge | the assembly record; `data/exploded/hierarchies.json` holds the same tree for every assembly |
| Select a component | Clicking a tree row (or a mesh in the 3D view) highlights it and fills the Selected component panel with id, name, parent, level, mesh index, local and world position, exploded offset, evidence and `mechanical_relationship_claimed` | the assembly record |
| Hide / show a mesh | Each tree row has a hide/show control; Show all and Hide all apply to the loaded asset | the loaded scene |
| Isolate the selected component | Hides every other mesh of the asset | the loaded scene |
| Reset transforms | Restores every mesh's original position, quaternion and scale and sets the exploded slider to 0; the original transforms are kept at load so an offset never accumulates | the loaded scene |
| Reset camera | Re-frames the loaded asset (or the comparison) from its bounding box | the loaded scene |
| Reliable exploded references | The exploded slider matches a mesh to its recovery node by the glTF parser's node association (`assoc.nodes`) and falls back to a name-plus-occurrence match only when no association exists; the method used and both counts are recorded in `state.exploded.matchMethod` | the glTF parser of the loaded file |
| Multi-level assembly navigation | The tree is drawn at the node's level (indented), so a 2-, 3- or 4-level hierarchy is walked level by level | the assembly record's `assembly_hierarchy` |
| Component metadata panel | The Selected component panel above | the assembly record |
| OEM identification display | Confidence (`CONFIRMED`, `HIGH_CONFIDENCE`, `POSSIBLE`, `UNKNOWN`), verification status, OEM part numbers, manufacturer ids, applicable vehicles, source, evidence and recorded date | `data/oem/index.json` |
| Compatibility evidence display | The engine state, the confidence score, the decision rule, the candidate and compatible vehicles, and a rule-by-rule evidence trail | `data/compatibility/engine.json` |
| Data confidence indicators | Accuracy class, OEM identification confidence, engine state and score, the mechanical validation states true for the asset and the component identity confidence | `data/oem/index.json`, `data/compatibility/engine.json`, `data/mechanical/validation.json` |
| Missing-data explanations | A list of what is absent for the loaded asset: no OEM part number, no manufacturer identity, no component record, no mechanically verified assembly, completeness not verifiable, GLB served from a release asset | the same documents |

## What it does not claim

- A compatibility state is still a component-record fact: a complete vehicle shows
  `not applicable (a complete vehicle has no component record)`.
- The exploded slider is still a radial visualisation: the assembly panel repeats
  `mechanical_relationship_claimed: false` beside the tree.
- A parent edge in the tree is a glTF scene-graph edge, not a mechanical joint.
- A missing field is shown as `null` with its reason; the viewer never fills a
  field in.

## Performance

The list stays paged (250 items per page with Show more), thumbnails are lazy, and
the component tree is drawn only when a complete vehicle with an exploded record
is loaded. The four new data documents are fetched once at boot; their sizes are
compact summaries (`data/oem/index.json`, `data/mechanical/validation.json`,
`data/compatibility/engine.json`, `data/systems/index.json`).

## Live checks

The live browser checks made against the published page are recorded in
[`LIVE_VIEWER_VERIFICATION.md`](LIVE_VIEWER_VERIFICATION.md).
