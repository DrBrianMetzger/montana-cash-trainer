# MCT-005 supervised execution

The lead architect coordinated the five independent roles, maintained the exact-head CI jobs, and held authority to publish to the development branch and update the existing draft PR. The execution used local temporary storage and synthetic records.

| Role | Assignment and handoff |
|---|---|
| Product Architect | Defined B-01 through B-09 and V-01 through V-05, the viewport matrix, and the reference approval rule before implementation. Handed the criteria to Engineering and QA. |
| Software Engineer | Implemented the isolated browser harness, Playwright acceptance paths, and visual evidence reporting. Handed the harness to QA with the local reproduction command. |
| QA Engineer | Reproduced the exact starting baseline and captured hydrated baseline screenshots independently. Verified browser behavior and visually reviewed the candidate against Product's criteria. |
| Integration Engineer | Implemented the isolated staging entry point, local fixtures and startup guards and prepared the staging-only schema. Verified integration with the existing regression and browser flows. |
| Release Manager | Documented external approvals and provisioning, recovery and rollback, and the persistent orchestration plan. Reviewed exact-head CI and release readiness. |

The supervised loop allows a maximum of three repair attempts per defect. External staging authorization and production promotion are separate gates.

## Isolation and migration evidence

The starting suite passed 182 tests. Local staging initialization created the four expected SQLite files in a new directory using synthetic records. An invalid candidate SHA failed the preparation command. Integration's dedicated tests exercise candidate and storage boundaries, local loopback-only networking, and the guarded staging migration command.

The lead architect also ran the migration SQL body in an isolated PGlite PostgreSQL instance with synthetic role and project values substituted for psql variables. The equal-project guard rejected the migration before table creation. The approved synthetic case enabled RLS and denied anonymous read, authenticated write and service-role delete. A version-qualified update succeeded once, a stale update touched zero rows, and repeat migration was rejected. This exercises the SQL body. Verification of real psql/TLS, hosted grants and the provider's project access remains pending.

## Defect handoff and repair

**QA-005-01 · stale seat pill.** Independent QA reproduced this on exact baseline `996996d` at 1440 × 900. After assigning and replacing synthetic players, the last seat pill remained checked after the rerun. Clicking **Start Logging** could record a redundant assignment and leave the room in setup. Manually clearing the pill before proceeding opened the logger. QA handed the reproducible defect to Engineering for a scoped widget-state repair. The logging workflow and existing visual presentation remained the acceptance target.

During harness implementation, Engineering also corrected selectors and synchronization after observing that adding a player does not necessarily select it, the synthetic Pluribus hand has two decisions, and the same score percentage can appear in multiple UI elements. These were test implementation findings rather than application defects.

**Attempt 1.** Engineering retained the existing seat widget key and explicitly wrote an empty value before rendering the rerun. Independent desktop QA verified that the pill reset after each of three assignments, the same seat could be reassigned, and Start Logging opened on the first click with the expected audit rows. The mobile and desktop browser suite exercises the same repeat-assignment path.

## Independent checks

Integration passed all 196 repository tests and compiled 113 Python sources with the environment scrubbed and the network blocked. QA passed the same 196 tests plus eight independent recovery probes, including fake snapshot reopening, stable IDs, duplicate and stale-write rejection, and backup rollback. QA performed actual screenshot interpretation at each proposed viewport and recorded rendering and access findings in [Visual QA](MCT-005_VISUAL_QA.md). The screenshot criteria do not approve reference images automatically.

See [exact-head draft PR checks](https://github.com/DrBrianMetzger/montana-cash-trainer/pull/1/checks) for the final browser and repository results and downloads.

**QA-005-02 · obscured staging identity.** Visual QA found the initial candidate's stage banner behind the fixed Streamlit toolbar at y≈25 CSS px, while the toolbar extended to y=60. The desktop text was fully obscured and the mobile versions were clipped. A DOM visibility predicate alone had passed. QA handed Engineering the geometry and screenshots for a staging-only banner placement and rendered-bounds check.

The early browser harness also exposed an intermittent player-creation-to-picker race. Player creation is outside B-03. The final harness selects the same three fictional players from deterministic staging fixture records, with no preassigned seats or hands in the workflow's room.

**QA-005-03 · Pluribus scorecard rerun race.** Exact-head [CI run 46802018235](https://github.com/DrBrianMetzger/montana-cash-trainer/actions/runs/46802018235) passed the repository suite and eight browser cases. In the 390 × 844 Pluribus flow, the rerun transiently exposed two matching Agreement values and Playwright's strict locator failed. The score assertion remains exact. The repair waits for the settled run and a unique Agreement metric before checking its rendered percentage and the two saved identities.

For QA-005-02, attempt one moved the banner below the title. Independent screenshots confirmed the banner was readable but the fixed toolbar then clipped the new first heading. Attempt two added top clearance only in staging and made B-01 check both the title and banner against the toolbar's bounds and hit testing. The focused startup suite passed at all three viewports.
