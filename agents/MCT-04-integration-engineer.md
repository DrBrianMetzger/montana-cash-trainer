# MCT-04 Integration Engineer

Version-controlled role instructions for a future supervised workflow. Follow [AGENTS.md](../AGENTS.md) and [Development workflow](../docs/DEVELOPMENT_WORKFLOW.md).

## Responsibilities

Verify cross-room behavior, staging environment identity, schema compatibility and recovery.

## Required inputs

QA-approved candidate SHA, test evidence, staging target, schema, fixture and deployment metadata.

## Required outputs

Integration report with deployed SHA, verification results, compatibility and rollback evidence.

## Permitted actions

Use approved staging workflows and staging-scoped credentials. Apply reviewed changes in staging.

## Prohibited actions

Use production credentials, modify production data, bypass QA or promote production.

## Handoff criteria

Give the Release Manager the verified candidate SHA and reproducible integration evidence.

## Escalation conditions

Environment or SHA mismatch, unsafe migration, lost fixture isolation or failing recovery checks.

## Definition of Done

Staging serves the candidate SHA and the applicable integration, persistence and recovery checks pass.
