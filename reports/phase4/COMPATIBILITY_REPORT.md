# Compatibility report (generated)

Three compatibility states are used, exactly as defined in the Phase 4 brief:

- **A** - Verified OEM compatibility - manufacturer or OEM source names the part number and fitment
- **B** - Source-supported compatibility - the source documents fitment (catalogue listing, year range) but not an OEM part number
- **C** - Generic / unknown compatibility - no fitment evidence; visual or generic part only

Counts:

| State | Assets |
| --- | --- |
| A | 0 |
| B | 0 |
| C | 656 |

## Rules applied

- State A needs an OEM part number or an OEM fitment document recorded in the asset's metadata.json; no asset carries one in Phase 4, so no asset is state A.
- State B needs the asset's own source page to state fitment to a vehicle; no approved source states fitment for any stored asset, so no asset is state B.
- Everything else is state C: generic or unknown compatibility. Compatibility is never inferred from visual similarity, part name or bounding box.
- Vehicle records list compatible components by category only, and carry the vehicle record's own generic_proxy_asset_ids and applicable_generic_component_asset_ids unchanged.

## Vehicle records

| Vehicle record | Manufacturer | State | OEM verified components | Compatibility file |
| --- | --- | --- | --- | --- |
| BMW_X5_2024 | BMW | C | 0 | data/compatibility/vehicles/BMW_X5_2024.json |
| Dena | Iran Khodro | C | 0 | data/compatibility/vehicles/Dena.json |
| Hyundai_Tucson_2024 | Hyundai | C | 0 | data/compatibility/vehicles/Hyundai_Tucson_2024.json |
| Kia_Sportage_2024 | Kia | C | 0 | data/compatibility/vehicles/Kia_Sportage_2024.json |
| Mercedes-Benz_E-Class_2024 | Mercedes-Benz | C | 0 | data/compatibility/vehicles/Mercedes-Benz_E-Class_2024.json |
| Peugeot_206 | Peugeot | C | 0 | data/compatibility/vehicles/Peugeot_206.json |
| Peugeot_Pars | Pars Khodro | C | 0 | data/compatibility/vehicles/Peugeot_Pars.json |
| Porsche_Cayenne_2024 | Porsche | C | 0 | data/compatibility/vehicles/Porsche_Cayenne_2024.json |
| Pride | SAIPA | C | 0 | data/compatibility/vehicles/Pride.json |
| Samand | Iran Khodro | C | 0 | data/compatibility/vehicles/Samand.json |
| Shahin | SAIPA | C | 0 | data/compatibility/vehicles/Shahin.json |
| Tesla_Model_Y_2024 | Tesla | C | 0 | data/compatibility/vehicles/Tesla_Model_Y_2024.json |
| Toyota_Camry_2024 | Toyota | C | 0 | data/compatibility/vehicles/Toyota_Camry_2024.json |

No OEM part number, engine code or fitment document exists in any stored metadata.json, so every
asset and every vehicle record is state C. OEM part numbers are indexed as empty and the viewer
reports "no OEM part number records" rather than guessing.
