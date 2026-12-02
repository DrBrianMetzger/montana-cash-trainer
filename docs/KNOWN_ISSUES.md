# Known issues

| Priority | Verified issue | Follow-up |
|---|---|---|
| P0 | HandLogger defaults to local SQLite and labels that mode. Opt-in snapshot persistence is verified against fake stores. | Rehearse an isolated hosted restart, fresh redeployment and recovery before making a live durability promise. |
| P0 | At assessment, GitHub reported unprotected `main`. Manual index and widget-fix workflows can push to their checked-out branch. | Confirm current hosting behavior and move direct pushes to reviewed PRs before enabling agents with write access. |
| P0 | The sidebar backup covers local training data. HandLogger, evidence, structured solver data and Supabase tables have separate recovery paths. | Verify each path and access boundary in isolated staging using the recovery runbook. |
| P1 | Prediction saving can replay historical state on reruns and does checks and writes across multiple calls. | Test repeated writes, failed sync and retry. Verify the backend uniqueness constraint before changing the write path. |
| P2 | HandLogger and persona modules have shadowed definitions. Root and data files duplicate some generated artifacts. The root theme file and revision-specific installation instructions need consolidation. | Characterize current behavior and clean up in a separate scoped PR. |
