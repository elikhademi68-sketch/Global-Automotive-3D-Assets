# OBD Automotive Audio — label integrity report

Retained recordings: **53** · quarantined: **5**

| Label | Retained |
| --- | ---: |
| confirmed_fault | 0 |
| suspected_fault | 7 |
| normal_operation | 45 |
| synthetic_sound | 0 |
| unknown | 1 |

## Rules

- No `suspected_fault` is promoted to `confirmed_fault` without source evidence that states a confirmation; none exists yet, so confirmed_fault is 0.
- Every retained recording carries `label_evidence`, `label_evidence_source`, `verification_status` and `confidence`.
- `human_review_required` is true for every recording whose label is unknown or suspected_fault, or whose confidence is low.

| Recording | Label | Evidence | Confidence | Human review |
| --- | --- | --- | --- | --- |
| `ia_gold-tape-13-13-1-cars` | unknown | the source text names no condition | low | True |
| `legacy_aud-fs-115199-car-engine-rev-inside` | normal_operation | category read from the pre-existing folder path only; no source text was recorded with the file | medium | False |
| `legacy_aud-fs-118243-column-gear-select-up-mono` | normal_operation | category read from the pre-existing folder path only; no source text was recorded with the file | medium | False |
| `legacy_aud-fs-119068-car-door-closing-sudden` | normal_operation | category read from the pre-existing folder path only; no source text was recorded with the file | medium | False |
| `legacy_aud-fs-128160-diesel-truck-idling-front` | normal_operation | category read from the pre-existing folder path only; no source text was recorded with the file | medium | False |
| `legacy_aud-fs-128188-car-engine-start-and-stop-int` | normal_operation | category read from the pre-existing folder path only; no source text was recorded with the file | medium | False |
| `legacy_aud-fs-152657-wheel-spin-on-gravel` | normal_operation | category read from the pre-existing folder path only; no source text was recorded with the file | low | True |
| `legacy_aud-fs-164217-car-start-drive-away` | normal_operation | category read from the pre-existing folder path only; no source text was recorded with the file | medium | False |
| `legacy_aud-fs-174832-mitsubishi-imiev-door-close-2` | normal_operation | category read from the pre-existing folder path only; no source text was recorded with the file | low | True |
| `legacy_aud-fs-18620-car-revving` | normal_operation | category read from the pre-existing folder path only; no source text was recorded with the file | medium | False |
| `legacy_aud-fs-186554-ford-edge-start` | normal_operation | category read from the pre-existing folder path only; no source text was recorded with the file | low | True |
| `legacy_aud-fs-195994-car-turn-signal-blinker-left-right` | normal_operation | category read from the pre-existing folder path only; no source text was recorded with the file | medium | False |
| `legacy_aud-fs-250009-old-car-engine-start-and-stop` | normal_operation | category read from the pre-existing folder path only; no source text was recorded with the file | medium | False |
| `legacy_aud-fs-273334-wrx-exhaust-sounds` | normal_operation | category read from the pre-existing folder path only; no source text was recorded with the file | medium | False |
| `legacy_aud-fs-324138-car-door-close-engine-start` | normal_operation | category read from the pre-existing folder path only; no source text was recorded with the file | medium | False |
| `legacy_aud-fs-332850-diesel-car-engine-in-street` | normal_operation | category read from the pre-existing folder path only; no source text was recorded with the file | medium | False |
| `legacy_aud-fs-345066-car-door-closing-from-inside` | normal_operation | category read from the pre-existing folder path only; no source text was recorded with the file | medium | False |
| `legacy_aud-fs-345558-car-engine-exterior-a` | normal_operation | category read from the pre-existing folder path only; no source text was recorded with the file | medium | False |
| `legacy_aud-fs-345925-car-engine` | normal_operation | category read from the pre-existing folder path only; no source text was recorded with the file | medium | False |
| `legacy_aud-fs-346857-car-engine` | normal_operation | category read from the pre-existing folder path only; no source text was recorded with the file | medium | False |
| `legacy_aud-fs-350489-michigan-avenue-night-traffic` | normal_operation | category read from the pre-existing folder path only; no source text was recorded with the file | medium | False |
| `legacy_aud-fs-384967-seatbelt-warning-auto` | normal_operation | category read from the pre-existing folder path only; no source text was recorded with the file | low | True |
| `legacy_aud-fs-405322-car-engine-start` | normal_operation | category read from the pre-existing folder path only; no source text was recorded with the file | medium | False |
| `legacy_aud-fs-425158-car-engine-start-up-running-and-turning-off` | normal_operation | category read from the pre-existing folder path only; no source text was recorded with the file | medium | False |
| `legacy_aud-fs-425844-renault-master-dci135-start-idle-drive-away` | normal_operation | category read from the pre-existing folder path only; no source text was recorded with the file | low | True |
| `legacy_aud-fs-435656-ford-ltl-9000-engine-start-and-idle` | normal_operation | category read from the pre-existing folder path only; no source text was recorded with the file | medium | False |
| `legacy_aud-fs-452549-older-car-door-close-rattly` | normal_operation | category read from the pre-existing folder path only; no source text was recorded with the file | medium | False |
| `legacy_aud-fs-457560-sports-car-engine-acceleration` | normal_operation | category read from the pre-existing folder path only; no source text was recorded with the file | medium | False |
| `legacy_aud-fs-478593-car-engine-false-start-4x` | suspected_fault | category read from the pre-existing folder path only; no source text was recorded with the file | low | True |
| `legacy_aud-fs-478756-supercar-rev` | normal_operation | category read from the pre-existing folder path only; no source text was recorded with the file | medium | False |
| `legacy_aud-fs-479351-car-engine-starting` | normal_operation | category read from the pre-existing folder path only; no source text was recorded with the file | medium | False |
| `legacy_aud-fs-517673-car-horn` | normal_operation | category read from the pre-existing folder path only; no source text was recorded with the file | medium | False |
| `legacy_aud-fs-529222-gear-shift-park-reverse-drive-interior-honda` | normal_operation | category read from the pre-existing folder path only; no source text was recorded with the file | medium | False |
| `legacy_aud-fs-566124-car-turn-signal-4` | normal_operation | category read from the pre-existing folder path only; no source text was recorded with the file | medium | False |
| `legacy_aud-fs-571344-car-engine-starting` | normal_operation | category read from the pre-existing folder path only; no source text was recorded with the file | medium | False |
| `legacy_aud-fs-584878-starting-car-engine` | normal_operation | category read from the pre-existing folder path only; no source text was recorded with the file | medium | False |
| `legacy_aud-fs-585215-maserati-granturismo-sport-launch` | normal_operation | category read from the pre-existing folder path only; no source text was recorded with the file | low | True |
| `legacy_aud-fs-614627-screeching-tyres-tires` | normal_operation | category read from the pre-existing folder path only; no source text was recorded with the file | medium | False |
| `legacy_aud-fs-614695-e-type-jaguar-rev-twice-mono` | normal_operation | category read from the pre-existing folder path only; no source text was recorded with the file | low | True |
| `legacy_aud-fs-614698-e-type-jaguar-rev-mono` | normal_operation | category read from the pre-existing folder path only; no source text was recorded with the file | low | True |
| `legacy_aud-fs-614700-e-type-jaguar-rev-idle-mono` | normal_operation | category read from the pre-existing folder path only; no source text was recorded with the file | low | True |
| `legacy_aud-fs-82321-squeaky-brakes-dry` | suspected_fault | category read from the pre-existing folder path only; no source text was recorded with the file | low | True |
| `legacy_aud-fs-83914-car-starting` | normal_operation | category read from the pre-existing folder path only; no source text was recorded with the file | medium | False |
| `wm_file-bmw-m5-competition-with-fi-exhaust-engine-and-exhaust-sound-youtube-krtdwpk` | normal_operation | the source text describes normal operation of a vehicle or a component | medium | False |
| `wm_file-ford-sierra-rs-cosworth-tuned-about-600-hp-engine-and-exhaust-sound-youtube` | normal_operation | the source text describes normal operation of a vehicle or a component | medium | False |
| `wm_file-interspecific-comparison-of-traffic-noise-effects-on-dove-coo-transmission` | suspected_fault | the source text names a noise/fault symptom for this component | low | True |
| `wm_file-interspecific-comparison-of-traffic-noise-effects-on-dove-coo-transmission_02` | suspected_fault | the source text names a noise/fault symptom for this component | low | True |
| `wm_file-interspecific-comparison-of-traffic-noise-effects-on-dove-coo-transmission_03` | suspected_fault | the source text names a noise/fault symptom for this component | low | True |
| `wm_file-interspecific-comparison-of-traffic-noise-effects-on-dove-coo-transmission_04` | suspected_fault | the source text names a noise/fault symptom for this component | low | True |
| `wm_file-interspecific-comparison-of-traffic-noise-effects-on-dove-coo-transmission_05` | suspected_fault | the source text names a noise/fault symptom for this component | low | True |
| `wm_file-kia-stinger-gt-with-fi-exhaust-engine-and-exhaust-sound-youtube-p84rwu1ujba` | normal_operation | the source text describes normal operation of a vehicle or a component | medium | False |
| `wm_file-maserati-levante-gts-with-fi-exhaust-engine-and-exhaust-sound-youtube-vqrvs` | normal_operation | the source text describes normal operation of a vehicle or a component | medium | False |
| `wm_file-porsche-cayman-with-fi-exhaust-engine-and-exhaust-sound-youtube-dpozedniseu` | normal_operation | the source text describes normal operation of a vehicle or a component | medium | False |
