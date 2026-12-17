# Live viewer verification (Phase 5.2, Workstream F)

What was opened in a real browser, what it returned, and what was found and fixed.
Every "pass" below is a value read back from the page through
`window.__viewerState` / `window.__viewerApi`. The viewer is served from githack at
a full commit SHA, because the branch URL serves a cached older copy.

| Check | Commit served | Result |
| --- | --- | --- |
| Index and Phase 5.2 documents load | `98301a71812f27102643c001e0799c60b0ac11a2` | `status: index-ready`; `dataFiles` all true: vehicles, manufacturers, compatibility, exploded, hierarchy, iranian, systems, oem, mechanical, engine, components |
| Mechanical system dimension | same | `systemCount: 14`; `systems`: 14 systems, 726 assigned, 0 unassigned, 698 by category default, 28 by subcategory override |
| System filter options | same | "All mechanical systems (14)", "Engine (139)", "Transmission (21)", "Drivetrain (28)", "Suspension (44)", "Steering (18)", … |
| Filter `system=drivetrain` | same | `filteredCount: 28`; URL `?system=drivetrain`; the first rows are all-wheel-drive conversions listed under `Transmission_Components` |
| Search `peugeot` | same | `filteredCount: 10` (assets listed for the Peugeot vehicle records, matched through the vehicle names) |
| OEM identification data | same | 1435 assets: CONFIRMED 0, HIGH_CONFIDENCE 0, POSSIBLE 0, UNKNOWN 1435 |
| Compatibility engine data | same | components A 0, B 0, C 726, D 0; vehicles C 13 |
| Mechanical validation data | same | STRUCTURALLY_VALID 94, VISUALLY_EXPLODED 94, SEMANTICALLY_CLASSIFIED 94, MECHANICALLY_VERIFIED 0 |
| Load `G3D-KHRONOS-CARCONCEPT-001` | same | `status: ready`; entity badge "complete vehicle · exploded assembly"; 101 tree rows; levels to depth 2 |
| Exploded node reference | same | `matchMethod: gltf_node_index`, `matchedByIndex: 109` mesh objects, `matchedByName: 0` |
| Component tree | same | 101 rows, 10 child groups; the first row reads "BodyUnderside · node-0 · level 0 · 39 child node(s) · mesh 0" |
| Select component | same | `selectComponent('node-0')` → component panel: node-0, BodyUnderside, parent null, mesh index 0, level 0, local and world position 0,0,0, exploded offset 0.01258, -1.19319, -0.57518, evidence text, `mesh_matched: true` |
| Hide / show | same | hiding node-0 → `hiddenMeshes: 1`; Show all → 0; Hide all → 109 (every mesh object of the loaded asset) |
| Isolate | same | `isolateComponent('node-0')` → `isolated: node-0`, `hiddenMeshes: 108` |
| Exploded slider | same | `setExplode(1)` → `factor: 1`, 109 mesh objects moved, basis `computed_radial_from_assembly_centre`, mechanical claim false |
| Reset transforms | same | `resetTransforms()` → `factor: 0`, `matched: 0`, `hiddenMeshes: 0`, `transformResets: 1` |
| Reset camera | same | `resetView()` keeps the asset framed: world size 2.716 × 1.308 × 4.357 m |

## Defects found and fixed during the live verification

1. **The exploded slider fell back to name matching.** The first version read the
   parser's node association as `{ type: 'nodes', index }`, but three's
   `GLTFParser` stores it as `assoc.nodes = nodeIndex` (and `assoc.meshes` for the
   mesh). Every mesh therefore fell through to the name fallback: 84 of 101
   components matched by name, 0 by node index. Fixed to read `assoc.nodes` first,
   with the older shape kept as a fallback. After the fix the live page reports
   `matchMethod: gltf_node_index` and matches every mesh node of the record.
2. **The assembly panel mixed two counts.** It printed "matched meshes 109 of 101
   nodes" because 109 mesh objects belong to 101 glTF nodes. Fixed: the panel now
   reads "matched components N of 101 nodes (method) · meshes moved M"; the state
   keeps `matched` (components) and `meshesMoved` (mesh objects) apart.
3. **A concurrent validate run reverted a verified download record.** The
   acquire-release workflow committed three verified Release-asset downloads, then
   the validate workflow's bot commit, replaying its older checkout, overwrote
   `data/acquisition/release_downloads.json` with the pending state. Fixed in
   `validate.yml`: on a rejected push the retry restores `data/acquisition` and the
   two acquisition reports from `origin/main` before staging. Re-running both
   workflows after the fix kept the three verified records.

## Not verified live

- The three verified Release-asset GLBs (single-node Mint vehicles) were verified
  by the download workflow (size, SHA-256, GLB parse), not opened in the browser.
- The 609 pending Release-asset vehicles were not opened: their GLB is served from
  `asset_url`.
- The viewer's own steps are checked at the commit named above; the last commit of
  this phase changes only the wording of the assembly panel counter (7 lines), and
  is checked by CI.
