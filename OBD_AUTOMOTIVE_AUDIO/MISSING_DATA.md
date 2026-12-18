# OBD Automotive Audio — missing data and acquisition plan

| Target category | Valid retained | Missing (target 2) | Candidate sources | Licence availability | Feasibility | Required evidence for a reliable label |
| --- | ---: | ---: | --- | --- | --- | --- |
| normal_engine_idle | 0 | 2 | Wikimedia Commons / Internet Archive audio search; Freesound requires FREESOUND_API_KEY | CC0 / CC BY / Public Domain where the source states it; Freesound needs a token | ready to query now | source statement of a normal idling engine / a normal operating recording |
| engine_knocking | 0 | 2 | Wikimedia Commons / Internet Archive; Freesound with token; YouTube-licensed CC BY videos on Commons | CC0 / CC BY / Public Domain where the source states it; Freesound needs a token | ready to query now | a recording the source states is engine knock (not a filename word alone); second opinion (spectral) or a workshop source |
| engine_misfire | 0 | 2 | Wikimedia Commons / Internet Archive; Freesound with token | CC0 / CC BY / Public Domain where the source states it; Freesound needs a token | ready to query now | a source that states misfire, with engine/vehicle context and length (not a clap/tick sound effect) |
| valvetrain_noise | 0 | 2 | Internet Archive; Freesound with token | CC0 / CC BY / Public Domain where the source states it; Freesound needs a token | ready to query now | a source that states valve train / tappet noise; single isolated part recording |
| timing_chain_noise | 0 | 2 | Internet Archive; Freesound with token | CC0 / CC BY / Public Domain where the source states it; Freesound needs a token | ready to query now | the source text must name the symptom or condition |
| starter_motor | 0 | 2 | Internet Archive (USC sound effect archive); Freesound with token | CC0 / CC BY / Public Domain where the source states it; Freesound needs a token | ready to query now | the source text must name the symptom or condition |
| alternator | 0 | 2 | Internet Archive; Freesound with token | CC0 / CC BY / Public Domain where the source states it; Freesound needs a token | ready to query now | the source text must name the symptom or condition |
| fuel_pump | 0 | 2 | Internet Archive; Freesound with token | CC0 / CC BY / Public Domain where the source states it; Freesound needs a token | ready to query now | the source text must name the symptom or condition |
| fuel_injector | 0 | 2 | Internet Archive; Freesound with token | CC0 / CC BY / Public Domain where the source states it; Freesound needs a token | ready to query now | the source text must name the symptom or condition |
| turbocharger | 0 | 2 | Internet Archive; Commons; Freesound with token | CC0 / CC BY / Public Domain where the source states it; Freesound needs a token | ready to query now | the source text must name the symptom or condition |
| exhaust_leak | 0 | 2 | Internet Archive; Freesound with token | CC0 / CC BY / Public Domain where the source states it; Freesound needs a token | ready to query now | the source text must name the symptom or condition |
| transmission_noise | 3 | 0 | Internet Archive; Freesound with token | CC0 / CC BY / Public Domain where the source states it; Freesound needs a token | needs more distinct recordings | the source text must name the symptom or condition |
| brake_squeal | 1 | 1 | Internet Archive (ambient brake squeal records); Freesound with token | CC0 / CC BY / Public Domain where the source states it; Freesound needs a token | needs more distinct recordings | the source text must name the symptom or condition |
| wheel_bearing | 0 | 2 | Internet Archive; Freesound with token | CC0 / CC BY / Public Domain where the source states it; Freesound needs a token | ready to query now | the source text must name the symptom or condition |
| suspension_knock | 0 | 2 | Internet Archive; Freesound with token | CC0 / CC BY / Public Domain where the source states it; Freesound needs a token | ready to query now | the source text must name the symptom or condition |
| hybrid_ev_motor | 0 | 2 | Wikimedia Commons / Internet Archive (EV and hybrid recordings) | CC0 / CC BY / Public Domain where the source states it; Freesound needs a token | ready to query now | the source text must name the symptom or condition |

## Status of the historical `aud_fs_*.mp3` files

- They exist only in the device working tree (never committed): 33 Freesound preview files named `aud_fs_<freesound id>_<slug>.mp3`.
- No metadata, licence, author or source URL was recorded with them, and the Freesound API v2 answers HTTP 401 without a token.
- They are NOT imported into the manifest; register them only after the Freesound API (with `FREESOUND_API_KEY`) returns each sound's licence and author.
