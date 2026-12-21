# Phase 1.3 — Licensing and Provenance Audit (Discovery Only)

No files were acquired in this pass. This audit covers the **11 eligible candidates** and the **24 deferred/rejected** entries in `manifests/phase1_3_candidates.json`.

## Eligible licences

| Licence | Candidates | Commercial use | Attribution |
| --- | ---: | --- | --- |
| CC0-1.0 | 5 | yes | not required; attribution still recorded |
| CC BY 3.0 | 6 | yes | required |
| **Total** | **11** | **all commercial-use compatible** | **6 require attribution** |

No NC, ND or unknown licence is in the eligible set. The 53 existing recordings are untouched; their 53 SHA-256 values and licence records remain as verified in Phase 1.2.

## Per-candidate licence evidence

| Candidate | Licence evidence | Provenance confidence | Notes / conditions |
| --- | --- | --- | --- |
| p13_fs_86234 | Openverse/Freesound CC0-1.0, public page | medium | Freesound preview endpoint; suspected creak only |
| p13_wm_citroen_bx_suspension | Commons extmetadata LicenseShortName `CC BY 3.0`, LicenseUrl `by/3.0`, own work | high | date 2008-03-15; vehicle and action explicitly described |
| p13_wm_peugeot_406_turbo_blowoff | Commons extmetadata `CC BY 3.0` | medium | title names HKS blow-off valve; licence review flag to check |
| p13_wm_fiat_coupe_turbo | Commons extmetadata `CC BY 3.0`; category includes “License review needed (audio)” | medium | review the licence before promoting |
| p13_wm_ford_mondeo_turbo | Commons extmetadata `CC BY 3.0`; “License review needed (audio)” | medium | review the licence; long 394 s file |
| p13_fs_431817 | Openverse/Freesound CC0-1.0 | medium | car AC hum; Freesound preview |
| p13_fs_431842 | Openverse/Freesound CC0-1.0 | medium | ventilation slot foley; Freesound preview |
| p13_fs_50901 | Openverse/Freesound CC0-1.0 | medium | car air vent; Freesound preview |
| p13_wm_renault_zoe_pedestrian | Commons extmetadata `CC BY 3.0`; description names Renault Zoe pedestrian alert | high | creator Erwin Lindsen; YouTube source credited |
| p13_wm_bmw_i8_exhaust | Commons extmetadata `CC BY 3.0`; “License review needed (audio)” | medium | BMW i8 identified by title; hybrid powertrain is model knowledge, flagged |
| p13_fs_481675 | Freesound sound page explicitly shows Creative Commons 0; creator craigsmith | medium | description mentions brake squeaks and gear grinding; vintage Hollywood optical/mag effects digitised from USC Cinema; not a specific vehicle |

## Deferred / rejected licence findings

- **CC0/CC BY but outside priority or provenance weak**: 5 valid outside-priority candidates, 3 Lingua Libre pronunciation files (CC0 / CC BY-SA 4.0), 1 non-specific squeak and 1 turbo candidate whose title does not state turbo.
- **Unknown licence (not eligible)**: 3 Internet Archive items have no `licenseurl` in metadata (`FastCarSoundEffects` and two 78rpm motor-car noise records). They stay rejected until licence evidence is recorded.
- **Wrong source / non-automotive**: tram (CC BY 3.0), toy car (CC BY 4.0), turboprop aircraft (CC BY 4.0), synthetic Tesla Monster growl (CC BY 4.0), Tesla coil (CC0), vaporizer (CC BY 3.0), city ambience (CC BY 4.0) and construction paving (CC BY 4.0).

## Provenance rules for the acquisition plan

- Every acquired file must keep its source page, direct URL, creator, licence, licence URL and attribution line.
- Commons “License review needed (audio)” entries are eligible but flagged; acquisition may proceed, while the final report must state the review flag and not hide it.
- Freesound previews are transcoded listening copies, not original uploads; original WAV/FLAC may require Freesound login/OAuth. The existing Phase 1.2 policy preserves the original bytes actually downloaded and records the preview status.
- No fault is promoted to `confirmed_fault` from a title or description; the two new fault sounds remain `suspected_fault`.
- SHA-256, duplicate checks (exact + perceptual), quarantine screen and previews are applied only during the acquisition phase, after approval.

## Acquisition outcome (2026-12-18T15:07:13Z)

- Candidates attempted: 11; retained/verified: 11; quarantined: 0; failed: 0.
- Licence recheck outcomes: p13_fs_86234=verified, p13_wm_citroen_bx_suspension=verified, p13_wm_peugeot_406_turbo_blowoff=verified, p13_wm_fiat_coupe_turbo=verified, p13_wm_ford_mondeo_turbo=verified, p13_fs_431817=verified, p13_fs_431842=verified, p13_fs_50901=verified, p13_wm_renault_zoe_pedestrian=verified, p13_wm_bmw_i8_exhaust=verified, p13_fs_481675=verified
- All retained files have commercial-use-compatible licences and recorded attribution text.

## Acquisition outcome (2026-12-21T18:44:04Z)

- Candidates attempted: 11; retained/verified: 11; quarantined: 0; failed: 0.
- Licence recheck outcomes: p13_fs_86234=None, p13_wm_citroen_bx_suspension=None, p13_wm_peugeot_406_turbo_blowoff=None, p13_wm_fiat_coupe_turbo=None, p13_wm_ford_mondeo_turbo=None, p13_fs_431817=None, p13_fs_431842=None, p13_fs_50901=None, p13_wm_renault_zoe_pedestrian=None, p13_wm_bmw_i8_exhaust=None, p13_fs_481675=None
- All retained files have commercial-use-compatible licences and recorded attribution text.
