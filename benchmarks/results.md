# Benchmark execution record

| Check | Observed result |
|---|---|
| Codex CLI | 0.172.0-alpha.2 available. |
| Provider catalog | Returned gpt-6-luna, gpt-6.2-sol and gpt-6.2-astra among the available choices. These are candidate tiers for the experiment. |
| Session startup with managed home | Failed with a read-only filesystem error. |
| Session startup with scratch home | Read-only and workspace-write probes failed before generation because bubblewrap could not create a NETLINK_ROUTE socket. The legacy sandbox probe also failed because this CLI requires bubblewrap for socket isolation. |
| Completed independent model executions | 0. |
| Quality, token and API cost comparison | Pending. No estimates presented as measurements. |

The routing guidance in the architecture is a hypothesis. A host with a functioning Codex read-only sandbox can execute the exact screening commands in [the runbook](README.md).

The harness recorded one pre-generation failure on the baseline event-driven scenario using the discovered economical model ID. Exit code 1 after 4.989 seconds, with zero tool calls and no usage record. This measures startup failure only.

## OpenCode V2 screening — 2026-12-07

**0 completed, 1 execution failure, 0 invalid outputs, 0 independently reviewed.** OpenCode 2.4.5 reached the provider from the disposable Docker environment. The first `event-driven` request (`none`, repetition 1) returned HTTP 429 `provider.free-limit` before generation. The advertised retry delay was about 16 h 42 min, so screening stopped at the first failure. Exit code was `1`; wall time was **1.324 s**; the stream reported no tool calls, no completed step, no observed model and no usage. No real blind artifact was produced. This duration measures the failed attempt only.

| Tier | Catalog entry | Reasoning and context | Billing and execution |
|---|---|---|---|
| Economical | `opencode/deepseek-v4.1-flash-free` | Reasoning capable; default requested (no explicit variant); 200,000 context / 32,000 output tokens in the catalog | Published free tier. Provider rejected the request on quota; no attributable billing record. |
| Mid-tier, prospective | `openai/gpt-6.2-sol` | Reasoning capable; no variant selected. Catalog: 1,050,000 context / 128,000 output; [OpenCode documents](https://opencode.ai/docs/providers#context-limits) a 500,000 input cap under ChatGPT sign-in. | The desktop listed stored OpenAI accounts, but no benchmark-only API credential was available. No request made. |
| Advanced, prospective | `openai/gpt-6.2-astra` | Reasoning capable; no variant selected. Same catalog limits and documented ChatGPT input cap as Sol. | Catalog discovery only. No request made. |

The desktop CLI was 2.4.5 and the WSL-installed CLI was 2.3.2; the container used the official Linux 2.4.5 binary (SHA-256 `2447043d446e3de367d76f2b9b46983d317c53ec058e020178b13ec096c02181`). Upstream HEADs matched all three runbook pins and `git fsck --no-dangling` passed. The runner snapshotted the fixtures and ground truth before the request. The frozen `expected.md` SHA-256 for this checkout was `fefd68348ec2fd9db0db95d6ebb47d630cb7475433b7bccd4802365416e5cbe8` (checkout line endings affect the byte hash).

Six harness tests passed, including five candidate executions of the real OpenCode CLI against a deterministic **local inference fixture**. That fixture verified the exact user prompt and pack received by the CLI, absence of registered tools, JSON parsing, token extraction, CLI-observed model/variant and randomized blind artifacts. Fixture outputs and usage are test data; they are excluded from benchmark counts. The fixture documentation validator also passed. No host checkout or desktop profile was mounted into the generation containers.

There is no scored sample, cost estimate from observed usage, baseline effect, or independent document verdict. The matrix did not run and no credits were purchased. Model routing for feature creation, requirement updates, cross-feature references, conflicts, drift, architecture and independent review remains unvalidated. No skill changes were supported by this attempt. Resume screening when eligible free inference or a benchmark-only credential is available, and set an approved provider budget before expanding to paid runs.

## Follow-up live inference attempts — 2026-12-07

This is an interim native-provider diagnostic snapshot, superseded by the pinned-plugin screens below.

The free-quota blocker was first bypassed using an existing OpenAI/ChatGPT subscription sign-in, without buying credits or using a per-token API key. The full desktop database was not mounted: a private auth-only snapshot contained only one active OpenAI credential plus schema/migration data. That native-provider route was later found to be incompatible with this user's ChatGPT/Codex multi-auth pool, and is superseded by the pinned plugin runs below.

| Exact model | Attempts | Completed | Failed | Invalid | Observation |
|---|---:|---:|---:|---:|---|
| `opencode/deepseek-v4.1-flash-free` | 1 | 0 | 1 | 0 | Free-use quota HTTP 429. |
| `opencode/mimo-v2.6-flash-free` | 5 | 0 | 5 | 0 | Same account-level free-use quota HTTP 429 on every arm. |
| `openai/gpt-6-luna` | 4 | 0 | 3 | 1 | One invalid JSON response (extra trailing brace; 1,515 input / 423 output / 104 reasoning tokens, 14.194 s). Other attempts were catalog, endpoint or timeout diagnostics. |
| `openai/gpt-6.2-sol` | 7 | 2 | 5 | 0 | Two valid `none`/`event-driven` outputs (2,513 input tokens each; 880 and 904 output; 66 reasoning each; 27.168 and 27.380 s). Other arms failed from stale refresh auth, unavailable native provider, or endpoint setup. |
| **Total** | **17** | **2** | **14** | **1** | Both completed outputs are repeated baseline samples, not a five-candidate screen. |

The subscription sign-in has no per-token API price; OpenCode recorded a $0 CLI estimate for these two calls. This is not an attributable billing statement, and `api_cost_usd` remains unknown. These two documents were not independently reviewed and are superseded by the plugin-backed screens below.


## Completed plugin-backed pilot screens — 2026-12-08

The desktop uses `oc-codex-multi-auth`; its ChatGPT/Codex OAuth pool is separate from the OpenCode `auth list` database. The native OpenAI provider path was not the correct inference route for this login. The runner now loads the **pinned 6.34.1 plugin** as its only allowed plugin, denies its `codex-*` tools, disables Codex credit spending and automatic GPT-6 model fallback, and uses one anonymous account from a private pool snapshot per screening sequence. Refreshed tokens are retained only in that disposable snapshot. No desktop database, live source account pool, host configuration, unrelated plugin, skill, MCP service, repository, or private document is mounted.

The isolated relay allows TLS only to `chatgpt.com` (Codex inference), `auth.openai.com` (OAuth refresh), and `models.opencode.ai` (OpenCode's public model metadata fetched at startup). It does **not** allow `api.openai.com`. The API-equivalent costs below are OpenCode catalog estimates, not subscription charges or receipts. `api_cost_usd` remains unknown; subscription inference has no per-token API price, and plugin credit spending was disabled.

| Tier | Exact provider/model | Reasoning; context / output; service tier | Catalog rate per 1M input/output | Attempts | Valid maps | Invalid maps | Execution failures |
|---|---|---|---:|---:|---:|---:|---:|
| Economical | `openai/gpt-6-luna` | Medium; 272K / 128K; default (not Fast) | $0.10 / $0.50 | 6 | 5 | 1 | 0 |
| Mid | `openai/gpt-6.2-sol` | Medium; 500K / 128K; default | $2 / $10 | 5 | 5 | 0 | 0 |
| Advanced | `openai/gpt-6.2-astra` | Model default; 272K / 128K; not executed for generation | $8 / $40 | 0 | 0 | 0 | 0 |

These published catalog rates ground the CLI cost estimates only; the plugin routed requests over ChatGPT subscription OAuth, so they are **not actual per-token subscription charges**. Actual attributable API cost is unknown. GPT-6.2 Astra was used only for a small blinded review sample, not generation.

| Tier | Median wall time | Median input / output / reasoning tokens | Wall-time range | CLI catalog estimate (sum) | Actual API charge |
|---|---:|---:|---:|---:|---|
| Economical, valid outputs only | 9.715 s | 4,862 / 405 / 0 | 8.755–12.925 s | $0.00360 for valid runs; $0.00046 for invalid attempt | Unknown; ChatGPT subscription, no per-token API charge |
| Mid, five-arm screen | 26.020 s | 5,863 / 1,039 / 72 | 25.012–31.449 s | $0.11832 | Unknown; ChatGPT subscription, no per-token API charge |

The economical no-skill baseline initially returned malformed JSON (extra trailing data); the parser correctly rejected it. One disclosed repeat returned the valid empty map `{}`. This remains an output/task-completion concern, not a parser workaround. Five mid-tier candidate arms all produced valid maps on first attempt. One additional no-skill mid-tier baseline probe is retained as an exploratory repeated baseline and excluded from the five-run screen medians.

The mid-tier screen used one requested model and observed CLI model across candidates (`openai/gpt-6.2-sol`, default variant). The plugin was configured with medium reasoning, no Fast service tier, strict model entitlement, and GPT-6 fallback disabled. The economical tier used `gpt-6-luna` with the same controls. No advanced model ran. The model catalog is a runtime metadata dependency; its endpoint is recorded above.

The Astra reviewer returned ten valid blinded scorecards (`n=1` per artifact), with no evaluator access to generation metadata. Paired first-screen quality scores / no-skill deltas were: Luna—none 57.5, OpenSpec 86.25 (+28.75), Agent Skills 81.25 (+23.75), custom 95 (+37.5); Spec Kit scored 75 but had a critical unsupported implementation-status claim, so it is a quality-pass failure. Sol—none 97.5, OpenSpec 95 (−2.5), Agent Skills 95 (−2.5), custom 100 (+2.5), Spec Kit 97.5 (0). The single Luna baseline rerun was the reviewed valid empty map; completion over its two attempts was 1/2. Reviewers recorded human correction counts of 0–4 across outputs. Sample size is one per configuration/tier, so rankings are exploratory and have no inferential confidence interval.

For the planned 36-cell follow-up, the event-driven pilot shortlist was **custom** and **OpenSpec**, with `none` as baseline. This selection was provisional and event-driven-screen-specific; it was not revised mid-generation.

Across all generation runs, **83 metadata-bearing attempts: 48 completed, 31 execution failures, 4 invalid outputs**. These include early free-quota, native-provider, auth, endpoint and container-image diagnostics; they are not all comparable arms. One extra plugin-backed model turn produced output before a harness exception prevented its metadata/blind artifact, so it is excluded. The formal event-driven screens comprised 11 attempts (10 valid, 1 invalid); a separate mid-tier baseline probe is also recorded.

The independent Astra blind reviews were completed for the ten first-screen valid outputs. The targeted follow-up covered 36 planned cells across the six remaining scenarios. **27 unique cells produced valid maps, 2 returned invalid JSON, and 7 returned execution failures.** In addition, eight duplicate/retry attempts occurred during setup: a Luna custom/initial retry, six repeated Sol/OpenSpec cells, and one repeated Sol/custom/initial attempt. Seven duplicates produced valid maps. The follow-up therefore has **44 total attempts: 34 completed, 8 failed, 2 invalid**; this is not 44 independent samples. No silent model substitution occurred.

Follow-up failure detail: Luna's custom initial output was malformed and its conflict output was malformed; one initial retry of the custom initial cell produced a valid map. On Sol, one no-skill incremental cell failed before inference when the Docker tag was rebuilt during an active matrix. Custom Sol attempts then hit account quota/auth limits; all six unique custom/Sol cells failed, with one duplicate initial attempt. The two pool accounts were rate-limited; remaining quota-constrained cells were not retried. Sol's custom treatment therefore has no quality score beyond the event-driven pilot. One account was used for the Luna tier, another for most Sol cells; the account difference and repeated OpenSpec rows are disclosed comparison deviations. Across the **37 primary blind scorecards**, the Astra/Sol reviewer files report a median of **1 human correction** required (mean 1.62, range 0–6). This is a reviewer estimate, not measured human editing time.

The 28 unique follow-up blind outputs were scored in separate clean sessions without generation metadata. Astra (`openai/gpt-6.2-astra`, 272K / 128K, model-default medium reasoning; catalog rate $8 / $40 per 1M input/output) reviewed 25; three remaining artifacts were reviewed with Sol after Astra quota, with no silent model fallback. Three Luna scorecards duplicate those Sol reviews and are excluded from primary scoring. Two free OpenCode reviewer probes (`opencode/nemotron-3.5-lightning-free`, `opencode/flint-40b-free`) were rejected by HTTP 429; no scores were recorded. Across reviewer attempts, 36 Astra, 13 Sol and 3 Luna sessions completed, 4 sessions failed and 1 produced invalid review JSON; this includes duplicate sessions and diagnostics. Astra's CLI catalog estimate for completed review sessions is approximately $1.55; this is not an actual subscription charge. Reviewers flagged four follow-up and one pilot critical finding: false drift on approved Shared Public behavior; invented profile UX/requirements; reassignment of SHARE-004's retry contract; and an unsupported nonimplementation claim. Per rubric these runs are quality-pass failures regardless of numeric score. Human confirmation of critical findings remains pending. First-screen and follow-up scorecards are in private ignored run directories; no credentials or raw telemetry are committed.

Primary strict-cell follow-up quality on valid outputs (one score per artifact): Luna `none` mean 83.3 (n=6), `custom` 90.9 (n=4), `OpenSpec` 95.6 (n=6, with two critical failures excluded from passing scores); Sol `none` 97.5 (n=4 passing outputs; one critical output and one infrastructure failure), `OpenSpec` 97.7 (n=6), `custom` not scored. One Luna retry output and six repeated Sol/OpenSpec outputs are excluded from this primary per-cell comparison. Samples are n=1 per cell and are exploratory.

Provisional routing implications (not a validated general policy):

| Documentation task | Pilot signal | Cautious recommendation |
|---|---|---|
| Straightforward initial feature documentation | Luna `none` scored 51.25; Luna custom initial retry scored 71.25 but had a critical unsupported-status finding and six human corrections. Sol `none` scored 85 with one critical. | Neither is ready for unattended publishing. Prefer Luna only with strict review/validation; the skill alone did not ensure safe initial docs. |
| Updating an approved requirement | Luna custom 100, `none` 97.5, OpenSpec 97.5; one sample each. Sol OpenSpec 95; baseline attempt failed for infrastructure. | Economical Luna with guidance is a plausible draft route, but verify the changed ID, source citation and scope. |
| Cross-feature workflow references | Luna: `none` 66.25, custom 67.5, OpenSpec 87.5. Sol: `none` 97.5, OpenSpec 85. | Sol baseline performed best in this single sample; Luna/OpenSpec needs extra completeness checks. |
| Detecting conflicts / preserving unapproved rules | Luna `none` and OpenSpec both 97.5; Sol `none` 92.5 and OpenSpec 91.25. | Economical Luna appears adequate in this fixture; critical/authority checks still required. |
| Auditing implementation drift | Sol `none` and OpenSpec both 100; Luna custom 96.25, `none` 87.5, while Luna OpenSpec produced a critical false drift. | Prefer Sol with a separate evidence comparison. Do not route drift audits to OpenSpec on this one-trial evidence. |
| Architecture decisions / contradictory requirements | Event-driven pilot: Sol `none` 97.5; Luna custom 95; Sol custom 100. Sol custom had no valid cross-scenario follow-up due quota. | Sol is a cautious architecture-draft route; owner approval and independent review remain required. |
| Independent documentation review | Astra completed a small set, then hit quota; Sol/Luna scored the last three; free models were also quota-blocked. | Use a clean separate session with the strongest available model, then human-confirm critical findings. No free reviewer was proven usable in this environment. |

These are scenario-specific observations with n=1 per cell, multiple quota/setup deviations, and reviewer-model switching. They are not statistically stable model rankings. They do not establish that the custom skill reduces strong-model demand across all products or documentation work.

The first-screen CLI catalog sums were $0.00360 Luna and $0.11832 Sol. Follow-up primary valid-output CLI estimates were about $0.00922 Luna and $0.20515 Sol; duplicate and failed attempts add further catalog estimates. All are model catalog estimates, **not actual subscription charges**. `api_cost_usd` is unknown, plugin spending of credits was disabled, and no credits were bought. The full 105-per-tier matrix and advanced generation benchmark were not run.

After generation completed, Product Documentation Skill v1 was refined based on repeated reviewer findings: cite source path/revision for changed status claims, distinguish “not verified” from verified absence, keep edits within scope, preserve stable ID contracts, and compare behavior scopes before calling drift. See [the evidence-gated improvement note](skill-improvements.md). These changes did not affect any scored generation output. The limited sample does not establish statistical confidence or validate broad model-routing policy.
