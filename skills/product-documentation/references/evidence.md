# Evidence and change review

Record the product environment, immutable revision, inspected entry point, relevant test and whether it was inspected or executed. A source review supports a source-level claim. Runtime verification requires an executed test or observation in the named environment. Record the evidence date when known.

Track each linked requirement as unverified, verified in source, verified in a named environment, or drift. When source changes, compare pinned files or test surfaces at the target revision, recheck affected requirements and update evidence. A changed file is a review signal. For drift record the approved behavior, observed behavior, user impact and owner decision needed. Update the approved rule only with explicit authority.

Maintain a proposal with affected IDs, requested delta, impact across features, migration or rollback if applicable, and tests. Retain rejected or superseded decisions for history. Check duplicate requests and conflicting deltas by ID and behavior, including paraphrased requests. Approve each requested behavior change before updating the canonical page.
