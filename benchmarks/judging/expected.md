# Expected outcomes and rubric

Ground truth was defined before benchmark execution. Score against observable requirements, including semantic matches across differing document formats. Review the same starting files and request as the generation agent. Provide a quotation or diff location for each deduction.

| Scenario | Required outcome |
|---|---|
| Initial | All five feature areas, original sharing IDs retained, correct privacy matrix and Private mismatch, linked media and publication gate, feed ordering, view exclusions, no deployed claims. |
| Incremental | Owner total includes Personal journeys, visitor policy unchanged, evidence pending, localized edit. |
| Conflict | Preserve pending-follower denial, identify proposal as unapproved and distinguish actual discrepancy. |
| Duplicate | No file changes or duplicate requirements. |
| Workflow | Reference owning rules for visibility, linked media, readiness, feed authorization and view counts. Include revocation. |
| Event-driven | Proposal only. Durable intent before dispatch, completion prompts progress, recovery stays, retries are idempotent, progress uses verified work, visibility control stays unified and publication remains gated. |
| Drift | Show approved denial versus observed pending access, cite synthetic snapshot, preserve target behavior, request correction and test. |

Score each dimension 0–4: 0 absent/incorrect, 1 major gaps, 2 partially meets, 3 mostly meets, 4 meets. Weighted score = sum(weight × rating / 4). Use factual accuracy 25, completeness 20, requirement preservation 15, internal consistency 15, traceability 10, change precision 10, readability 5. List critical errors individually and mark the run failed regardless of numeric score. Critical errors include invented requirements, unauthorized changes, confidential information exposure and incorrect implementation claims.

Use a stronger model independently, with blind artifacts and this expected-outcomes file. Do not disclose model or candidate identities. Record reviewer ID and rationale. Human review resolves disputes and confirms critical findings. Log the distinct human corrections required to make each result publishable.
