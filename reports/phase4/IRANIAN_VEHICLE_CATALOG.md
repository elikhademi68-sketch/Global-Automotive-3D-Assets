# Iranian vehicle catalog (generated)

Computed from `data/manufacturers/*.json` (Iran-market entries) and the vehicle records with
`market: iran` in `06_METADATA/Models`.

- Iran-market manufacturers in the curated list: **22**
- Iranian vehicle records: **5**
- Vehicle records with brand-verified assets: **0**
- Generic component assets available as placeholders: 726

## Iran-market manufacturers

| Manufacturer | Country | Vehicle records |
| --- | --- | --- |
| Toyota | Japan | 1 |
| Nissan | Japan | 0 |
| Hyundai | South Korea | 1 |
| Kia | South Korea | 1 |
| Renault | France | 0 |
| Peugeot | France | 1 |
| BYD | China | 0 |
| Chery | China | 0 |
| Haval | China | 0 |
| Iran Khodro (IKCO) | Iran | 2 |
| SAIPA | Iran | 2 |
| Pars Khodro | Iran | 1 |
| MVM | Iran | 0 |
| JAC | China | 0 |
| KMC (Kerman Motor) | Iran | 0 |
| Bahman Motor | Iran | 0 |
| Haima | China | 0 |
| Lifan | China | 0 |
| Brilliance | China | 0 |
| Dongfeng | China | 0 |
| Fownix | Iran | 0 |
| Lamari | Iran | 0 |

## Iranian vehicle records

| Vehicle record | Manufacturer | Model | Year | Status | Proxy assets | Applicable generic components | Source record |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Dena | Iran Khodro | Dena | unspecified | generic_proxy_only | 1 | 8 | 06_METADATA/Models/Dena.json |
| Peugeot_Pars | Pars Khodro | Peugeot Pars | unspecified | generic_proxy_only | 1 | 8 | 06_METADATA/Models/Peugeot_Pars.json |
| Pride | SAIPA | Pride | unspecified | generic_proxy_only | 1 | 8 | 06_METADATA/Models/Pride.json |
| Samand | Iran Khodro | Samand | unspecified | generic_proxy_only | 1 | 8 | 06_METADATA/Models/Samand.json |
| Shahin | SAIPA | Shahin | unspecified | generic_proxy_only | 1 | 8 | 06_METADATA/Models/Shahin.json |

Each vehicle record's notes state that no brand-verified, redistribution-permitted model was found
for it in the sources searched, and that the listed proxy assets are unbranded placeholders
(accuracy class D). Motorcycle-specific records (for example the SimReady vent-system and
other generic parts) are never attributed to a vehicle as OEM parts.
