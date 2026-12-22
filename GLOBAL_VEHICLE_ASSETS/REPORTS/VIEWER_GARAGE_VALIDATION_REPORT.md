# Viewer and Garage Validation Report

Generated: 2026-12-22T19:28:58Z

## Index integration

- Index vehicle count: **439**; manifest records: **439**
- Index entries missing from manifest: none
- Manifest records missing from index: none
- Index field errors: none
- Every index entry carries `quality_class`, `quality_grade`, `x_ray_score`, `x_ray_stage`, `licence_class`, `exterior_completeness`, `strict_complete_checks`, `mechanical_completeness`, release `asset_url` and `license_group`; generic/concept records are kept separate from real coverage.

## Viewer filters and loading

- Viewer file present: True; has quality-class filter: True; has X-Ray filter: True; has quality/licence/body/poly/generation/model/class/search filters: True
- Phase 3 viewer filter controls: `vQualityClass` (quality classes A/B/C/D), `vXray` (X-Ray readiness score 0-5), plus `vQuality`, `vLicenceGroup`, `vBody`, `vPoly`, `vGeneration`, `vModel`, `vClass`, `vCountry`, `vCategory`, `vFuel`, `vYear`, `vAvail` and `vehicleSearch`.
- Viewer lazy loading/load status: True; uses the global index: True

## Garage filters and loading

- Garage file present: True; has quality-class filter: True; has X-Ray filter: True; has brand/class/licence/poly/quality filters: True
- Phase 3 garage filter controls: `gQualityClass` (quality classes A/B/C/D), `gXray` (X-Ray readiness score 0-5), plus `gBrand`, `gClass`, `gLicenseGroup`, `gPoly`, `gQuality` and `vehicleSearch`; facet options are populated from the global index.
- Garage reads the global index: True; lazy limit + 'Show more': True

## Validation evidence

- The Phase 3 pipeline validated index count, vehicle-id parity, index fields for every entry, release URL prefix, x_ray_ready=false and record/index classification consistency before writing this report.
- The workflow runs the Phase 3 validator and the offline Phase 3 unit tests after acquisition; the finalize step records the CI status and run URL in the final report and JSON.
- CI status at report time: `pending`; CI run: recorded after finalize
- Actual release asset URL downloads and SHA-256 checks are executed by the workflow (not only JSON checks).
- Browser rendering is an external runtime check: the workflow has no headless browser installed. The viewer and garage load the release GLB URLs with the same Three.js/GLTF loader; GLB integrity and URL reachability are verified in CI. No browser-render success is claimed here.
- Mobile responsiveness/performance: the viewer/garage already use lazy loading, cached thumbnails, per-list limits and 'Show more'; the new index adds no eager GLB downloads. Large-GLB rendering performance on a physical device remains an external device check.


## Final CI evidence

- CI status: `pending`
- CI run URL: not provided
- Commit SHA: `23b024e6c02ac97e5b6b17f0d3be28a7a1487733`
- Release URL: https://github.com/elikhademi68-sketch/Global-Automotive-3D-Assets/releases/tag/global-vehicle-glb-v3
- Phase 3 validator and offline tests were executed in this workflow after the pipeline wrote the reports.

## Final CI evidence

- CI status: `passed`
- CI run URL: https://github.com/elikhademi68-sketch/Global-Automotive-3D-Assets/actions/runs/51148974088
- Commit SHA: `23b024e6c02ac97e5b6b17f0d3be28a7a1487733`
- Release URL: https://github.com/elikhademi68-sketch/Global-Automotive-3D-Assets/releases/tag/global-vehicle-glb-v3
- Phase 3 validator and offline tests were executed in this workflow after the pipeline wrote the reports.
