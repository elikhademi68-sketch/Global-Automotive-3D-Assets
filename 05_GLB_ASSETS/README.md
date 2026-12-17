# 05 — GLB assets (runtime format)

`Complete_Vehicles/` holds complete-vehicle GLB files; each asset has its own
folder (`metadata.json`, the `.glb`, `preview.*`).

`Individual_Components/` and `Exploded_Views/` are index-only folders: their
assets live in `03_GENERIC_AUTOMOTIVE_COMPONENTS/` so no binary is duplicated.
See `Individual_Components/README.md` and `Exploded_Views/README.md`.

All files here are validated on every push by
`.github/workflows/validate.yml` (GLB container parse, triangle count, sha256).
