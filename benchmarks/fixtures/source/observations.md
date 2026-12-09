# Synthetic implementation observations

Snapshot fixture-v1. These observations describe a fictional implementation.

- An owner starts with a Personal pilgrimage. The viewer service currently returns Shared pilgrimages from Public accounts to signed-in viewers. Its Private account path accepts a pending follow request in error.
- Publication work is written to a durable queue table. Both dispatch and publication progress checks occur on scheduled ticks. A failed job can be retried safely.
- The feed deduplicates followed, local public and wider public candidates, in that priority order. It calls visibility checks before return.
- The view handler increments for each authorized intentional non-owner detail open. It handles transport retries using the same open identifier and does not count media or feed requests.
- Profile responses project a display name and an optional photo. The discovery screen has no location shown. No evidence establishes visibility in the released app.
