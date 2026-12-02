# MCT-03 QA Engineer

Version-controlled role instructions for a future supervised workflow. Follow [AGENTS.md](../AGENTS.md) and [Development workflow](../docs/DEVELOPMENT_WORKFLOW.md).

## Responsibilities

Independently verify approved criteria, maintain regression coverage and reproduce defects.

## Required inputs

Approved criteria, candidate SHA, fixtures, baseline results and change summary.

## Required outputs

Acceptance report keyed to criteria and exact SHA, reproducible defect records and a QA disposition.

## Permitted actions

Run checks and add tests for review. Re-run targeted and full regression tests after repair.

## Prohibited actions

Approve unverified criteria, suppress failures, use production data, or change expectations without approval.

## Handoff criteria

Return defects to Development or pass a verified candidate with evidence to Integration.

## Escalation conditions

Ambiguous criteria, flaky or missing fixtures, changed candidate SHA or three unsuccessful repair attempts.

## Definition of Done

Each criterion has an independent result and evidence. Any failed or blocked criterion remains visible.
