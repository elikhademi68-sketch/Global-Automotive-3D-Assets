# NVIDIA licence audit

The Phase 5 brief requires that NVIDIA content is not treated as carrying one universal licence.
This audit records, per source, the exact licence that applies, where its text was read, and what
it permits.

## The licence of each source

| Source | Licence | Commercial | Redistribution | Attribution | Evidence read |
| --- | --- | --- | --- | --- | --- |
| NVIDIA SimReady Assets | CC-BY-4.0 | True | True | True | The dataset card front matter declares license: cc-by-4.0, and every asset package carries its own .metadata/LICENSE.txt holding the full Creative Commons Attribution 4.0 International text (read for engineAssembly_v8_engine_a01). |
| codepawl/simready-glb (GLB conversion of NVIDIA SimReady) | CC-BY-4.0 | True | True | True | The mirror republishes the NVIDIA SimReady packages, whose own .metadata/LICENSE.txt is CC BY 4.0. The repository records NVIDIA as the model author and CodePawl as the converter in every stored asset's attribution_text. |
| USDCraft-Daily-10K | Apache-2.0 | True | True | True | The dataset card front matter declares license: apache-2.0 and the card's License section states the dataset is released under the Apache License 2.0. |
| SimReady Central (contributor dataset and read-only mirror) | Apache-2.0 (dataset repository); each submitted asset keeps its own licence | per asset | per asset | per asset | The dataset card declares license: apache-2.0 and the Participation Terms state that each asset's accompanying licence governs its use, and that a submission is either under the contributor's own licence or a pre-approved permissive licence (CC BY 4.0, Apache 2.0, MIT). |
| AllSides Catalog USD packages | other | False | False | per item | The dataset card declares license: other and states: 'The source API labels these packages non_commercial. Source terms and per-item licence metadata apply; this dataset does not grant additional usage rights.' |
| PhysicalAI Autonomous Vehicles NuRec-AV-Object-Benchmark | CC-BY-4.0 | True | True | True | The dataset card front matter declares license: cc-by-4.0. |
| PhysicalAI-Autonomous-Vehicles | other | per licence agreement | False | True | The dataset card declares license: other and states the dataset is ready for commercial/non-commercial AV use per the license agreement. The dataset is gated (auto). |
| PhysicalAI-Autonomous-Vehicles-NuRec | other | per licence agreement | False | True | The dataset card declares license: other. The dataset is gated (auto). |
| Omniverse Camera Lab | CC-BY-4.0 and BSD-3-Clause | True | True | True | The dataset card front matter declares license: cc-by-4.0 and license: bsd-3-clause. |
| FORM-HOI | CC-BY-4.0 | True | True | True | The dataset card front matter declares license: cc-by-4.0. The dataset is gated (auto). |
| NVIDIA GitHub organisation and Omniverse sample assets | per repository | per repository | per repository | per repository | Not assessed per repository: no repository in the organisation was found that publishes automotive 3D assets under a redistribution-permitting licence. |

## The permissions this audit keeps apart

| Permission | What it means here | Sources |
| --- | --- | --- |
| Open source | A code licence that also covers distributed data | USDCraft-Daily-10K (Apache 2.0), Omniverse Camera Lab (BSD-3-Clause) |
| Open data | A dataset published for reuse under a data licence | SimReady Assets (CC BY 4.0), NuRec-AV-Object-Benchmark (CC BY 4.0), FORM-HOI (CC BY 4.0) |
| Free download | The file can be fetched at no cost. This grants no other right | every source listed here; only some permit redistribution |
| Free for commercial use | Commercial use is allowed | SimReady, USDCraft, Camera Lab, the NuRec benchmark, FORM-HOI |
| Redistribution permitted | The files may be stored and served by this repository | SimReady Assets and its GLB mirror, USDCraft, Camera Lab, the NuRec benchmark |
| Redistribution restricted | The files may not be redistributed | AllSides Catalogue, PhysicalAI-Autonomous-Vehicles, NuRec, SimReady Central assets |
| Attribution required | Creator and licence must be credited | every CC BY and Apache/BSD source |
| Non-commercial only | Commercial use is forbidden | AllSides Catalogue (labelled non_commercial by its source API) |
| Unknown licence | No grant can be relied on | none: every source here states a licence |

## Per-source decision

### NVIDIA SimReady Assets

**Licence: CC-BY-4.0** - **decision: `approved_for_acquisition`**

> The dataset card front matter declares license: cc-by-4.0, and every asset package carries its own .metadata/LICENSE.txt holding the full Creative Commons Attribution 4.0 International text (read for engineAssembly_v8_engine_a01).

Stored assets from this source carry NVIDIA, the licence and the source URL in their own
`metadata.json` `attribution_text`, and in `LICENSE-ATTRIBUTION.txt`.

### codepawl/simready-glb (GLB conversion of NVIDIA SimReady)

**Licence: CC-BY-4.0** - **decision: `approved_for_acquisition`**

> The mirror republishes the NVIDIA SimReady packages, whose own .metadata/LICENSE.txt is CC BY 4.0. The repository records NVIDIA as the model author and CodePawl as the converter in every stored asset's attribution_text.

Stored assets from this source carry NVIDIA, the licence and the source URL in their own
`metadata.json` `attribution_text`, and in `LICENSE-ATTRIBUTION.txt`.

### USDCraft-Daily-10K

**Licence: Apache-2.0** - **decision: `inspected_not_acquired`**

> The dataset card front matter declares license: apache-2.0 and the card's License section states the dataset is released under the Apache License 2.0.

Not acquired: No automotive engineering components; the automotive-adjacent categories are vehicle accessories and soft goods, not parts.

### SimReady Central (contributor dataset and read-only mirror)

**Licence: Apache-2.0 (dataset repository); each submitted asset keeps its own licence** - **decision: `inspected_not_acquired`**

> The dataset card declares license: apache-2.0 and the Participation Terms state that each asset's accompanying licence governs its use, and that a submission is either under the contributor's own licence or a pre-approved permissive licence (CC BY 4.0, Apache 2.0, MIT).

Not acquired: No automotive OEM submission in the reviewed list, and the asset-bearing dataset is gated for contributors. The public mirror holds package lists only, so there is nothing to acquire without an access grant this project does not have.

### AllSides Catalog USD packages

**Licence: other** - **decision: `rejected_licence`**

> The dataset card declares license: other and states: 'The source API labels these packages non_commercial. Source terms and per-item licence metadata apply; this dataset does not grant additional usage rights.'

Not acquired: Non-commercial licence with no redistribution grant. The repository requires a redistribution-permitting licence for every stored file.

### PhysicalAI Autonomous Vehicles NuRec-AV-Object-Benchmark

**Licence: CC-BY-4.0** - **decision: `inspected_not_acquired`**

> The dataset card front matter declares license: cc-by-4.0.

Not acquired: Image and mask data only: there is no 3D asset to acquire. The categories (consumer_vehicles, commercial_vehicles, VRU_pedestrians, VRU_riders) describe what the crops depict, not what is distributed.

### PhysicalAI-Autonomous-Vehicles

**Licence: other** - **decision: `rejected_licence`**

> The dataset card declares license: other and states the dataset is ready for commercial/non-commercial AV use per the license agreement. The dataset is gated (auto).

Not acquired: Gated, licence is 'other' with no redistribution grant, and the content is sensor data rather than 3D assets.

### PhysicalAI-Autonomous-Vehicles-NuRec

**Licence: other** - **decision: `rejected_licence`**

> The dataset card declares license: other. The dataset is gated (auto).

Not acquired: Gated, licence is 'other' with no redistribution grant, and the content is reconstructed driving scenes rather than automotive components.

### Omniverse Camera Lab

**Licence: CC-BY-4.0 and BSD-3-Clause** - **decision: `inspected_not_acquired`**

> The dataset card front matter declares license: cc-by-4.0 and license: bsd-3-clause.

Not acquired: No automotive component or vehicle geometry.

### FORM-HOI

**Licence: CC-BY-4.0** - **decision: `inspected_not_acquired`**

> The dataset card front matter declares license: cc-by-4.0. The dataset is gated (auto).

Not acquired: No automotive geometry; the meshes are the objects a hand manipulates in the recorded sequences.

### NVIDIA GitHub organisation and Omniverse sample assets

**Licence: per repository** - **decision: `not_found_in_checked_sources`**

> Not assessed per repository: no repository in the organisation was found that publishes automotive 3D assets under a redistribution-permitting licence.

Not acquired: No NVIDIA GitHub repository was found that publishes automotive 3D assets under a redistribution-permitting licence. Isaac Sim and PhysX sample assets are distributed with the simulator under the NVIDIA Software Licence Agreement, not as a redistributable asset dataset, so they are not acquired.

## Attribution as stored

343 stored assets require attribution; 1092 are CC0 1.0,
which requires none. `LICENSE-ATTRIBUTION.txt` is generated from the asset metadata at build time,
so a CC BY asset cannot exist in the index without an attribution line naming its creator, its
licence and its source URL.

## What was never done

- No source behind a login, a payment or an access request was downloaded from.
- No NVIDIA asset was treated as public domain. Every SimReady asset is CC BY 4.0 and is credited.
- No non-commercial source was acquired.
- No licence, attribution, asset id or asset already in the repository was weakened or edited.
