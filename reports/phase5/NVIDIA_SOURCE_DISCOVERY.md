# NVIDIA source discovery

Every NVIDIA source investigated for Phase 5: what it publishes, its licence, and the decision
taken. A source is listed with a file count only where its file listing was read; a licence is
quoted from the source's own licence file or dataset card, never from a search result.

Investigation date: **2026-12-17**.

## Every source, at a glance

| Source | Kind | Licence | Assets | Automotive relevance | Decision |
| --- | --- | --- | --- | --- | --- |
| [NVIDIA SimReady Assets](https://huggingface.co/datasets/nvidia/simready-assets) | huggingface_dataset | CC-BY-4.0 | 2595 | High. This is the only NVIDIA source found that publishes measured automotive component and assembly geometry at real-world scale under a redistribution-permitting licence. | approved_for_acquisition |
| [codepawl/simready-glb (GLB conversion of NVIDIA SimReady)](https://huggingface.co/datasets/codepawl/simready-glb) | huggingface_dataset | CC-BY-4.0 | 2595 | High. It is the GLB form of the SimReady set, so it is what the acquisition pipeline can ingest without a USD conversion step. | approved_for_acquisition |
| [USDCraft-Daily-10K](https://huggingface.co/datasets/nvidia/USDCraft-Daily-10K) | huggingface_dataset | Apache-2.0 | 10000 | Low. The dataset is deformable and mixed rigid/soft everyday objects: apparel, home textiles, bags, soft filled goods, soft food, rubber and inflatables, paper and film, cables and ropes, home and office hybrids, outdoor/sports/industrial/medical, and liquid containers. It contains no vehicle, no engine, no drivetrain, no brake, no suspension and no body panel. | inspected_not_acquired |
| [SimReady Central (contributor dataset and read-only mirror)](https://huggingface.co/datasets/nvidia/simready-central-library) | huggingface_dataset_gated | Apache-2.0 (dataset repository); each submitted asset keeps its own licence | not counted | None found. The submissions are robotics and industrial: AGIBOT, Comau, FANUC, ForgeCAD, LG Electronics, M-XR, Menlo, NdotLight, PalatialSim, Robotiq, Style3D, Teradyne/Universal Robots, Trane Technologies, UCLA-VAIL, Vertiv, deeproboticslab, econsystems, enactic, franka, onrobot, physiql, projectsim, quiktech, rigyd, standardbots, zeroerr, ALLSIDES, and NVIDIA's own isaacsim-assets, simready-assets and simready-dsx. | inspected_not_acquired |
| [AllSides Catalog USD packages](https://huggingface.co/datasets/nvidia/ALLSIDES-Catalog-USD) | huggingface_dataset | other | not counted | Not assessed: the licence rules the source out before its contents matter. | rejected_licence |
| [PhysicalAI Autonomous Vehicles NuRec-AV-Object-Benchmark](https://huggingface.co/datasets/nvidia/NuRec-AV-Object-Benchmark) | huggingface_dataset | CC-BY-4.0 | 3716 | None as 3D assets. The benchmark holds object-centric RGB crops, foreground masks and camera metadata for evaluating image-to-3D reconstruction of vehicles seen in driving logs. It contains no 3D model, no mesh and no geometry file of any kind. | inspected_not_acquired |
| [PhysicalAI-Autonomous-Vehicles](https://huggingface.co/datasets/nvidia/PhysicalAI-Autonomous-Vehicles) | huggingface_dataset_gated | other | not counted | None as 3D assets: it is 1700 hours of multi-sensor driving data, not geometry. | rejected_licence |
| [PhysicalAI-Autonomous-Vehicles-NuRec](https://huggingface.co/datasets/nvidia/PhysicalAI-Autonomous-Vehicles-NuRec) | huggingface_dataset_gated | other | not counted | Low as components. The usdz files are neural-reconstructed 20-second driving scenes with OpenDRIVE maps and surface meshes: whole-street reconstructions, not vehicle or component models. | rejected_licence |
| [Omniverse Camera Lab](https://huggingface.co/datasets/nvidia/Omniverse-Camera-Lab) | huggingface_dataset | CC-BY-4.0 and BSD-3-Clause | not counted | None. It is a camera-characterisation laboratory in OpenUSD with seven lighting stations and reference photographs, for camera simulation benchmarking. | inspected_not_acquired |
| [FORM-HOI](https://huggingface.co/datasets/nvidia/form-hoi) | huggingface_dataset_gated | CC-BY-4.0 | not counted | None. Human-object interaction video sequences with reconstructed human and object trajectories for robotics research. | inspected_not_acquired |
| [NVIDIA GitHub organisation and Omniverse sample assets](https://github.com/NVIDIA) | github_org | per repository | 0 | None found beyond the SimReady set already covered. | not_found_in_checked_sources |

## Decision summary

| Decision | Sources |
| --- | --- |
| Inspected and approved for acquisition | 2 |
| Inspected, holds nothing worth acquiring | 5 |
| Rejected on licence | 3 |
| Searched, nothing found | 1 |

## Approved for acquisition

### NVIDIA SimReady Assets

- URL: https://huggingface.co/datasets/nvidia/simready-assets
- Publisher: NVIDIA
- Licence: **CC-BY-4.0** (https://creativecommons.org/licenses/by/4.0/legalcode)
- Commercial use: True - redistribution: True - attribution required: True
- Restrictions: None: public, no access request, no login. Files are served over plain https from huggingface.co.
- Formats: usd, usda, usdc, png, mdl
- Assets: 2595 - GLB files in the GLB mirror codepawl/simready-glb glb/ directory, counted from the Hugging Face tree API; the same 2595 packages exist as USD in nvidia/simready-assets.
- What was inspected: Directory listing of nvidia/simready-assets read in full (192 prefixes), the packaging manifest of the SimReady Central mirror read, and one asset package's licence file read.
- Licence evidence: The dataset card front matter declares license: cc-by-4.0, and every asset package carries its own .metadata/LICENSE.txt holding the full Creative Commons Attribution 4.0 International text (read for engineAssembly_v8_engine_a01).

### codepawl/simready-glb (GLB conversion of NVIDIA SimReady)

- URL: https://huggingface.co/datasets/codepawl/simready-glb
- Publisher: CodePawl (conversion); NVIDIA (models)
- Licence: **CC-BY-4.0** (https://creativecommons.org/licenses/by/4.0/legalcode)
- Commercial use: True - redistribution: True - attribution required: True
- Restrictions: None: public, no login.
- Formats: glb
- Assets: 2595
- What was inspected: Tree API listing of glb/ read (2595 files, 192 prefixes).
- Licence evidence: The mirror republishes the NVIDIA SimReady packages, whose own .metadata/LICENSE.txt is CC BY 4.0. The repository records NVIDIA as the model author and CodePawl as the converter in every stored asset's attribution_text.

## Automotive prefixes in the SimReady set

The SimReady catalogue is mixed: food, kitchenware, packaging, medical and warehouse assets sit
beside the automotive ones. The directory prefix is the only reliable way to tell them apart, so
this table is the mapping the acquisition plan uses. A prefix that holds no automotive geometry
is never mapped.

| Prefix | Files in the mirror | Stored assets | Phase 5 plan |
| --- | --- | --- | --- |
| `airSystem_` | 9 | 9 | mapped by prefix |
| `bodyPart_` | 67 | 67 | mapped by prefix |
| `brakeSystem_` | 12 | 12 | mapped by prefix |
| `carFrame_` | 1 | 1 | mapped by prefix |
| `consumable_` | 77 | 31 | named files only |
| `coolingSystem_` | 14 | 13 | mapped by prefix |
| `drivetrain_` | 15 | 15 | mapped by prefix |
| `electricalSystem_` | 12 | 12 | mapped by prefix |
| `engineAssembly_` | 4 | 4 | mapped by prefix |
| `engineComponent_` | 52 | 52 | mapped by prefix |
| `engine_gasket_` | 2 | 0 | mapped by prefix |
| `exhaustSystem_` | 10 | 10 | mapped by prefix |
| `factory_` | 15 | 15 | mapped by prefix |
| `fuelSystem_` | 13 | 13 | mapped by prefix |
| `hardware_` | 3 | 3 | mapped by prefix |
| `hvac_` | 6 | 6 | mapped by prefix |
| `interiorPart_` | 16 | 16 | mapped by prefix |
| `screw_` | 1 | 1 | mapped by prefix |
| `steeringSystem_` | 12 | 12 | mapped by prefix |
| `steering_` | 3 | 3 | mapped by prefix |
| `suspension_` | 22 | 22 | mapped by prefix |
| `transmissionSystem_` | 0 | 0 | mapped by prefix |
| `wheelAssembly_` | 9 | 9 | mapped by prefix |

`transmissionSystem_` holds **0 files in the GLB mirror**: the plan's mapping of it acquires
nothing. It stays mapped so a future file under that prefix is picked up rather than silently
dropped.

### Service-part prefixes

| Prefix | Files | What it holds | Acquired |
| --- | --- | --- | --- |
| `factory_` | 15 | Workshop bolts, M4 to M20, loose and tight | yes - Fasteners_And_Small_Parts |
| `hardware_` | 3 | Brackets | yes - Fasteners_And_Small_Parts |
| `screw_` | 1 | One screw | yes - Fasteners_And_Small_Parts |
| `consumable_` | 77 | Filters, belts, fuses, bulbs, seals and hoses among workshop supplies | only the named automotive files |

`consumable_` is the one prefix where a prefix match would have been wrong. Its 77 files include
coolant bottles, cleaning cloths, sealants and additives: workshop consumables, not automotive
components. The plan therefore names the automotive service files individually instead of mapping
the prefix, and every other file stays unacquired and is reported as `skipped_unmapped`.

## Searched and not acquired, with the reason

### USDCraft-Daily-10K - `inspected_not_acquired`

- URL: https://huggingface.co/datasets/nvidia/USDCraft-Daily-10K
- Licence: Apache-2.0 (https://www.apache.org/licenses/LICENSE-2.0)
- What was inspected: The dataset card read in full, including the per-family category tables for all 12 families, and the repository tree read (deformable/, manifest.csv, README.md).
- Automotive relevance: Low. The dataset is deformable and mixed rigid/soft everyday objects: apparel, home textiles, bags, soft filled goods, soft food, rubber and inflatables, paper and film, cables and ropes, home and office hybrids, outdoor/sports/industrial/medical, and liquid containers. It contains no vehicle, no engine, no drivetrain, no brake, no suspension and no body panel.
- **Decision: No automotive engineering components; the automotive-adjacent categories are vehicle accessories and soft goods, not parts.**

### SimReady Central (contributor dataset and read-only mirror) - `inspected_not_acquired`

- URL: https://huggingface.co/datasets/nvidia/simready-central-library
- Licence: Apache-2.0 (dataset repository); each submitted asset keeps its own licence (https://www.apache.org/licenses/LICENSE-2.0)
- What was inspected: The dataset card, the gated-access terms and the full submission list of the read-only mirror were read. The mirror lists 46 submissions.
- Automotive relevance: None found. The submissions are robotics and industrial: AGIBOT, Comau, FANUC, ForgeCAD, LG Electronics, M-XR, Menlo, NdotLight, PalatialSim, Robotiq, Style3D, Teradyne/Universal Robots, Trane Technologies, UCLA-VAIL, Vertiv, deeproboticslab, econsystems, enactic, franka, onrobot, physiql, projectsim, quiktech, rigyd, standardbots, zeroerr, ALLSIDES, and NVIDIA's own isaacsim-assets, simready-assets and simready-dsx.
- **Decision: No automotive OEM submission in the reviewed list, and the asset-bearing dataset is gated for contributors. The public mirror holds package lists only, so there is nothing to acquire without an access grant this project does not have.**

### AllSides Catalog USD packages - `rejected_licence`

- URL: https://huggingface.co/datasets/nvidia/ALLSIDES-Catalog-USD
- Licence: other
- What was inspected: The dataset card and repository tree read.
- Automotive relevance: Not assessed: the licence rules the source out before its contents matter.
- **Decision: Non-commercial licence with no redistribution grant. The repository requires a redistribution-permitting licence for every stored file.**

### PhysicalAI Autonomous Vehicles NuRec-AV-Object-Benchmark - `inspected_not_acquired`

- URL: https://huggingface.co/datasets/nvidia/NuRec-AV-Object-Benchmark
- Licence: CC-BY-4.0 (https://creativecommons.org/licenses/by/4.0/legalcode)
- What was inspected: The dataset card read in full and the repository tree read (Part_A/, Part_B/).
- Automotive relevance: None as 3D assets. The benchmark holds object-centric RGB crops, foreground masks and camera metadata for evaluating image-to-3D reconstruction of vehicles seen in driving logs. It contains no 3D model, no mesh and no geometry file of any kind.
- **Decision: Image and mask data only: there is no 3D asset to acquire. The categories (consumer_vehicles, commercial_vehicles, VRU_pedestrians, VRU_riders) describe what the crops depict, not what is distributed.**

### PhysicalAI-Autonomous-Vehicles - `rejected_licence`

- URL: https://huggingface.co/datasets/nvidia/PhysicalAI-Autonomous-Vehicles
- Licence: other
- What was inspected: The dataset card read.
- Automotive relevance: None as 3D assets: it is 1700 hours of multi-sensor driving data, not geometry.
- **Decision: Gated, licence is 'other' with no redistribution grant, and the content is sensor data rather than 3D assets.**

### PhysicalAI-Autonomous-Vehicles-NuRec - `rejected_licence`

- URL: https://huggingface.co/datasets/nvidia/PhysicalAI-Autonomous-Vehicles-NuRec
- Licence: other
- What was inspected: The dataset card read.
- Automotive relevance: Low as components. The usdz files are neural-reconstructed 20-second driving scenes with OpenDRIVE maps and surface meshes: whole-street reconstructions, not vehicle or component models.
- **Decision: Gated, licence is 'other' with no redistribution grant, and the content is reconstructed driving scenes rather than automotive components.**

### Omniverse Camera Lab - `inspected_not_acquired`

- URL: https://huggingface.co/datasets/nvidia/Omniverse-Camera-Lab
- Licence: CC-BY-4.0 and BSD-3-Clause (https://creativecommons.org/licenses/by/4.0/legalcode)
- What was inspected: The dataset card read.
- Automotive relevance: None. It is a camera-characterisation laboratory in OpenUSD with seven lighting stations and reference photographs, for camera simulation benchmarking.
- **Decision: No automotive component or vehicle geometry.**

### FORM-HOI - `inspected_not_acquired`

- URL: https://huggingface.co/datasets/nvidia/form-hoi
- Licence: CC-BY-4.0 (https://creativecommons.org/licenses/by/4.0/legalcode)
- What was inspected: The dataset card read.
- Automotive relevance: None. Human-object interaction video sequences with reconstructed human and object trajectories for robotics research.
- **Decision: No automotive geometry; the meshes are the objects a hand manipulates in the recorded sequences.**

### NVIDIA GitHub organisation and Omniverse sample assets - `not_found_in_checked_sources`

- URL: https://github.com/NVIDIA
- Licence: per repository
- What was inspected: The organisation's repository list and the Omniverse documentation index were searched for automotive asset repositories. The SimReady Central read-only mirror (NVIDIA-Omniverse/simready-central) was read in full.
- Automotive relevance: None found beyond the SimReady set already covered.
- **Decision: No NVIDIA GitHub repository was found that publishes automotive 3D assets under a redistribution-permitting licence. Isaac Sim and PhysX sample assets are distributed with the simulator under the NVIDIA Software Licence Agreement, not as a redistributable asset dataset, so they are not acquired.**

## What this means

NVIDIA publishes one large automotive 3D collection that can be redistributed: the SimReady set,
under CC BY 4.0. Everything else NVIDIA publishes that touches vehicles is sensor data, a
reconstructed driving scene, a gated contributor dataset or a non-commercial catalogue. The
repository therefore gains automotive assets from NVIDIA, but only from SimReady, and every one of
them is a measured generic part or assembly with no OEM identity.
