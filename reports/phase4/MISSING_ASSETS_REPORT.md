# Missing assets report (generated)

This report lists component types that still have no stored asset, and the state of the search for
each one. A type is only called "not found" for a source that was actually inspected; anything not
checked is marked "not searched".

## Discovery coverage states used

- `found_and_approved` - asset found, licence permits redistribution, stored
- `found_but_unlicensed` - found but no redistribution permission (external link only)
- `found_but_invalid` - found but failed validation
- `found_not_acquired` - a candidate file name exists in an inspected source but was not downloaded, licence-verified or validated
- `not_found_in_checked_sources` - checked and no qualifying asset found
- `not_searched` - source or layer not inspected yet

| Component group | Status | Checked sources / evidence |
| --- | --- | --- |
| HVAC air ducts and vents (`hvac_air_ducts`) | found_and_approved | source_probe.json keyword_buckets / prefixes_all, and the HVAC assets in data/components/HVAC_System.json |
| AC compressor (`hvac_ac_compressor`) | not_found_in_checked_sources | source_probe.json keyword_hits.hvac (false positives listed) and mint_catalog.keyword_buckets.hvac |
| HVAC condenser (`hvac_condenser`) | not_found_in_checked_sources | source_probe.json keyword hits and the stored HVAC_System / Cooling_System assets |
| HVAC evaporator (`hvac_evaporator`) | not_found_in_checked_sources | source_probe.json keyword hits and the car-parts slug list |
| HVAC blower motor (`hvac_blower_motor`) | not_found_in_checked_sources | source_probe.json keyword hits |
| HVAC control unit (`hvac_control_unit`) | not_found_in_checked_sources | source_probe.json keyword hits |
| Expansion valve (`hvac_expansion_valve`) | not_found_in_checked_sources | source_probe.json keyword hits |
| Bolts, nuts, washers, screws (`fasteners_bolts_nuts_washers`) | found_and_approved | acquisition_plan.json sources nvidia-simready-service-parts and the stored assets in data/components/Fasteners_And_Small_Parts.json; source_probe.json prefixes_all and keyword_hits.fasteners |
| Clips, brackets, connectors, mounting hardware (`fasteners_clips_brackets_connectors`) | found_and_approved | acquisition_plan.json source nvidia-simready-service-parts and hardware_ assets in data/components/Fasteners_And_Small_Parts.json; source_probe.json prefixes_all |
| CVT transmission, torque converter (`transmission_cvt`) | not_found_in_checked_sources | acquisition_plan.json part_map / slugs and data/components/Transmission_Components.json |
| Brand-specific vehicle models (BMW, Mercedes-Benz, Toyota, Hyundai, Kia, Peugeot, Iran Khodro, SAIPA, Pars Khodro) (`brand_specific_models`) | found_but_unlicensed | source_probe.json github_brand_search, 06_METADATA/Models/*.json and data/vehicles/index.json |
| OEM part numbers and fitment lists (`oem_part_numbers_fitment`) | not_searched | compatibility states in data/compatibility/index.json are computed from the stored metadata; no OEM field exists in any metadata.json, so every asset is state C. |

## SimReady directory probe (from `source_probe.json`)

| Probe field | Value |
| --- | --- |
| generated_utc | 2026-12-18T10:17:08Z |
| HF GLB files in glb/ | 2595 |
| Prefixes in glb/ | 192 |
| Prefixes listed in prefixes_all | 192 |
| Keyword hits: hvac | 20 |
| Keyword hits: fasteners | 80 |
| Keyword hits: engine | 80 |
| Keyword hits: electrical | 39 |

Prefixes in the SimReady `glb/` histogram that name a fastener: **1**: screw:1:338552:screw_high_res

Those prefix entries read `prefix:count:bytes:example-id`. A prefix that names a fastener is a
candidate only: no file under it has been downloaded, licence-verified or validated, so no fastener
asset is stored and Fasteners_And_Small_Parts stays empty.

## Component categories with no assets

- `Complete_Vehicles`
- `Workshop_Equipment`

## Vehicle component gaps

| Vehicle-level component | Vehicle records listing it as missing |
| --- | --- |
| Braking_System | 13 |
| Chassis | 13 |
| Cooling_System | 13 |
| Electrical_System | 13 |
| Engine | 13 |
| Exhaust_System | 13 |
| Exterior | 13 |
| Fasteners_And_Small_Parts | 13 |
| Fuel_System | 13 |
| HVAC_System | 13 |
| Interior | 13 |
| Steering_System | 13 |
| Suspension | 13 |
| Transmission | 13 |
| Wheels_And_Tires | 13 |

A vehicle record's `components_missing` list means no brand-specific part exists for that vehicle in
the repository; it does not mean the generic category is empty.
