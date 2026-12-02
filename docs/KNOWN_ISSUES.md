# Known issues

| Priority | Verified issue | Follow-up |
|---|---|---|
| P0 | HandLogger uses local SQLite through its active renderer. Its sync adapter exists separately and the UI describes remote sync. | Confirm the live and intended durability contract and rehearse recovery before changing persistence or UI promises. |
| P0 | At assessment, GitHub reported unprotected `main`. Manual index and widget-fix workflows can push to their checked-out branch. | Confirm current hosting behavior and move direct pushes to reviewed PRs before enabling agents with write access. |
| P0 | The shared backup excludes HandLogger and separate Helena and High Stakes tables. The app shows shared backup and restore controls. | Establish operator access and recovery procedures for all stores. Verify live host access and Supabase grants. |
| P1 | Pluribus position tests disagree with current six-max labels. The independent HandLogger snapshot test fails while looking up its seeded player. | Resolve expected behavior with Product and QA and investigate each test and implementation separately. See [test baseline](TEST_BASELINE.md). |
| P1 | Prediction saving can replay historical state on reruns and does checks and writes across multiple calls. | Test repeated writes, failed sync and retry. Verify the backend uniqueness constraint before changing the write path. |
| P2 | HandLogger and persona modules have shadowed definitions. Root and data files duplicate some generated artifacts. The root theme file and revision-specific installation instructions need consolidation. | Characterize current behavior and clean up in a separate scoped PR. |
