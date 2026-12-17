# UI improvements report (generated)

`viewer/index.html` now has:

| Area | Behaviour |
| --- | --- |
| Layout | Three columns on desktop (sidebar, 3D viewport, technical panel); stacked on mobile with a scrollable sidebar. |
| Manufacturer sidebar | 46 manufacturer records; selecting one scopes the vehicle list and the asset list. |
| Vehicle hierarchy | Expandable manufacturer -> model -> categories -> components tree (`data/hierarchy/index.json`) with counts, compatibility state, availability and missing-data marks. |
| Component explorer | Filters (search, manufacturer, vehicle, year, category, accuracy, licence, compatibility state) and the filtered asset list. |
| 3D viewport | Orbit controls, X-Ray opacity, pick highlight, exploded slider. |
| Technical information panel | Loaded asset facts, derived component record, metadata.json fields. |
| Compatibility panel | State, confidence, evidence, OEM part number (null when none). |
| Comparison mode | Two assets in one scene at a shared scale with synchronised rotation and zoom, and a side-by-side table. |
| Exploded-view controls | Slider plus assembly coverage state per system. |
| Shareable links | `?brand=`, `?vehicle=`, `?category=`, `?part=`, `?compatibility=`, `?accuracy=`, `?licence=`, `?year=`, `?q=`, `?asset=`, plus a copy-link button. |

Shareable links follow the Phase 5 brief: `?brand=peugeot`, `?vehicle=Peugeot_206`,
`?category=Engine_Components`, `?part=turbocharger`, `?compatibility=C`, and they combine.
The URL is updated as filters change and restored on load.

Live checks are recorded in the commit message and the chat, not in this generated file.
