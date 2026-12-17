# Exploded_Views

Exploded-view GLBs: one model per vehicle/assembly in which each sub-part is a
named node with its own pivot and an exploded position, ready for a
"explode / collapse" slider.

Status in release 0.1.0: **empty.** None of the stored GLBs is authored as an
exploded-view asset yet:

* the three Khronos models are showcase/feature demos (CarConcept has named parts
  and pivots for doors/hatch, but no exploded node layout);
* the Mint models are single visual mesh groups without separated named parts.

Tooling for the next step: `07_TOOLS_AND_CONVERSION/Blender_Scripts/blender_asset_toolkit.py`
reports per-node/mesh names and bounds so a part-separation pass can be planned.
