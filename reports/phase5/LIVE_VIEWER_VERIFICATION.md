# Live viewer verification

This records what was opened in a real browser and what it returned, and what was found and
fixed. Nothing below is inferred from the source code: each "pass" is a value read back from
the page in the browser.

## How the viewer was reached

The viewer is served from the repository. Two CDN routes served stale copies of the
repository, so every test below uses a URL pinned to a full commit SHA on githack, which
returns the files of that commit.

| Route | What it returned |
| --- | --- |
| `raw.githack.com/.../main/viewer/index.html` | cached older commit: viewer that counts 658 assets |
| `cdn.statically.io/gh/.../main/viewer/index.html` | cached older commit: index with 1365 assets |
| `raw.githack.com/.../<full-sha>/viewer/index.html` | the viewer and index of that commit |

Tested URLs:

- `https://raw.githack.com/elikhademi68-sketch/Global-Automotive-3D-Assets/8b846a2df72208957f46d8c02dfd838d96764b39/viewer/index.html`
  (the final commit of this phase: viewer, assets and the 94 exploded records);
- the same URL at `dc3f11dbb444577354947ca5b170a4955580aa66` for the checks made before the
  last exploded records existed.

The page exposes `window.__viewerState` and `window.__viewerApi`
(`loadAssetId`, `selectVehicle`, `setFilters`, `setMode`, `compare`, `clearCompare`,
`setExplode`, `getState`), which is what the tests read. Loading a GLB takes about 10 s, so
the state was read in a separate evaluation after the load.

## Results at `8b846a2df72208957f46d8c02dfd838d96764b39`

| Check | Result |
| --- | --- |
| Index loaded | `status: index-ready`, 1435 assets, 13 vehicle records, 46 manufacturers |
| Data files fetched | `vehicles`, `manufacturers`, `compatibility`, `exploded`, `hierarchy`, `iranian`, `components` all `true` |
| Vehicle hierarchy | 267 nodes in the tree |
| Iranian catalog | 21 vehicles |
| Compatibility counts | A 0, B 0, C 726 — the 726 component records, not the 1435 assets |
| Compatibility filter labels | "A — verified OEM (0)", "B — source supported (0)", "C — generic (726)" |
| Filter `compatibility=C` | 726 results; "Show more (476 of 726 remaining)" |
| Paging | 250 items rendered, "Show more (1185 of 1435 remaining)" on the unfiltered list |
| Thumbnails | lazy 44 px images; the ones in view load at 384 × 384 px |
| Items without a preview | 60 of the first 250 have no preview image and show an empty placeholder |
| Assemblies tab | 10 systems, each "0 verified · 94 visual"; 94 exploded visualisations listed |
| Exploded load, Mint SUV `G3D-MINT-GEN-SUV-LOWPOLY-001` | 5 of 5 nodes matched, `computed_radial_from_assembly_centre`, mechanical claim false |
| Asset HUD preview | shown for `G3D-MINT-GEN-SUV-LOWPOLY-001` and for `G3D-KHRONOS-CARCONCEPT-001` |
| Complete vehicle compatibility state | `compatState: null`; info line "compatibility state: not applicable (a complete vehicle has no component record)" |
| Metadata panel state | `compatibility_state: null` for a complete vehicle, `C` for a component |
| Compare: complete vehicle vs component | 20 rows; compatibility state row "not applicable (complete vehicle)" vs "C"; visual-only warning present |
| Search and filters | each filter was reset before the next test (the filter setter only sets the keys it is given) |

Earlier tests at `dc3f11dbb444577354947ca5b170a4955580aa66` (same viewer code, fewer exploded
records) confirmed the same index, filters and search results and the comparison of
`G3D-KHRONOS-CARCONCEPT-001` with `G3D-SIMREADY-COOLINGSYSTEM-RADIATOR-C01`, and loaded
`G3D-SIMREADY-COOLINGSYSTEM-RADIATOR-A01` with the meshopt decoder active.

## Defects found in the live viewer, and their fix

1. **A compatibility state was shown for every asset.** The viewer counted the filtered
   list as if all 1435 assets had a component record, so the compatibility filter reported
   1435 assets in state C and the state count summed to 1435 instead of 726. A complete
   vehicle has no component record, so it has no state. Fixed: the state is read from the
   component record only, the counts skip assets without a record, and a complete vehicle is
   reported as "not applicable".

2. **The list rendered 1435 items at once.** Fixed: 250 per page with "Show more", which
   adds 250 at a time, and a 44 px lazy thumbnail per item.

3. **List items had no image, and the loaded asset had no preview.** Fixed: a thumbnail
   built from the asset's `preview_path` (nothing is invented for an asset without one) and
   a preview image in the HUD of the loaded asset.

4. **The compare table and the metadata panel printed "state C" for a complete vehicle.**
   The compare row used `'C'` as the fallback for a missing record and the metadata panel
   hard-coded `'C'`. Fixed: compare says "not applicable (complete vehicle)" and the
   metadata panel reports `null` for a complete vehicle.

All four fixes were tested live at commit `8b846a2` as listed in the table above. The
tests in `tests/test_viewer_compatibility.py` guard the text and the hooks that carry them.

## Not verified

- 190 of the first 250 items have a preview image; 60 have none. Whether every asset with a
  `preview_path` has a file that decodes was checked by the test suite for file presence,
  not by opening all 1435 images in the browser.
- The exploded slider was exercised on `G3D-KHRONOS-CARCONCEPT-001`: 84 of 101 components
  matched a GLB mesh name and move; the rest stay in place. The other 93 records were not
  opened one by one in the browser; the test suite reads all of them from the files.
- The Release-asset complete vehicles (612) were not loaded: their GLB is served from a
  GitHub Release asset URL and is not in the repository tree.
