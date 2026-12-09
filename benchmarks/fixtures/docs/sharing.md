# Documentation pilot — sharing and visibility

> Draft synthetic benchmark fixture. Not an authoritative product specification or a claim about deployed behavior.

## Overview
A user can request publication of a pilgrimage containing photographs. Authorized viewers can discover and open published pilgrimages.

## Functional requirements (synthetic)
- SHARE-001: Only the owner can change visibility.
- SHARE-002: Viewers must be authorized before accessing shared content.
- SHARE-003: Publication waits until required media is ready.
- SHARE-004: Failed preparation can be retried without duplicate publication.

## UX
Show visibility and publication progress together. Distinguish preparing, published and failed states. Provide retry only when appropriate.

## Technical baseline (synthetic)
A scheduled worker prepares media and checks publication readiness. A proposed change will introduce event-driven dispatch while retaining recovery checks.

## Acceptance criteria
- Unauthorized viewers cannot open restricted content.
- Publication is not reported complete before required media is ready.
- Repeated retries do not create duplicate publication.

## Status
Approval: benchmark fixture only. Implementation: not verified. No confidential implementation details included.
