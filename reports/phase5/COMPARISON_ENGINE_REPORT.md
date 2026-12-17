# Comparison engine report (generated)

`viewer/index.html` has a comparison mode: add two assets from the asset list, then open the
Compare tab. Both GLBs are loaded into one scene at a shared scale, side by side, with
synchronised rotation and zoom (one camera, one orbit control), and the panel compares:

- 3D geometry (loaded in the same viewport, world size from each loaded scene).
- Bounding-box dimensions (world metres from the loaded meshes).
- Triangle count, mesh count, material count and texture count.
- Available metadata (accuracy class, scale confidence, licence, attribution, source, storage).
- Compatibility evidence and state of each asset.

The panel states: geometric comparison is not engineering interchangeability; two visually
similar parts are not necessarily interchangeable. No comparison result sets a compatibility
state.

Comparison is computed in the browser from `data/components/<Category>.json` records and the
loaded GLBs; 725 component records are available to compare.
