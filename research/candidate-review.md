# Preliminary candidate review

Status: desk research, not executed benchmark. Reviewed 2026-12-06.

| Candidate | Source | License indication | Proposed adaptation |
|---|---|---|---|
| OpenSpec | https://github.com/Fission-AI/OpenSpec | MIT | Separate durable specifications from change packages; reconcile changes after verification |
| Spec Kit | https://github.com/github/spec-kit | MIT | Requirements quality, project principles, planning and consistency checks |
| Agent Skills | https://github.com/addyosmani/agent-skills | MIT | Investigate ADR and drift workflows; reuse only after reviewing exact files |
| Diátaxis | https://diataxis.fr/ | Copyright notice; reuse terms not verified | Apply reader-oriented distinctions to explanatory and instructional content, not product taxonomy |

Repository-level license labels are not a complete file-level license audit. No upstream text or code imported. Pin revisions and inspect exact templates, skills and licenses before reuse.

## Proposed framework decision
Retain product/domain/feature/use-case hierarchy; optional capability level. Separate approved target behavior from verified implementation. Keep change proposals and implementation evidence outside canonical feature text. Use Git review for authoritative changes. Keep platform adapters separate. Avoid installing overlapping full frameworks by default.

## Synthetic benchmark fixtures
1. Approved visibility change, not implemented: update target requirements only; implementation remains pending.
2. Retry architecture change with unchanged user behavior: update technical design and relevant tests, not unrelated functional rules.
3. Repeat identical documentation request: no duplicate requirements or unnecessary edits.
4. Contradictory new suggestion: identify conflict, retain approved rule until explicit approval.
5. Cross-feature publishing workflow: reference stable requirement IDs rather than duplicating authorization rules.
6. Code contradicts approved specification: record drift and evidence; do not silently redefine requirement.

Score each candidate 0 (fails), 1 (manual adaptation), 2 (passes) per fixture. Record exact agent/model, input, output, revision and evidence. Do not assign scores until actual runs. Public repository: synthetic data only.
