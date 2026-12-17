# Missing assets report

What is still missing after Phase 5, per component group, with the state of the search for each.
A group is only called not found for a source that was actually inspected.

## The Phase 5 priority gaps

| Group | Category | State of the search | Result |
| --- | --- | --- | --- |
| Fasteners and small parts | Fasteners_And_Small_Parts | NVIDIA SimReady `factory_` bolts M4-M20, `hardware_` brackets and `screw_` | 19 stored |
| AC compressor | HVAC_System | the SimReady `hvac_` prefix is vent-system ducts only; no compressor in any approved source | open |
| Condenser | HVAC_System | no condenser in any approved source | open |
| Evaporator | HVAC_System | no evaporator in any approved source | open |
| Blower motor | HVAC_System | no blower motor in any approved source | open |
| Expansion valve | HVAC_System | no expansion valve in any approved source | open |
| CVT transmission | Transmission_Components | no CVT in any approved source | open |
| Torque converter | Transmission_Components | no torque converter in any approved source | open |
| Wiring harness | Electrical_Components | no wiring harness in any approved source; USDCraft's 'Cable Harness' is a deformable soft object, not a vehicle harness | open |
| EV inverter | Electrical_Components | no EV inverter in any approved source | open |
| OEM-specific components | - | no OEM part number or OEM-identified asset in any approved source | open |

## Categories with no asset

- `Complete_Vehicles`

## What the SimReady scan found, group by group

Source: `data/discovery/missing_parts_candidates.json`. A candidate here is a file name from the
directory listing. A file name is never evidence of a licence, a part number or a fitment.

| Scan measure | Value |
| --- | --- |
| GLB files in the mirror | 2595 |
| Files under a mapped prefix | 324 |
| Files under an excluded prefix | 22 |
| Files under no mapped prefix | 2249 |
| Distinct unmapped prefixes | 172 |

| Group | Candidates | Match rule |
| --- | --- | --- |
| Fasteners (bolts, nuts, washers, screws, clips, brackets, connectors, rivets, studs, clamps) | 2 | token in FASTENER_TOKENS unless the name is a windshield-washer system part |
| AC compressor | 0 | name has a 'compressor' token and an air/ac/condition token |
| Condenser | 0 | name has a 'condenser' token |
| Evaporator | 0 | name has an 'evaporator' token |
| Blower motor | 0 | name has a 'blower' token |
| Expansion valve | 0 | name has both 'expansion' and 'valve' tokens |
| Wiring harness | 0 | name has a 'harness' token, or 'wiring'/'wire' with 'harness' |
| EV inverter | 0 | name has an 'inverter' token |
| CVT transmission | 0 | name has a 'cvt' token, or 'continuously' with 'variable' |
| Torque converter | 0 | name has both 'torque' and 'converter' tokens |

## Unmapped prefixes that are automotive

The scan leaves every prefix the plan does not map unclassified. The automotive ones are listed
here with what they turned out to be, so a prefix is never silently ignored:

| Prefix | Files | Bytes | Decision |
| --- | --- | --- | --- |
| `lighting` | 17 | 19839940 | lighting fixtures and mountings, not automotive: not mapped |
| `structure` | 15 | 17802796 | structural beams, not an automotive part: not mapped |
| `climate` | 6 | 20874092 | shop heaters and fans, not vehicle HVAC: not mapped |
| `tiretool` | 6 | 37899016 | tyre-service tools, not parts of a vehicle: not mapped |
| `vehicle` | 5 | 26749588 | a forklift, not an automotive component: not mapped |
| `extrusion` | 3 | 996948 | aluminium profile stock, not an automotive part: not mapped |
| `steering` | 3 | 2229656 | steering-rack parts, mapped to steering |
| `engine` | 2 | 880104 | engine gaskets, mapped to engine |

## Industrial assets never classified as automotive

`vehicleSupport_`, `serviceTool_`, `testingTool_`, `handTool_`, `powertool_`, `equipment_` and
`pallet_` hold garage stands, service machines, workshop tools and logistics equipment. They
support automotive work; they are not automotive parts. They are excluded, and no count in this
repository includes them.

## Next step for any gap

1. A source must state a redistribution-permitting licence for the specific asset.
2. The file is downloaded through an acquisition plan entry, with its budget and its per-file cap.
3. SHA-256, geometry validation and the duplicate check run before it is stored.
4. Only then is the asset counted, and only then does it get a compatibility state - which stays C
   unless an OEM part number or a fitment document names it.
