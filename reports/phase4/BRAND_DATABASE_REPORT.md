# Brand and manufacturer database report (generated)

Source: the curated list in `07_TOOLS_AND_CONVERSION/Intelligence/manufacturer_catalog.json`
and the vehicle records in `06_METADATA/Models`. Identity fields (name, country, Iran-market
presence) come from the Phase 4 brief; the model list comes from matching each vehicle record's
brand to the curated list.

- Curated manufacturers: **47**
- With vehicle records: **11**
- With brand-verified (state A) assets: **0**
- Vehicle records whose brand matched no curated manufacturer: 0

## Manufacturers by country

| Country | Manufacturers |
| --- | --- |
| China | 11 |
| Iran | 8 |
| Japan | 8 |
| United States | 6 |
| Germany | 5 |
| France | 3 |
| United Kingdom | 3 |
| South Korea | 2 |
| Sweden | 1 |

## Manufacturers with vehicle records

| Manufacturer | Country | Models | Vehicle record ids |
| --- | --- | --- | --- |
| Toyota | Japan | 1 | Toyota_Camry_2024 |
| Hyundai | South Korea | 1 | Hyundai_Tucson_2024 |
| Kia | South Korea | 1 | Kia_Sportage_2024 |
| Mercedes-Benz | Germany | 1 | Mercedes-Benz_E-Class_2024 |
| BMW | Germany | 1 | BMW_X5_2024 |
| Porsche | Germany | 1 | Porsche_Cayenne_2024 |
| Tesla | United States | 1 | Tesla_Model_Y_2024 |
| Peugeot | France | 1 | Peugeot_206 |
| Iran Khodro (IKCO) | Iran | 2 | Dena, Samand |
| SAIPA | Iran | 2 | Pride, Shahin |
| Pars Khodro | Iran | 1 | Peugeot_Pars |

## All manufacturers

| Id | Name | Country | Market scope | Vehicle records |
| --- | --- | --- | --- | --- |
| toyota | Toyota | Japan | international, iran | 1 |
| nissan | Nissan | Japan | international, iran | 0 |
| honda | Honda | Japan | international | 0 |
| hyundai | Hyundai | South Korea | international, iran | 1 |
| kia | Kia | South Korea | international, iran | 1 |
| mazda | Mazda | Japan | international | 0 |
| mitsubishi | Mitsubishi | Japan | international | 0 |
| suzuki | Suzuki | Japan | international | 0 |
| subaru | Subaru | Japan | international | 0 |
| lexus | Lexus | Japan | international | 0 |
| mercedes_benz | Mercedes-Benz | Germany | international | 1 |
| bmw | BMW | Germany | international | 1 |
| audi | Audi | Germany | international | 0 |
| volkswagen | Volkswagen | Germany | international | 0 |
| porsche | Porsche | Germany | international | 1 |
| ford | Ford | United States | international | 0 |
| chevrolet | Chevrolet | United States | international | 0 |
| gmc | GMC | United States | international | 0 |
| jeep | Jeep | United States | international | 0 |
| dodge | Dodge | United States | international | 0 |
| tesla | Tesla | United States | international | 1 |
| renault | Renault | France | international, iran | 0 |
| peugeot | Peugeot | France | international, iran | 1 |
| citroen | Citroën | France | international | 0 |
| volvo | Volvo | Sweden | international | 0 |
| jaguar | Jaguar | United Kingdom | international | 0 |
| land_rover | Land Rover | United Kingdom | international | 0 |
| byd | BYD | China | international, iran | 0 |
| chery | Chery | China | international, iran | 0 |
| geely | Geely | China | international | 0 |
| changan | Changan | China | international | 0 |
| great_wall | Great Wall | China | international | 0 |
| mg | MG | United Kingdom | international | 0 |
| haval | Haval | China | international, iran | 0 |
| iran_khodro | Iran Khodro (IKCO) | Iran | iran | 2 |
| saipa | SAIPA | Iran | iran | 2 |
| pars_khodro | Pars Khodro | Iran | iran | 1 |
| mvm | MVM | Iran | iran | 0 |
| jac | JAC | China | iran | 0 |
| kmc | KMC (Kerman Motor) | Iran | iran | 0 |
| bahman_motor | Bahman Motor | Iran | iran | 0 |
| haima | Haima | China | iran | 0 |
| lifan | Lifan | China | iran | 0 |
| brilliance | Brilliance | China | iran | 0 |
| dongfeng | Dongfeng | China | iran | 0 |
| fownix | Fownix | Iran | iran | 0 |
| lamari | Lamari | Iran | iran | 0 |

No manufacturer has a manufacturer-specific 3D asset: the brand search recorded in
`06_METADATA/Acquisition/source_probe.json` found no redistribution-permitted brand-specific
model. Every manufacturer's `verified_asset_count` is therefore 0.
