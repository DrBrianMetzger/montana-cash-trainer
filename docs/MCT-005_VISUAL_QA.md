# MCT-005 visual QA evidence

Independent QA used the isolated loopback Streamlit app with the repository's synthetic fixtures and Chromium mobile emulation. The Playwright artifact `visual-results.json` records each of B-01 through B-09 at every viewport with the candidate SHA, expected and actual outcomes, diagnostic details, screenshot name, and reproduction command. The candidate identity is also visible in the staging banner. The reports and screenshots are evidence rather than approved visual reference images.

## Layout and accessibility

| Criterion | Viewports | Result | Independent observation and reproduction |
|---|---|---|---|
| V-01 | 1440 × 900, 390 × 844, 360 × 800 | Horizontal geometry passed, clipping observed | The root and main scroll widths matched their client widths in HandLogger, High Stakes, and Pluribus. With HandLogger open, compare the player picker, seat radios, and felt bounds. The existing room heading and some labels partly overlap the next compact control. |
| V-02 | 1440 × 900, 390 × 844, 360 × 800 | Partial | Player picker, seat pills, and felt appear in that order. Visible positions, cards, and stack labels are associated with their seats. Board slots are horizontal on desktop and stack vertically on both mobile samples. Card order remains correct, but the proposed left-to-right presentation fails on mobile. |
| V-03 | 1440 × 900, 390 × 844, 360 × 800 | Reachability passed, mobile density needs review | Seat S8 wraps at 360 px. The HandLogger felt measures 420 × 165, 358 × 150, and 328 × 150 CSS px respectively. Start Logging and Save can be reached by vertical scrolling on mobile. In logging mode, each A/R/C action uses a full-width row on mobile and the measured R control is about 26 px high. No touch or scroll threshold was approved. |
| V-04 | 1440 × 900, 390 × 844, 360 × 800 | Keyboard and disclosure passed, accessible labels need work | In the Zebra fixture, tab to Raise, verify the visible focus ring, and press Enter. Tab from Next street to the first board slot, press Enter, then select rank and suit with Space or Enter. Keyboard sidebar navigation to High Stakes also works. Dealer details remain collapsed. Single-letter A/R/C accessible names do not identify the action or player. |
| V-05 | All | Unapproved | Screenshots are evidence. No human-approved reference is bundled or selected for comparison. |

These layout observations are separate from the automated acceptance results. The same HandLogger heading/control overlap, stacked action buttons and board slots, and partly clipped player labels were reproduced at the previous candidate `996996d`. The browser scenarios exercise current behavior without redesigning those controls. A product owner should approve any follow-up visual or accessibility thresholds after comparing desktop and mobile captures.

## Persistence and deployment boundary

Browser save and reopen tests restart the local Streamlit process while retaining the deliberately isolated data directory. The fake-remote recovery tests exercise stable identities, duplicate prevention, stale-write rejection and restore. A fresh hosted application or fresh deployment with Supabase remains a separate verification after external staging provisioning.

## Defect and repair record

**QA-005-01, seat assignment reset.** On the previous candidate, select a synthetic player and assign S1, repeat S1 with another player, then assign S2. After the settled rerun, the native radio still reports `aria-checked=true`. Clicking Start Logging while it remains checked keeps setup open and adds a redundant seat audit row. Manually deselecting the pill lets Start Logging proceed. QA reproduced this at 1440 × 900 on both the previous candidate and the initial staging implementation. Engineering set the widget value explicitly before rerendering. On repair attempt one, QA repeated the desktop sequence. Each pill cleared, same-seat replacement still worked, and the first Start Logging click entered logging without adding an audit row.

**QA-005-02, staging banner covered on startup.** On initial candidate `980c9b8`, open HandLogger at the top of the main panel. The stage identification text began at y=24.8 CSS px, inside the fixed toolbar's 0–60 px bounds. The desktop banner was entirely covered, and both mobile viewports clipped its first lines. Playwright's visibility assertion still passed because the element was rendered. High Stakes showed the banner because it does not use the compact HandLogger top padding. The issue was handed to Engineering for a staging-only placement correction and an actual viewport geometry check.

## Screenshot inspection

QA opened actual desktop and mobile screenshots of HandLogger setup, current betting actions, keyboard focus, the board picker, High Stakes, and Pluribus. The inspected Chromium browser identified itself as `156.0.8078.79`. For reproducible capture, see [MCT browser QA](BROWSER_QA.md). On mobile, scroll the felt or board controls into view before capture. Streamlit scrolls inside its main panel, and capturing immediately after the room heading appears can include unfinished widget placeholders.
