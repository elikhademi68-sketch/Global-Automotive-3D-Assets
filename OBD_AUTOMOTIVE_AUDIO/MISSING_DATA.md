# OBD Automotive Audio — missing data report

Target categories: **17**. Categories with no verified recording: **15**.

## Categories with no recording

- `alternator`
- `brake_squeal`
- `engine_knocking`
- `engine_misfire`
- `exhaust_leak`
- `fuel_pump`
- `hybrid_ev_motor`
- `normal_engine_idle`
- `starter_motor`
- `suspension_knock`
- `timing_chain_noise`
- `transmission_noise`
- `turbocharger`
- `valvetrain_noise`
- `wheel_bearing`

## Categories with only one recording (insufficient verified examples)

- `bearing_noise` (1 recording)
- `fuel_injector` (1 recording)

## Normal vs abnormal imbalance

- normal_operation: **9**
- suspected_fault: **1**
- confirmed_fault: **0**
- synthetic_sound: **0**
- unknown: **1**

## Vehicle type coverage

- Recordings whose source text names a vehicle type: **2** of 11
- No source states a VIN, make, model or year for its recording unless the title does; nothing is assigned here.

## Sources still restricted

- **internet_archive**: none for public items; licence must be CC0/CC BY/Public Domain
- **wikimedia_commons**: only files whose own LicenseShortName is CC0/CC BY/Public domain are accepted
- **huggingface_datasets**: only datasets tagged audio with a cc0-1.0/cc-by-4.0 licence tag and not gated
- **github**: only repositories whose detected licence is CC0-1.0 are accepted
- **freesound**: API v2 requires an authentication token; the HQ preview MP3 on cdn.freesound.org is openly served
- **bbc_sound_effects**: the terms page is not machine-readable (JavaScript-rendered) and commercial use is not granted by the published licence; no BBC recording is acquired until the licence is verified
