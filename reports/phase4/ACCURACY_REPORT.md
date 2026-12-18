# Technical accuracy report (generated)

Accuracy classes come from each asset's `accuracy_class` field; scale confidence is derived from
the asset's `units_and_dimensions` note and its source (see the builder's `scale_confidence_for`).

| Accuracy class | Assets |
| --- | --- |
| B | 329 |
| C | 26 |
| D | 1091 |

| Scale confidence | Components |
| --- | --- |
| measured | 329 |
| normalised | 42 |
| source_documented | 12 |
| unknown | 354 |

- Components whose GLB declares `KHR_mesh_quantization` (accessor bounds are quantization-space, not metres): **329**
- Known physical dimensions are recorded only where the source states them (SimReady: measured at real scale;
  vinish.dev: listing dimensions; Mint and kayquer: catalog-normalised visual scale only).
- No physical dimension was invented by this builder: `known_dimensions` is copied from the asset's
  `units_and_dimensions.documented_dimensions_m` or `.dimensions_m` and stays null when absent.

## By source

| Source | Assets | Licence | Bytes | Storage |
| --- | --- | --- | --- | --- |
| kayquer-car-parts | 190 | CC0-1.0 | 6190504 | repository |
| kayquer-rally-cars | 89 | CC0-1.0 | 17554032 | repository |
| kayquer-wheels-tires | 153 | CC0-1.0 | 14614648 | repository |
| khronos-sample-assets | 3 | CC-BY-4.0 | 17571080 | repository |
| mint-car-parts | 34 | CC0-1.0 | 61570764 | repository |
| mint-cars-catalog | 612 | CC0-1.0 | 1166644560 | github_release |
| mint-originals | 13 | CC0-1.0 | 22216160 | repository |
| nvidia-simready-assemblies | 16 | CC-BY-4.0 | 91732556 | repository |
| nvidia-simready-car-parts | 257 | CC-BY-4.0 | 434078172 | repository |
| nvidia-simready-hvac | 6 | CC-BY-4.0 | 2046692 | repository |
| nvidia-simready-service-parts | 50 | CC-BY-4.0 | 22652660 | repository |
| polyhaven-workshop-equipment | 11 | CC0-1.0 | 32928884 | repository |
| vinish-car-parts | 12 | CC-BY-4.0 | 2220764 | repository |

## Class definitions

- A - verified engineering geometry (none in Phase 4)
- B - high-quality technical model (NVIDIA SimReady measured assets)
- C - approximate but structurally useful (vinish.dev designed parts)
- D - conceptual / visual (AI-generated and low-poly game assets)
