# Evidence-gated skill improvement backlog

Status: **provisional findings from the event-driven screen.** Ten valid outputs were independently scored by a separate OpenCode GPT-6.2 Astra session. Eight of ten traceability scores and six of ten precision scores were below 4; the reviewer repeatedly cited missing source-path/snapshot attribution and unrelated but accurate material. A critical unsupported “not implemented” assertion was also flagged in the economical Spec Kit output. Samples per candidate/tier remain one, and the candidate-by-tier interaction is unreplicated; do not claim statistical significance or generalize to all tasks.

The changes below were made to the **custom candidate only after all generation runs** (they do not affect scored outputs). Keep any future edit tied to a repeated, rubric-linked failure pattern and do not alter approved ground truth or favor a candidate.

| Observed review pattern | Skill change | Guardrail |
|---|---|---|
| Same factual/traceability omission across arms and tiers | **Applied:** cite source path plus immutable revision/snapshot for nontrivial implementation and status claims; keep observations distinct from approved authority | Keep synthetic evidence/expected outcomes unchanged; ensure baseline candidates are not silently rewritten. |
| Repeated unrequested content despite correct facts | **Applied:** explicitly keep edits within requested scope and omit unrelated adjacent facts | Do not discourage required cross-feature links or approved requirements. |
| Economical model repeatedly violates exact JSON contract across arms | Add a format self-check or narrower structured-output prompt in the runner | First verify model-specific malformed output; separate runner-contract remediation from skill effect. |
| A custom-only strength with no critical tradeoff and repeated quality lift | Keep candidate guidance; validate on remaining scenarios before adoption | Require blind scoring, confidence/variability reporting and baseline paired comparison. |
| Unsupported implementation-status claims, ID reassignment, or drift false positives | **Applied after generation:** distinguish absent evidence from verified absence; preserve ID contracts; compare authority/observation scope before declaring drift; keep observations non-normative | These distinctions follow the frozen authority and expected outcomes. Ground truth and rubric were not changed. |

No adjustment to scoring dimensions, weights, candidate definitions, scenarios, fixtures, evidence or ground truth is permitted within this benchmark version. Any later rubric redesign belongs to a new version.
