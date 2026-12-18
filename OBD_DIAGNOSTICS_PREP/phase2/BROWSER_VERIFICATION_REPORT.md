# Browser Verification Report — OBD-II Diagnostics wireframes

Generated: 2026-12-18. Evidence date: 2026-12-18.
Page: `OBD_DIAGNOSTICS_PREP/ux/diagnostic_flow_wireframes.html`
Served through raw.githack from branch `workstream/obd-ai-diagnostics-prep`.

## What was rendered

| Item | Value |
| --- | --- |
| Viewports | phone (440 × 956 points) and desktop (1280 × 800 points) |
| Screens | 7 of 7 (Vehicle, Connect, Live sensors, DTC list, Component map, Fault explanation, Report) |
| Navigation checked | top tab strip (7 tabs), bottom in-session tab bar (Vehicle, Live, Codes, Map, Report) |
| Tested commits | `02acbce` / `51e9139` (phone + desktop captures), `ef2889b` (final bottom-tab and mobile fix) |
| Screenshots captured | phone: 7 + 2 after fixes; desktop: 7 (saved under `/scratchpad/screenshots/`, session artifacts only) |

All seven screens were opened in both viewports by clicking the top tabs. The
DOM reported the active panel and selected tab for each step; no script error
was observed. On desktop the layout is two columns (phone frame + explanatory
caption); on phone it is one column and `document.documentElement.scrollWidth`
equals `window.innerWidth` (440 px) with no horizontal overflow.

## Problems found and fixed

1. **Phone tab strip hid screens 5–7.** The horizontal scrolling tab strip showed
   only four pills with no visible scroll cue, so Component map, Fault explanation
   and Report were hard to discover on a phone. Fixed in the `<= 640 px` media
   query by wrapping the tabs (`flex-wrap: wrap`) and reducing padding/font size.
   Verified at `ef2889b`: all 7 tab buttons are in the DOM, two rows high
   (nav height ~102.8 px), active tab visible, no horizontal overflow.
2. **Phone frame remained sticky on mobile.** The first `@media (max-width: 860px)`
   rule was placed before the base `.phone` rule, so `position: sticky` still won
   at phone width and a frame taller than the viewport could trap its lower
   content. Fixed by moving the mobile override after the base `.phone` rule.
   Verified at `ef2889b`: computed `position: static` at 440 px, so the phone
   frame scrolls normally with the caption below it.
3. **Bottom in-session tab bar looked like navigation but did nothing.** The
   five bottom labels were static spans, while only the top tabs switched
   screens. Fixed by making the bottom items buttons (`role="button"`, keyboard
   Enter/Space) mapped to the same `select()` function. Verified at `ef2889b`:
   clicking bottom “Codes” set `panel-codes` active and top tab “4 · DTC list”
   selected.
4. **Capture-only note (not a page bug):** the first line of the page heading
   appears softly blurred at the very top of the phone screenshots. The DOM
   places `h1` at y = 20 px inside `header.top` (height 146.5 px), so this is the
   mobile browser capture overlay/safe-area effect, not a page CSS defect. The
   heading is readable in the DOM and the second line renders sharply.

## Usability observations (not blocking)

- The top tab strip is keyboard reachable (all buttons are `Tab` stops with
  `aria-selected`), but roving arrow-key navigation for the `tablist` is not
  implemented; recommended in the production UI, not required for this static
  wireframe.
- Labels “Selected by user”, “Protocol: missing evidence”, “Not confirmed” and
  “0 vehicle-verified findings recorded” remain visible on the sample screens;
  the wireframes do not claim a real vehicle read.
- On phone, the frame content scrolls with the page (no inner scroll lock);
  after the sticky fix no content is trapped.
- The bottom tab bar is illustrative navigation inside a session; it now mirrors
  the top tabs. The top tab strip remains the route-level reference.

## Result

No broken navigation remained after the fixes. All seven screens render at phone
and desktop widths, the top and bottom navigation select the expected panel, and
no horizontal overflow or script error was observed. This is a static wireframe
review only: no adapter, backend or production viewer was run.
