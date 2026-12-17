# Initial vehicles — status after release 0.1.0

Searched sources: KhronosGroup/glTF-Sample-Assets, the mintdotgg/free-3d-models
CC0 catalog (646 car/vehicle models), KhronosGroup/glTF-Sample-Models (archived)
and public GitHub repository search.

**Result: none of the 13 vehicles has a brand-verified, redistribution-permitted
3D model in the sources searched.** Every vehicle therefore has

* 0 brand-verified assets,
* 15 of 15 components missing,
* generic visual proxy asset(s) (accuracy class D, unbranded — *not* the vehicle),
* three external-only search links (Sketchfab, TurboSquid, CGTrader) that are
  search pages, not verified assets.

| # | Vehicle | Folder | Missing components | Generic proxy available |
| ---: | --- | --- | ---: | --- |
| 1 | BMW X5 2024 | `01_FOREIGN_VEHICLES/BMW/X5/2024` | 15 | compact-suv, luxury-suv |
| 2 | Mercedes-Benz E-Class 2024 | `01_FOREIGN_VEHICLES/Mercedes-Benz/E-Class/2024` | 15 | teal-sedan-car |
| 3 | Toyota Camry 2024 | `01_FOREIGN_VEHICLES/Toyota/Camry/2024` | 15 | teal-sedan-car |
| 4 | Hyundai Tucson 2024 | `01_FOREIGN_VEHICLES/Hyundai/Tucson/2024` | 15 | compact-suv |
| 5 | Kia Sportage 2024 | `01_FOREIGN_VEHICLES/Kia/Sportage/2024` | 15 | compact-suv, luxury-suv |
| 6 | Porsche Cayenne 2024 | `01_FOREIGN_VEHICLES/Porsche/Cayenne/2024` | 15 | compact-suv, luxury-suv |
| 7 | Tesla Model Y 2024 | `01_FOREIGN_VEHICLES/Tesla/Model_Y/2024` | 15 | white-electric-car |
| 8 | Peugeot 206 | `01_FOREIGN_VEHICLES/Peugeot/206/1998-2012` | 15 | sport-hatchback |
| 9 | Peugeot Pars | `02_IRAN_MARKET_VEHICLES/Pars_Khodro/Peugeot_Pars/Year_Unspecified` | 15 | teal-sedan-car |
| 10 | Samand | `02_IRAN_MARKET_VEHICLES/Iran_Khodro/Samand/Year_Unspecified` | 15 | teal-sedan-car |
| 11 | Pride | `02_IRAN_MARKET_VEHICLES/SAIPA/Pride/Year_Unspecified` | 15 | sport-hatchback |
| 12 | Dena | `02_IRAN_MARKET_VEHICLES/Iran_Khodro/Dena/Year_Unspecified` | 15 | teal-sedan-car |
| 13 | Shahin | `02_IRAN_MARKET_VEHICLES/SAIPA/Shahin/Year_Unspecified` | 15 | teal-sedan-car |

The 15 components tracked per vehicle are: Exterior, Interior, Engine,
Transmission, Chassis, Suspension, Braking_System, Steering_System,
Electrical_System, Fuel_System, Cooling_System, Exhaust_System, HVAC_System,
Wheels_And_Tires, Fasteners_And_Small_Parts.

Per-vehicle detail: `06_METADATA/Models/*.json` and the generated `README.md`
inside each vehicle folder. Catalog table: `VEHICLE_CATALOG.csv`.

## What the generic assets can and cannot do

* Can: demonstrate the 3D viewer, X-Ray transparency, explode/collapse slider,
  part-picking UI and layout with 16 real GLB files that load today.
* Cannot: identify a specific vehicle, show real part fitment, or support repair
  procedures. They are accuracy class D and say so in their metadata.
* For the Tesla Model Y the generic combustion-engine parts do not apply at all
  (it is an EV); the generic EV chassis is the closest placeholder.

## Next steps per vehicle (in priority order)

1. Contact the manufacturer press/after-sales team or a licensed 3D studio for a
   redistribution licence (this is the only route to class A/B data).
2. Search open-data programmes (e.g. OEM open-data portals, government vehicle
   registries with 3D data, public university repositories) for a CC BY/CC0
   model of the specific generation.
3. Where only external models exist, keep the external-only record and link;
   update `license_type` only when a licence is verified.
4. Add the vehicle-specific generation name once verified (currently `null` for
   all 13, except Peugeot 206's documented 1998–2012 production range).
