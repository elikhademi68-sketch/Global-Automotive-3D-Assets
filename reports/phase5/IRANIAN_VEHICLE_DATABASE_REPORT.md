# Iranian vehicle database report (generated)

Source: `07_TOOLS_AND_CONVERSION/Intelligence/iranian_catalog.json` (vehicle identity from the
Phase 5 brief) joined with the existing Phase 4 records.

- Iranian-market vehicle records: **24**
- With an existing stored vehicle record: **6**
- With a recorded model year: **1**
- With a recorded generation: **0**
- With a recorded engine: **0**
- With a recorded transmission: **0**
- With an OEM component reference: **0**
- With brand-verified 3D assets: **0**
- With generic proxy vehicles listed: **6**

## Vehicles

| Vehicle | Manufacturer | Stored record | Model year | Generation | Engine | Transmission | Generic categories | OEM references |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Peugeot_206 | Peugeot | yes | 1998-2012 (production range) | 0 | null | null | 16 | 0 |
| Peugeot_207 | Peugeot | no | null | 0 | null | null | 0 | 0 |
| Peugeot_405 | Peugeot | no | null | 0 | null | null | 0 | 0 |
| Peugeot_Pars | Pars Khodro | yes | null | 0 | null | null | 16 | 0 |
| Samand | Iran Khodro (IKCO) | yes | null | 0 | null | null | 16 | 0 |
| Dena | Iran Khodro (IKCO) | yes | null | 0 | null | null | 16 | 0 |
| Tara | Iran Khodro (IKCO) | no | null | 0 | null | null | 0 | 0 |
| Runna | Iran Khodro (IKCO) | no | null | 0 | null | null | 0 | 0 |
| Pride | SAIPA | yes | null | 0 | null | null | 16 | 0 |
| Tiba | SAIPA | no | null | 0 | null | null | 0 | 0 |
| Quick | SAIPA | no | null | 0 | null | null | 0 | 0 |
| Shahin | SAIPA | yes | null | 0 | null | null | 16 | 0 |
| Renault_Logan | Renault | no | null | 0 | null | null | 0 | 0 |
| Renault_Sandero | Renault | no | null | 0 | null | null | 0 | 0 |
| Chery_Tiggo | Chery | no | null | 0 | null | null | 0 | 0 |
| MVM_X22 | MVM | no | null | 0 | null | null | 0 | 0 |
| MVM_X33 | MVM | no | null | 0 | null | null | 0 | 0 |
| JAC_S5 | JAC | no | null | 0 | null | null | 0 | 0 |
| KMC_J7 | KMC (Kerman Motor) | no | null | 0 | null | null | 0 | 0 |
| Haima_S7 | Haima | no | null | 0 | null | null | 0 | 0 |
| BYD_Iran_Lineup | BYD | no | null | 0 | null | null | 0 | 0 |
| Bahman_Motor_Lineup | Bahman Motor | no | null | 0 | null | null | 0 | 0 |
| Fownix_Lineup | Fownix | no | null | 0 | null | null | 0 | 0 |
| Lamari_Lineup | Lamari | no | null | 0 | null | null | 0 | 0 |

## Missing-data indicators

Every Iranian record carries `generation_state`, `engine_state`, `transmission_state` and
`oem_reference_state` set to `missing_evidence` except where the existing Phase 4 vehicle record
holds a value, and `major_assemblies` lists every system as
`no_evidence_backed_assembly`. The BYD entry has no model name in the brief, so its `model` is
the brief's wording rather than a model name.
