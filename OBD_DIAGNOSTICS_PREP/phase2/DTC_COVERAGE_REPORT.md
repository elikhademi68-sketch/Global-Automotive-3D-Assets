# DTC Coverage Report — Phase 2

Generated: 2026-12-23. Evidence date: 2026-12-18.

Base KB: **36** records. Expanded Phase 4 KB: **3768** records (3732 added). OBDex reviewed generic codes available: **9533**.

Phase 4 adds every reviewed OBDex P0xx generic-range code that states at least one possible cause; codes without a stated cause are skipped so the schema's possible-cause requirement is not filled with invented text. Every added entry keeps `confirmed_fault: null` and `confirmed: false` on every possible cause. OBDex sources were not re-fetched by this workstream.

## Coverage by category against OBDex reviewed codes

| Category | OBDex reviewed codes | KB records | Coverage |
| --- | ---: | ---: | ---: |
| B | 323 | 20 | 6.19% |
| C | 626 | 22 | 3.51% |
| P | 7355 | 3704 | 50.36% |
| U | 1229 | 22 | 1.79% |

## Largest OBDex families (top 30 by reviewed-code count)

| Family | Category | OBDex codes | KB records | Coverage |
| --- | --- | ---: | ---: | ---: |
| C05 | C | 256 | 0 | 0.0% |
| P01 | P | 256 | 256 | 100.0% |
| P02 | P | 256 | 256 | 100.0% |
| P04 | P | 256 | 256 | 100.0% |
| P05 | P | 256 | 256 | 100.0% |
| P06 | P | 256 | 256 | 100.0% |
| P07 | P | 256 | 256 | 100.0% |
| P0A | P | 256 | 256 | 100.0% |
| P0B | P | 256 | 256 | 100.0% |
| P0C | P | 256 | 256 | 100.0% |
| P0D | P | 256 | 256 | 100.0% |
| P20 | P | 256 | 0 | 0.0% |
| P21 | P | 256 | 0 | 0.0% |
| P22 | P | 256 | 0 | 0.0% |
| P23 | P | 256 | 0 | 0.0% |
| P24 | P | 256 | 0 | 0.0% |
| P25 | P | 256 | 0 | 0.0% |
| P26 | P | 256 | 0 | 0.0% |
| P2A | P | 256 | 0 | 0.0% |
| P2B | P | 256 | 0 | 0.0% |
| P2C | P | 256 | 0 | 0.0% |
| P00 | P | 255 | 255 | 100.0% |
| P0E | P | 255 | 255 | 100.0% |
| P2D | P | 254 | 0 | 0.0% |
| P03 | P | 253 | 253 | 100.0% |
| P28 | P | 247 | 0 | 0.0% |
| P27 | P | 242 | 0 | 0.0% |
| P08 | P | 234 | 234 | 100.0% |
| P2E | P | 192 | 0 | 0.0% |
| U01 | U | 182 | 2 | 1.1% |

## Families with zero KB coverage (top 40)

| Family | Category | OBDex codes |
| --- | --- | ---: |
| C05 | C | 256 |
| P20 | P | 256 |
| P21 | P | 256 |
| P22 | P | 256 |
| P23 | P | 256 |
| P24 | P | 256 |
| P25 | P | 256 |
| P26 | P | 256 |
| P2A | P | 256 |
| P2B | P | 256 |
| P2C | P | 256 |
| P2D | P | 254 |
| P28 | P | 247 |
| P27 | P | 242 |
| P2E | P | 192 |
| U04 | U | 181 |
| U02 | U | 174 |
| U05 | U | 161 |
| U06 | U | 160 |
| P34 | P | 155 |
| U35 | U | 119 |
| C06 | C | 115 |
| U03 | U | 80 |
| B01 | B | 75 |
| U30 | U | 55 |
| C02 | C | 36 |
| B02 | B | 32 |
| C01 | C | 21 |
| C03 | C | 20 |
| C08 | C | 18 |
| B05 | B | 17 |
| C09 | C | 16 |
| C04 | C | 15 |
| B03 | B | 14 |
| C07 | C | 13 |
| B08 | B | 12 |
| B04 | B | 8 |
| B09 | B | 8 |
| B06 | B | 3 |
| B07 | B | 2 |

## Relationship gaps

| Gap | Codes |
| --- | ---: |
| Without sensor/PID mapping | 0 |
| Without related components | 0 |
| Without a stored component asset example | 2938 |
| Without OBDex related codes | 36 |

## Limits

- OBDex is a reviewed community database, not the official SAE J2012 text.
- No DTC is confirmed for any vehicle; generic causes are possible causes only.
- A production KB needs OEM service-data licensing/review and test-limit validation.
