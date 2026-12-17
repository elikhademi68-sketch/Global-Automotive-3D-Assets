# OEM cross-reference report (generated)

The engine reads `07_TOOLS_AND_CONVERSION/Intelligence/oem_cross_reference.json`
and accepts an entry only with an https evidence URL, an evidence date and a source; a
state A entry also needs an OEM part number and a state B entry a fitment statement.

- Accepted entries: **0**
- Rejected entries: **0**
- Entries in the drop: **0**
- Assets in state A: **0**
- Assets in state B: **0**
- Assets in state C: **726**

## Catalogue sources investigated

| Source group | Status | Notes |
| --- | --- | --- |
| OEM and licensed parts catalogues (manufacturer parts portals such as Peugeot, Renault, Toyota, Hyundai/Kia parts catalogues; regional parts catalogues) | not_searched | Requires an account or license agreement on every portal; no terms were reviewed in this phase and no part number was copied. |
| Public parts-catalogue sites (parts cross-reference databases) | not_searched | Public interfaces exist, but redistribution/terms and data quality were not verified in this phase; a source only becomes a source once its terms are recorded. |
| Service and workshop documents | not_searched | Not distributed with any stored asset; no fitment document is in the repository. |

## What the engine supports once evidence exists

- OEM part number, alternative part numbers and superseded part numbers per asset.
- Vehicle application (vehicle id, model year, engine code, transmission code).
- A compatibility confidence of `verified` (A), `source_supported` (B) or `unknown` (C).
- The viewer badge, OEM part number search and compatibility panel read these fields.

No OEM part number was fabricated and none was copied from a source whose terms were not
reviewed. Adding a real entry is a one-line change to the drop followed by the builder.
