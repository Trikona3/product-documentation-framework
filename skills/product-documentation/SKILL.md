---
name: product-documentation
description: Create, update or audit product documentation using approved decisions and separately verified implementation evidence. Use for feature specs, use cases, UX, acceptance criteria, change proposals and documentation drift.
---

# Product documentation

1. Identify the requested change, authorized write paths and audience. Find the owning product, domain and feature. Use capabilities only for independently meaningful groupings. Read existing related requirements before assigning IDs.
2. Sort sources into approved decisions, proposals and observed evidence. Check decision scope and supersession. Compare authority and observations at the same behavior scope before labeling drift; a non-conflicting observation is not a discrepancy. Ask for resolution when approved sources conflict. Keep the existing baseline while approval is unresolved. Distinguish “no evidence supplied” and “not verified” from an evidence-backed claim that something is absent or unimplemented. Never turn observed implementation details into approved requirements or UX without authority.
3. Read [the documentation format](references/format.md). Reuse stable requirement IDs, including for concurrent or repeated requests. Preserve each existing ID's contract; do not reassign it to different behavior. Give an approved new requirement a new ID, and keep one owner per requirement with links across features.
4. Choose the smallest edit within the requested scope. Do not add adjacent facts merely because they are true. For a proposal, use the change template and leave approved pages intact. For a confirmed discrepancy, record expected and observed behavior in the evidence register. Leave gaps explicit.
5. Review changed claims against their decision and code or test evidence. Cite the source path and immutable revision or snapshot for nontrivial implementation/status claims; label observations as evidence, not authority. Do not infer absence from a missing observation. Omit secrets, account data, private implementation details and raw logs from public outputs. Run the repository validator when available. Summarize touched IDs, unresolved decisions and verification level.

Load [the evidence and drift workflow](references/evidence.md) for implementation audit or change requests. Templates sit in [templates](templates/). Read only the relevant template and features.

## Visual-first requirement

Every substantive reader-facing page must include an informative visual summary near the top. Select the diagram type appropriate to the content, follow [visual documentation guidance](references/visuals.md), and verify diagrams against the same approved decisions and evidence as the text. Update affected visuals with requirement changes. Navigation-only indexes and raw machine-readable artifacts are exempt; record any other exception and reason.
