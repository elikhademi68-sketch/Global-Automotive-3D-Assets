# 03 — Generic automotive components

Canonical location for **unbranded** component models that are not tied to a
specific manufacturer or vehicle. These are visual placeholders (accuracy class D,
CC0) for building exploded-view and X-Ray features before brand-specific data
arrives.

Categories:

| Category | Assets | Notes |
| --- | ---: | --- |
| `Engine_Components` | 3 | crankshaft, V8 engine block, piston assembly |
| `Transmission_Components` | 1 | gearbox / transmission |
| `Braking_Components` | 1 | brake disc and caliper |
| `Suspension_Components` | 1 | suspension assembly |
| `Wheels_And_Tires` | 1 | alloy wheel rim (category added to the brief layout) |
| `Chassis_Components` | 1 | electric-car chassis (category added to the brief layout) |
| `Electrical_Components` | 0 | empty |
| `Body_Parts` | 0 | empty |
| `Sensors` | 0 | empty |
| `Fasteners` | 0 | empty |

Every asset is stored once, in its own folder, with `metadata.json`,
the `.glb` and `preview.webp`. `05_GLB_ASSETS/Individual_Components/` only holds
a pointer file — do not duplicate binaries there.

Important: none of these models is a real OEM part. They carry no dimensions,
part numbers or fitment data and must not be presented as engineering data.
