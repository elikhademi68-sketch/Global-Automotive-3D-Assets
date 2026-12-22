# GLOBAL_VEHICLE_ASSETS

Expansion layer on top of the preserved 175 Milestone 2 real vehicles. It
combines multiple licensed sources, builds a worldwide vehicle discovery
catalog, and writes the required global reports and Viewer/Garage index.

- Existing `REAL_VEHICLE_ASSETS/` files and metadata are preserved unchanged.
- New GLBs are uploaded as GitHub Release assets under `global-vehicle-glb-v1`;
  the central manifest records each `asset_url` and SHA-256.
- New assets are not committed directly into the git tree.
- `GENERIC_VEHICLE` and `CONCEPT_VEHICLE` entries are kept separate from real
  production vehicles and never counted as real.
- `x_ray_ready` is false for every entry until parts are actually separated.
- The automated workflow is `.github/workflows/global_vehicle_acquisition.yml`;
  it is rerunnable and reuses records already present in the manifest.
