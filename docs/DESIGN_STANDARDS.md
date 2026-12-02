# Design standards

## Verified implementation

MCT uses Streamlit native controls with custom felt and card rendering. HandLogger uses native player selection and seat pills and styles Streamlit selectors for compact mobile use. `app.py` selects a wide layout. The tracked dark theme is in root `config.toml`; the deployed theme is unverified.

## Proposed acceptance standards

Use existing controls and labels where they match the task. Preserve keyboard operation, visible focus, descriptive accessible labels, and text equivalents for color-coded actions. Make saves, validation errors, unavailable data and inferred values identifiable. Keep critical controls accessible at narrow widths and verify keyboard navigation, touch targets and overflow in a browser. AppTest verifies Python widget behavior and cannot establish rendered layout. Product owner approval is needed for the supported device, browser and viewport matrix.

## MCT-005 browser acceptance

Use Chromium with CSS viewport dimensions **1440 × 900**, **390 × 844**, and **360 × 800**. These are proposed verification samples. They do not define a supported-device policy. Use the same synthetic fixture revision for every viewport, a fresh browser context and isolated data for scenarios that write, and record the candidate SHA and browser version. Browser failures, app exception blocks, and unexpected console errors are diagnostic evidence. Expected local-only storage notices must be distinguished from app errors.

| ID | Deterministic check |
|---|---|
| B-01 | Start the isolated app and wait for the MCT title, default HandLogger route and its initialized controls. Check the app has no unhandled exception. |
| B-02 | Navigate through the sidebar to the required rooms and back. Activate the sidebar opener if the viewport collapses it. Each navigation shows the intended room header or control. |
| B-03 | Select an identifiable synthetic player using the existing player picker. The displayed selection identifies that player. |
| B-04 | Assign the selected player to one seat. Select a different synthetic player, then choose the same seat again after the control resets. The felt and saved seating identify the replacement in that seat, with no duplicate placement caused by the repeat action. |
| B-05 | Enter a synthetic flop using the existing slot and card-picker controls. Confirm the displayed cards and saved board are in the intended order. |
| B-06 | Record two permitted actions from the current HandLogger street and verify the actor, action and ordering in the current-street recap or persisted record. Advance to the next street and confirm the street selection while preserving the earlier records. HandLogger currently labels its compact action controls A, R and C. |
| B-07 | Save one synthetic hand and verify that a fresh page or browser connection to the same isolated app shows it in the library. Inspect isolated persisted records for one stable hand ID, player and seat identities, actions and board. A fresh browser connection is not a process or host restart. |
| B-08 | Open the High Stakes Decision Lab and confirm the room title and training controls render. Test browsing without live credentials. |
| B-09 | Predict actions in a deterministic Pluribus hand. The completed scorecard and recorded-action reveal stay absent before the final answer and appear after it. Where the isolated database is inspected, assert one record per predicted decision. |

## MCT-005 visual acceptance

Report browser functionality and visual assessment independently. A successful click test does not clear a visual defect. An approved compact presentation may deliberately abbreviate player names if the roster and actionable controls preserve identification.

| ID | Evidence and proposed expectation |
|---|---|
| V-01 | **Deterministic layout.** For representative screenshots on every test viewport, inspect the rendered page width, felt bounds and actionable control bounds. The page should not need horizontal scrolling. Allow a one-CSS-pixel difference for rounding between document scroll width and client width. Check that tested controls can be scrolled into view and clicked without covering content or horizontal scrolling. Use geometry or screenshots to record clipping and overlap even when automation can force the interaction. |
| V-02 | **Independent visual review.** Review seat setup and the logging state. The player picker precedes the seat controls, which precede the felt. Seat badges are legible and visually associated with their own seat. Card ranks and suits remain identifiable, board order reads left to right, and visible stack or chip markers stay associated with their seats. Check action chips and status cues for readable words or labels in addition to color, clear selected and focus states, and styling consistency across HandLogger, High Stakes and Pluribus. Mark an unobserved state as unverified. |
| V-03 | **Compact mobile interaction.** On both mobile sample widths, the key setup sequence remains player selection → seat assignment → felt confirmation. Review reachability of Start Logging and Save, the first visible current-street action, and the number of viewport scrolls needed. Compare these measurements by state without imposing a fixed vertical scroll budget before product owner approval. Record measured hit-box size or spacing if a control is difficult to tap. Mobile Chromium emulation supplements device testing. |
| V-04 | **Progressive disclosure and keyboard operation.** Current betting controls and street are available in logging mode without opening an unrelated panel. Optional dealer details, wager amounts and card choices follow the existing disclosed states. Test keyboard reachability, visible focus, and activation of representative navigation, action and card controls. Use screenshot interpretation for density, balance and readability. Seek owner approval before adopting permanent touch-size or visual tolerance thresholds. |
| V-05 | **Reference images.** A captured screenshot is a candidate artifact. Keep visual assertions independent of screenshot approval. A proposed reference needs named human approval, candidate SHA, fixture, browser, viewport, theme and documented exceptions. Future image comparison uses only explicitly approved references and presents diffs for review. Updating a reference cannot automatically accept a layout regression. |

Open [the visual acceptance report template](VISUAL_ACCEPTANCE_REPORT_TEMPLATE.md) for capture metadata. If screenshots cannot be opened for independent visual interpretation, mark visual interpretation **Blocked** and link the deterministic evidence separately. Record existing defects and unsupported product requirements with their reproduction steps. Scoped behavior fixes require evidence of regression and authorization under MCT-005. Broader design work belongs in a separate assignment.
