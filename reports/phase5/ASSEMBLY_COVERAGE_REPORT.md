# Assembly coverage report

Source: `data/exploded/assemblies.json` and `data/exploded/index.json`.

- Systems tracked: **7**
- Mechanically verified assemblies: **0**
- Visual exploded assemblies: **1**

| System | Component categories | Assets | Verified assemblies | Visual assemblies | State |
| --- | --- | --- | --- | --- | --- |
| Engine | Engine_Components | 139 | 0 | 1 | no_evidence_backed_mechanical_assembly |
| Transmission | Transmission_Components | 49 | 0 | 1 | no_evidence_backed_mechanical_assembly |
| Suspension | Suspension_Components | 44 | 0 | 1 | no_evidence_backed_mechanical_assembly |
| Braking system | Braking_Components | 38 | 0 | 1 | no_evidence_backed_mechanical_assembly |
| Steering system | Steering_Components | 18 | 0 | 1 | no_evidence_backed_mechanical_assembly |
| HVAC | HVAC_System, Cooling_System | 31 | 0 | 1 | no_evidence_backed_mechanical_assembly |
| Electrical system | Electrical_Components, Sensors_And_Electronics | 33 | 0 | 1 | no_evidence_backed_mechanical_assembly |

## The rule for an assembly claim

A system assembly is promoted to mechanically verified only when a source documents its
component parent/child relationships, with an evidence URL and date. No source in this repository
does, so every system stays `no_evidence_backed_mechanical_assembly` and the exploded view stays a
labelled visualisation.

## The exploded assemblies that exist

| Asset | Assembly | Nodes | Offset factor | Basis | Mechanical claim |
| --- | --- | --- | --- | --- | --- |
| G3D-KHRONOS-CARCONCEPT-001 | G3D-KHRONOS-CARCONCEPT-001-EXPLODED | 101 | 0.25 | computed_radial_from_assembly_centre | False |

Each exploded record is built by `07_TOOLS_AND_CONVERSION/GLB_Optimization/exploded_view_builder.py`
from the GLB's own node hierarchy: node names, local transforms and parent chains are read from the
file, and the offset is a computed radial direction from the assembly centre. The record states
`mechanical_relationship_claimed: false`, and the viewer repeats that beside the slider, so a user
never reads the animation as a disassembly order.

## What would let a system claim a real assembly

A SimReady package does carry a physics description and, for articulated assets, joint definitions.
Turning those into an evidence-backed mechanical assembly is possible, and it is not done here: it
would need the joint graph read out of the USD payload and recorded per component with its source.
Until then the honest state is the one above, and the repository does not claim that a set of parts
that look like an engine actually assemble into one.
