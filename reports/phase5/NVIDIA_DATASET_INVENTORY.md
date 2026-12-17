# NVIDIA dataset inventory

What each inspected dataset actually contains, as opposed to what its title suggests. A count is
recorded only where the dataset's own card, manifest or file listing states it.

| Dataset | Publisher | Assets | Size | Formats | Licence | Automotive candidates |
| --- | --- | --- | --- | --- | --- | --- |
| NVIDIA SimReady Assets | NVIDIA | 2595 | 3,185,471,104 bytes | usd, usda, usdc, png, mdl | CC-BY-4.0 | 375 |
| codepawl/simready-glb (GLB conversion of NVIDIA SimReady) | CodePawl (conversion); NVIDIA (models) | 2595 | 3,185,471,104 bytes | glb | CC-BY-4.0 | none |
| USDCraft-Daily-10K | NVIDIA (NVlabs) | 10000 | not stated | usdc, png, csv | Apache-2.0 | none |
| SimReady Central (contributor dataset and read-only mirror) | NVIDIA | not counted | not stated | usd, json | Apache-2.0 (dataset repository); each submitted asset keeps its own licence | none |
| AllSides Catalog USD packages | NVIDIA (mirror of the AllSides Catalog API) | not counted | not stated | usd, zip | other | none |
| PhysicalAI Autonomous Vehicles NuRec-AV-Object-Benchmark | NVIDIA | 3716 | not stated | jpeg, png, json | CC-BY-4.0 | none |
| PhysicalAI-Autonomous-Vehicles | NVIDIA | not counted | not stated | sensor data | other | none |
| PhysicalAI-Autonomous-Vehicles-NuRec | NVIDIA | not counted | not stated | usdz, xodr | other | none |
| Omniverse Camera Lab | NVIDIA | not counted | not stated | usd, parquet, png | CC-BY-4.0 and BSD-3-Clause | none |
| FORM-HOI | NVIDIA | not counted | not stated | video, mesh | CC-BY-4.0 | none |
| NVIDIA GitHub organisation and Omniverse sample assets | NVIDIA | 0 | not stated | - | per repository | none |

## NVIDIA SimReady Assets

- 2595 assets, 3,185,471,104 bytes in the GLB mirror.
- Each package is a SimReady digital twin: a USD stage with PhysX, MuJoCo and Newton payloads, a
  physics description, textures and 256 px and 512 px thumbnails.
- Automotive geometry across 23 prefixes: **375 files**.
  Of those, 298 fall under a prefix the Phase 5 plan maps, and
  31 more are named one by one in its `id_map` (all inside the
  `consumable_` prefix, whose other 46 files are workshop supplies). The remainder was acquired
  in an earlier phase or sits above the remaining per-source budget.
- The catalogue is mixed, so the prefix - not the dataset title - is what separates an automotive
  part from a kitchen appliance.

## NVIDIA USDCraft-Daily-10K

- 10000 objects in 2,500 categories across 12 families, Apache 2.0, one `physx/model.usdc` per object.
- Each object was authored from a text prompt by a language model and compiled into a PhysX stage
  with cloth, thin shells, soft volumes, rods, rigid parts, joints, collision geometry and masses.
- The 12 families are apparel, home textiles, bags and soft containers, soft filled goods, soft
  food, rubber and inflatables, paper and film, cables and ropes, home and office hybrids,
  outdoor/sports/industrial/medical, legacy completion and liquid containers.
- **No family holds a vehicle, engine, drivetrain, brake, suspension part or body panel.** The
  dataset's own category tables for all 12 families were read in full to establish this.

It has 24 automotive-adjacent categories. They are listed here because they are the
tempting ones, and every one is an accessory or soft good around a vehicle rather than a component
of it:

- V1027 Car Seat Cover Fabric
- V1028 Car Cover
- V1029 Windshield Sunshade
- V1030 Car Floor Mat
- V1031 Seatbelt
- V1032 Trunk Cargo Net
- V1039 CV Joint Boot
- V1042 Cable Harness
- V1280 Spark Plug Wire
- V2090 OBD-II Diagnostic Cable
- V2091 Trailer Wiring Plug Cable
- V2092 EV Charging Cable
- V2153 Radiator Hose
- V2167 Car Seatbelt Extender
- V2184 Tire Inflator Gauge Hose
- V2185 Car Reversing Camera Cable
- V2360 Steering Wheel Cover
- V2361 Tire Inflator with Air Hose
- V2362 Car Battery Charger with Clamp Leads
- V2712 Rubber Mud Flap
- V2719 Car Dashboard Cover Mat
- V2724 Seat Belt Shoulder Pad
- V2731 Car Seat Gap Filler
- V2792 Car Air Freshener with Elastic Cord

Acquiring them would raise the component count without adding an automotive component, so none
was acquired. The dataset's shape is also against it: a deformable PhysX stage converted to GLB
loses the cloth, soft-body and physics data the asset exists to provide.

## SimReady Central

- 46 submissions in the reviewed list. Every one is robotics,
  industrial or household: robot arms, grippers, AGVs, industrial scanners, electrical equipment
  and soft household goods. None is an automotive OEM.
- The asset-bearing dataset is gated for contributors (manual approval, organization account). The
  public GitHub mirror holds only the lists of reviewed package URLs, not the assets.

## Sources with nothing to acquire

- **USDCraft-Daily-10K**: No automotive engineering components; the automotive-adjacent categories are vehicle accessories and soft goods, not parts.
- **SimReady Central (contributor dataset and read-only mirror)**: No automotive OEM submission in the reviewed list, and the asset-bearing dataset is gated for contributors. The public mirror holds package lists only, so there is nothing to acquire without an access grant this project does not have.
- **AllSides Catalog USD packages**: Non-commercial licence with no redistribution grant. The repository requires a redistribution-permitting licence for every stored file.
- **PhysicalAI Autonomous Vehicles NuRec-AV-Object-Benchmark**: Image and mask data only: there is no 3D asset to acquire. The categories (consumer_vehicles, commercial_vehicles, VRU_pedestrians, VRU_riders) describe what the crops depict, not what is distributed.
- **PhysicalAI-Autonomous-Vehicles**: Gated, licence is 'other' with no redistribution grant, and the content is sensor data rather than 3D assets.
- **PhysicalAI-Autonomous-Vehicles-NuRec**: Gated, licence is 'other' with no redistribution grant, and the content is reconstructed driving scenes rather than automotive components.
- **Omniverse Camera Lab**: No automotive component or vehicle geometry.
- **FORM-HOI**: No automotive geometry; the meshes are the objects a hand manipulates in the recorded sequences.
- **NVIDIA GitHub organisation and Omniverse sample assets**: No NVIDIA GitHub repository was found that publishes automotive 3D assets under a redistribution-permitting licence. Isaac Sim and PhysX sample assets are distributed with the simulator under the NVIDIA Software Licence Agreement, not as a redistributable asset dataset, so they are not acquired.
