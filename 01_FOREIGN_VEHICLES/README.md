# 01 — Foreign vehicles

Folder layout for vehicles sold outside Iran:

```
<Brand>/<Model>/<Year or Generation>/
    Exterior/
    Interior/
    Engine/
    Transmission/
    Chassis/
    Suspension/
    Braking_System/
    Steering_System/
    Electrical_System/
    Fuel_System/
    Cooling_System/
    Exhaust_System/
    HVAC_System/
    Wheels_And_Tires/
    Fasteners_And_Small_Parts/
```

Status in release 0.1.0: **no brand-verified asset has been stored yet.** Folders
that exist now contain a generated `README.md` describing the vehicle's catalog
record (status, missing components, external-only search links). See
[08_DOCUMENTATION/INITIAL_VEHICLES_STATUS.md](../../08_DOCUMENTATION/INITIAL_VEHICLES_STATUS.md).

When brand-verified assets are added, each asset lives in its own `Upper_Camel_Case`
folder under the matching component folder, with `metadata.json`, the asset file
and a `preview.*` image (see CONTRIBUTING.md).
