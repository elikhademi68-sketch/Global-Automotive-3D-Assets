# Workstream C — Diagnostic UX specification report

Workstream: C (diagnostic UX).
Evidence date: 2026-12-18.
Specification: [`../ux/DIAGNOSTIC_UX_SPECIFICATION.md`](../ux/DIAGNOSTIC_UX_SPECIFICATION.md)
Screen contracts: [`../data/workstream_c/screen_specs.json`](../data/workstream_c/screen_specs.json)
Visual references: [`../ux/diagnostic_flow_wireframes.html`](../ux/diagnostic_flow_wireframes.html)
Sample report: [`../ux/sample_diagnostic_report.md`](../ux/sample_diagnostic_report.md)

## What was produced

Implementation-ready UI specifications and visual references for the seven requested
screens. No existing backend was changed; the specs are written to consume the Workstream
A-D datasets and existing repository data read-only.

| # | Screen | Route | Key data | Core evidence rule |
| --- | --- | --- | --- | --- |
| 1 | Vehicle identification | `#/session/new/vehicle` | Workstream D vehicle records; runtime Mode 09 PID 02; existing manufacturer records | Every field shows evidence state; no make/model guessed from an empty VIN. |
| 2 | OBD connection | `#/session/:sessionId/connect` | Runtime adapter; Workstream B protocol model; Workstream D generic protocol list | Protocol shown is what the adapter reports; not a compatibility claim. |
| 3 | Live sensor dashboard | `#/session/:sessionId/live` | Runtime Mode 01 PIDs; Workstream B PID hints | Unsupported/stale readings never appear as zero. |
| 4 | DTC fault list | `#/session/:sessionId/codes` | Runtime Modes 03/07/0A/02; Workstream B KB | Stored/pending/permanent are ECU statuses, not confirmed faults; clear needs modal. |
| 5 | Interactive vehicle component map | `#/session/:sessionId/map` | Workstream A index; existing `ASSET_INDEX.json` and metadata; Workstream B related components | Visual reference only; discovered-only candidates never load as acquired. |
| 6 | Fault explanation | `#/session/:sessionId/codes/:code` | Workstream B KB + verification model; Workstream A assets | Causes are possible until a measured test against a service limit is recorded and explicitly confirmed. |
| 7 | Diagnostic report | `#/session/:sessionId/report` | Local session; Workstream B evidence/confirmation model; Workstream A metadata | Possible causes and vehicle-verified findings are separate columns; VIN masked by default. |

## UX principles embodied

- Evidence-first labels on vehicles, assets, protocols and causes; evidence legend
  available from every session screen.
- "Possible cause — not confirmed" is the default for every KB cause. A failed test gives
  "partially verified test only" until the user explicitly confirms with recorded
  evidence.
- "Not supported by this ECU" and "Stale — last value at HH:MM:SS" replace zero values.
- "Discovered only — not downloaded" candidates are separated from acquired assets.
- Component map always carries "Visual reference only — not a fitment or wiring claim";
  compatibility state C is shown as "Visual proxy — compatibility state C (no OEM
  fitment evidence)".
- Mode 04 clearing requires an explicit confirmation with consequences; never automatic.
- Privacy: VIN redacted in exports by default; no location unless opted in.

## Accessibility and localization

- 44 px targets, visible focus, text + icon status (not colour only), WCAG AA contrast.
- Screen-reader labels, `aria-live` step status, `role="alert"` error banners, modal focus
  trap, tables with captions, sparkline tabular alternative, reduced-motion support.
- English + Persian RTL; VIN/codes/PIDs/raw bytes stay LTR monospace. UI copy is
  translated, raw ECU bytes and SAE definitions are not silently changed.

## Visual reference deck

`diagnostic_flow_wireframes.html` is a self-contained static HTML/CSS page with seven
phone frames (one per screen) using the dark palette tokens. It is a visual reference,
not a working diagnostic app: it has no adapter, no backend calls and sample values only.
Tabs switch between the seven frames without external assets.

It was written directly but was not opened in a browser in this phone environment, so a
rendering check (especially the 860 px breakpoint and RTL mirroring) is a review step.

## Implementation-ready details included

- Screen contracts JSON with layout, components, data bindings, states, actions,
  accessibility, evidence rules and acceptance criteria for each screen.
- Session data model sketch (TypeScript) for local session storage.
- Route map, guard rules, shared evidence badges/status chips and mandatory disclaimer.
- Sample diagnostic report showing an all-unconfirmed session layout and the "Not
  read/unsupported" limitations section.

## Work not done / not claimed

- No adapter layer, session store, report exporter or viewer page was implemented; this
  workstream is a specification and visual reference only.
- No browser rendering check, accessibility audit tool, or Persian translation check was
  run here.
- No backend/API changes; Workstream C only specifies read-only bindings to existing
  files and the preparation datasets.
- Workstream A's priority index and Workstream B/D limitations carry into the UI; see
  the evidence report for the consolidated limits.
