# NVIDIA automotive assets

Which automotive geometry the NVIDIA sources hold, prefix by prefix, and which of it this
repository stores. A prefix with files that the plan does not map is shown with 0 acquired and the
reason, rather than being left out.

## Prefix by prefix

| Prefix | Files in the mirror | Stored assets | Phase 5 plan |
| --- | --- | --- | --- |
| `airSystem_` | 9 | 9 | mapped by prefix |
| `bodyPart_` | 67 | 67 | mapped by prefix |
| `brakeSystem_` | 12 | 12 | mapped by prefix |
| `carFrame_` | 1 | 1 | mapped by prefix |
| `consumable_` | 77 | 31 | named files only |
| `coolingSystem_` | 14 | 14 | mapped by prefix |
| `drivetrain_` | 15 | 15 | mapped by prefix |
| `electricalSystem_` | 12 | 12 | mapped by prefix |
| `engine` | 2 | 2 | mapped by prefix |
| `engineAssembly_` | 4 | 4 | mapped by prefix |
| `engineComponent_` | 52 | 52 | mapped by prefix |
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

`Stored assets` counts the assets in `ASSET_INDEX.json` whose SimReady source file starts with that
prefix. It includes assets acquired in earlier phases, which is why a prefix can show more stored
assets than the most recent run downloaded.

## Assets acquired in this phase

### `bench` (1)

- `G3D-POLYHAVEN-BENCH-VICE-01`

### `carframe` (1)

- `G3D-SIMREADY-CARFRAME-CAR-FRAME-ASSEMBLED-A01`

### `consumable` (31)

- `G3D-SIMREADY-CONSUMABLE-AIR-FILTER-CYLINDRICAL-A01`
- `G3D-SIMREADY-CONSUMABLE-AIR-FILTER-ENGINE-A01`
- `G3D-SIMREADY-CONSUMABLE-AIR-FILTER-ENGINE-B01`
- `G3D-SIMREADY-CONSUMABLE-BELT-SERPENTINE-A01`
- `G3D-SIMREADY-CONSUMABLE-BELT-TIMING-A01`
- `G3D-SIMREADY-CONSUMABLE-BELT-TIMING-PACKAGED-A01`
- `G3D-SIMREADY-CONSUMABLE-CABIN-FILTER-CARBON-A01`
- `G3D-SIMREADY-CONSUMABLE-CABIN-FILTER-ENHANCED-A01`
- `G3D-SIMREADY-CONSUMABLE-FUSE-MEGA-ORANGE-A01`
- `G3D-SIMREADY-CONSUMABLE-FUSE-MICRO-GREEN-A01`
- `G3D-SIMREADY-CONSUMABLE-FUSE-MIDI-WHITE-A01`
- `G3D-SIMREADY-CONSUMABLE-FUSE-MIDI-YELLOW-A01`
- `G3D-SIMREADY-CONSUMABLE-FUSE-MINI-YELLOW-A01`
- `G3D-SIMREADY-CONSUMABLE-FUSE-RELAY-A01`
- `G3D-SIMREADY-CONSUMABLE-HOSE-COOLANT-A01`
- `G3D-SIMREADY-CONSUMABLE-HOSE-COOLANT-A02`
- `G3D-SIMREADY-CONSUMABLE-HOSE-FUEL-A01`
- `G3D-SIMREADY-CONSUMABLE-HOSE-FUEL-A02`
- `G3D-SIMREADY-CONSUMABLE-LIGHTBULB-C5W-A01`
- `G3D-SIMREADY-CONSUMABLE-LIGHTBULB-H1-A01`
- `G3D-SIMREADY-CONSUMABLE-LIGHTBULB-H11-A01`
- `G3D-SIMREADY-CONSUMABLE-LIGHTBULB-H7-A01`
- `G3D-SIMREADY-CONSUMABLE-LIGHTBULB-P21W-CLEAR-A01`
- `G3D-SIMREADY-CONSUMABLE-LIGHTBULB-P21W-SMALL-A01`
- `G3D-SIMREADY-CONSUMABLE-LIGHTBULB-PY21W-AMBER-A01`
- `G3D-SIMREADY-CONSUMABLE-LIGHTBULB-W5W-A01`
- `G3D-SIMREADY-CONSUMABLE-OIL-SEAL-LARGE-B01`
- `G3D-SIMREADY-CONSUMABLE-OIL-SEAL-LARGE-C01`
- `G3D-SIMREADY-CONSUMABLE-OIL-SEAL-LARGE-D01`
- `G3D-SIMREADY-CONSUMABLE-OIL-SEAL-LARGE-E01`
- `G3D-SIMREADY-CONSUMABLE-OIL-SEAL-LARGE-F01`

### `coolingsystem` (1)

- `G3D-SIMREADY-COOLINGSYSTEM-RADIATOR-C01`

### `engine` (2)

- `G3D-SIMREADY-ENGINE-GASKET-HEAD-B01`
- `G3D-SIMREADY-ENGINE-GASKET-INTAKEMANIFOLD-A01`

### `engineassembly` (4)

- `G3D-SIMREADY-ENGINEASSEMBLY-ELECTRIC-ENGINE-A01`
- `G3D-SIMREADY-ENGINEASSEMBLY-V12-ENGINE-A01`
- `G3D-SIMREADY-ENGINEASSEMBLY-V6-ENGINE-A01`
- `G3D-SIMREADY-ENGINEASSEMBLY-V8-ENGINE-A01`

### `factory` (15)

- `G3D-SIMREADY-FACTORY-BOLT-M04-LOOSE`
- `G3D-SIMREADY-FACTORY-BOLT-M04-TIGHT`
- `G3D-SIMREADY-FACTORY-BOLT-M20-TIGHT`
- `G3D-SIMREADY-FACTORY-BOLT-M8-LOOSE`
- `G3D-SIMREADY-FACTORY-BOLT-M8-TIGHT`
- `G3D-SIMREADY-FACTORY-NUT-M12-LOOSE`
- `G3D-SIMREADY-FACTORY-NUT-M12-TIGHT`
- `G3D-SIMREADY-FACTORY-NUT-M16-LOOSE`
- `G3D-SIMREADY-FACTORY-NUT-M16-TIGHT`
- `G3D-SIMREADY-FACTORY-NUT-M20-LOOSE`
- `G3D-SIMREADY-FACTORY-NUT-M20-TIGHT`
- `G3D-SIMREADY-FACTORY-NUT-M4-LOOSE`
- `G3D-SIMREADY-FACTORY-NUT-M4-TIGHT`
- `G3D-SIMREADY-FACTORY-NUT-M8-LOOSE`
- `G3D-SIMREADY-FACTORY-NUT-M8-TIGHT`

### `hardware` (3)

- `G3D-SIMREADY-HARDWARE-BRACKET-LARGECORNER-A01`
- `G3D-SIMREADY-HARDWARE-BRACKET-SMALLCORNER-A01`
- `G3D-SIMREADY-HARDWARE-SCREW-99-PHYSICS-A01`

### `metal` (2)

- `G3D-POLYHAVEN-METAL-JERRYCAN-GREEN`
- `G3D-POLYHAVEN-METAL-TOOL-CHEST`

### `modular` (3)

- `G3D-POLYHAVEN-MODULAR-AIRDUCT-CIRCULAR-01`
- `G3D-POLYHAVEN-MODULAR-AIRDUCT-RECTANGULAR-01`
- `G3D-POLYHAVEN-MODULAR-ELECTRIC-CABLES`

### `old` (1)

- `G3D-POLYHAVEN-OLD-MILITARY-COMPRESSOR`

### `portable` (2)

- `G3D-POLYHAVEN-PORTABLE-GENERATOR`
- `G3D-POLYHAVEN-PORTABLE-WELDING-CART`

### `power` (1)

- `G3D-POLYHAVEN-POWER-BOX-01`

### `retro` (1)

- `G3D-POLYHAVEN-RETRO-MULTIMETER`

### `screw` (1)

- `G3D-SIMREADY-SCREW-HIGH-RES`

### `steering` (3)

- `G3D-SIMREADY-STEERING-RACK-BOOT-A01`
- `G3D-SIMREADY-STEERING-TIEROD-INNER-A01`
- `G3D-SIMREADY-STEERING-TIEROD-OUTER-A01`

### `wheelassembly` (9)

- `G3D-SIMREADY-WHEELASSEMBLY-TIRE-A01`
- `G3D-SIMREADY-WHEELASSEMBLY-TIRE-B01`
- `G3D-SIMREADY-WHEELASSEMBLY-TIRE-C01`
- `G3D-SIMREADY-WHEELASSEMBLY-TIRE-D01`
- `G3D-SIMREADY-WHEELASSEMBLY-WHEEL-RIM-A01`
- `G3D-SIMREADY-WHEELASSEMBLY-WHEEL-RIM-C01`
- `G3D-SIMREADY-WHEELASSEMBLY-WHEEL-RIM-D01`
- `G3D-SIMREADY-WHEELASSEMBLY-WHEEL-RIM-E01`
- `G3D-SIMREADY-WHEELASSEMBLY-WHEEL-RIM-F01`

## What these assets are, and what they are not

Every acquired NVIDIA asset is a **SimReady measured model at real-world scale**: geometry authored
for physics simulation, with semantic grouping and a real size in metres. That makes it a class B
asset and a good visual and physics stand-in.

None is OEM CAD. No acquired NVIDIA asset states an OEM part number, a tolerance, a service drawing,
a fitment or a vehicle application. Therefore:

- every acquired asset stays compatibility state **C** (generic / unknown);
- none is accuracy class **A** (verified engineering CAD with documented dimensions);
- the repository does not claim a SimReady M8 bolt is the bolt for any particular vehicle, and does
  not claim two variants of a control arm are interchangeable because they look alike.

## Industrial assets deliberately not taken

The SimReady directory also holds `vehicleSupport_` (axle stands, differential stands), `serviceTool_`
(AC recharge machines, brake-piston wind-back kits), `testingTool_`, `handTool_` and `equipment_`.
These support work on a vehicle; they are not parts of one. They are excluded from the plan and
recorded here so the exclusion is visible rather than silent.

## Categories this filled

Categories the Phase 5 brief named as missing, and what the NVIDIA set supplied:

| Area | What NVIDIA supplied | Result |
| --- | --- | --- |
| Fasteners_And_Small_Parts | factory_ bolts (M4 to M20), hardware_ brackets, screw_ | 19 assets stored |
| HVAC_System | consumable_ cabin filters, plus hvac_ vent-system parts | 37 assets stored |
| Steering_Components | steering_ rack boot and inner/outer tie rods | 3 assets stored |
| AC compressor, condenser, evaporator, blower motor, expansion valve | none in the SimReady set: the hvac_ prefix is vent-system ducts only | still missing |
| Transmission_Components (CVT, torque converter) | no CVT or torque converter in any approved source | still missing |
| Electrical_Components (wiring harness, EV inverter) | no wiring harness or EV inverter in any approved source | still missing |
| OEM-specific components | no OEM part or OEM part number in any approved source | still missing |
