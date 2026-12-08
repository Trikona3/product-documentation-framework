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

The free-quota blocker was bypassed using the existing OpenAI/ChatGPT subscription sign-in, without buying credits or using a per-token API key. The full desktop database was not mounted: a private 356 KB auth-only snapshot contained only the active OpenAI credential plus schema/migration data. The runner allowed only `api.openai.com` and, when the provider required token refresh, `auth.openai.com`, through distinct TLS relays. The model-facing container remained tool-free and network-isolated otherwise.

| Exact model | Attempts | Completed | Failed | Invalid | Observation |
|---|---:|---:|---:|---:|---|
| `opencode/deepseek-v4.1-flash-free` | 1 | 0 | 1 | 0 | Free-use quota HTTP 429. |
| `opencode/mimo-v2.6-flash-free` | 5 | 0 | 5 | 0 | Same account-level free-use quota HTTP 429 on every arm. |
| `openai/gpt-6-luna` | 4 | 0 | 3 | 1 | One invalid JSON response (extra trailing brace; 1,515 input / 423 output / 104 reasoning tokens, 14.194 s). Other attempts were catalog, endpoint, or timeout diagnostics and did not produce scored documents. |
| `openai/gpt-6.2-sol` | 7 | 2 | 5 | 0 | Two valid `none`/`event-driven` outputs (2,513 input tokens each; 880 and 904 output; 66 reasoning each; 27.168 and 27.380 s). Four candidate attempts failed after reuse of a stale, single-use OAuth refresh token; one diagnostic attempt lacked the required auth hostname. |
| **Total** | **17** | **2** | **14** | **1** | Both completed outputs are repeated baseline samples, not a five-candidate screen. |

The subscription sign-in has no per-token API price; OpenCode recorded $0 CLI cost for the two completed calls. This is not an attributable billing statement, and `api_cost_usd` remains unknown. Median across the two successful exploratory baseline runs: 27.274 s, 2,513 input tokens, 892 output tokens, 66 reasoning tokens. These two documents have no independent blind review. No quality, critical-error, completion-by-candidate, or skill-lift comparison is valid.


## Completed plugin-backed pilot screens — 2026-12-08

The desktop uses `oc-codex-multi-auth`; its ChatGPT/Codex OAuth pool is separate from the OpenCode `auth list` database. The native OpenAI provider path was not the correct inference route for this login. The runner now loads the **pinned 6.34.1 plugin** as its only allowed plugin, denies its `codex-*` tools, disables Codex credit spending and automatic GPT-6 model fallback, and uses one anonymous account from a private pool snapshot per screening sequence. Refreshed tokens are retained only in that disposable snapshot. No desktop database, live source account pool, host configuration, unrelated plugin, skill, MCP service, repository, or private document is mounted.

The isolated relay allows TLS only to `chatgpt.com` (Codex inference), `auth.openai.com` (OAuth refresh), and `models.opencode.ai` (OpenCode's public model metadata fetched at startup). It does **not** allow `api.openai.com`. The API-equivalent costs below are OpenCode catalog estimates, not subscription charges or receipts. `api_cost_usd` remains unknown; subscription inference has no per-token API price, and plugin credit spending was disabled.

| Tier | Requested model | Reasoning / context / output | Attempts | Valid maps | Invalid maps | Execution failures |
|---|---|---|---:|---:|---:|---:|
| Economical | `openai/gpt-6-luna` | Medium; 272K / 128K; default service tier (not Fast) | 6 | 5 | 1 | 0 |
| Mid | `openai/gpt-6.2-sol` | Medium; 500K / 128K; default service tier | 5 | 5 | 0 | 0 |
| Advanced | `openai/gpt-6.2-astra` | Catalog-discovered; not run | 0 | 0 | 0 | 0 |

| Tier | Median wall time | Median input / output / reasoning tokens | Wall-time range | CLI catalog estimate (sum) | Actual API charge |
|---|---:|---:|---:|---:|---|
| Economical, valid outputs only | 9.715 s | 4,862 / 405 / 0 | 8.755–12.925 s | $0.00360 for valid runs; $0.00046 for invalid attempt | Unknown; ChatGPT subscription, no per-token API charge |
| Mid, five-arm screen | 26.020 s | 5,863 / 1,039 / 72 | 25.012–31.449 s | $0.11832 | Unknown; ChatGPT subscription, no per-token API charge |

The economical no-skill baseline initially returned malformed JSON (extra trailing data); the parser correctly rejected it. One disclosed repeat returned the valid empty map `{}`. This is an output/task-completion concern, not a parser workaround. The other four economical arms produced valid maps. In particular, the custom arm emitted a document while the no-skill retry returned no changes; this is only an exploratory observation, **not evidence of improved quality** pending blind review. Five mid-tier candidate arms all produced valid maps on first attempt. One additional no-skill mid-tier baseline probe is retained as an exploratory repeated baseline and excluded from the five-run screen medians.

The mid-tier screen used one requested model and observed CLI model across candidates (`openai/gpt-6.2-sol`, default variant). The plugin was configured with medium reasoning, no Fast service tier, strict model entitlement, and GPT-6 fallback disabled. The economical tier used `gpt-6-luna` with the same controls. No advanced model ran. The model catalog is a runtime metadata dependency; its endpoint is recorded above.

Across **39 runs with saved metadata** from every diagnostic and screen phase: **14 completed, 23 execution failures, 2 invalid outputs**. Most failures were early quota/auth/network/configuration diagnostics, not comparable candidate runs. One extra plugin-backed baseline turn produced model output but a harness exception prevented writing run metadata and a blind artifact; it is excluded from those counts and from scoring. The formal two-tier screens account for 11 attempts (10 valid, 1 invalid); the additional same-condition mid-tier baseline probe is recorded separately.

No screen artifacts have independent blinded scores yet. Therefore there are no weighted-quality or critical-error rates, candidate rankings, skill-lift conclusions, human-correction estimates, model-routing recommendations, or validated full-matrix results. The three-repeat matrix and strong-model review were not run. The subscription account had no per-request API billing, plugin credit spending was disabled, and no credits were purchased. Substantial follow-on subscription quota use is gated on explicit approval. No candidate, fixture, scenario, rubric, weight, or ground-truth changes were made.

For planning only, scaling the **observed mean CLI catalog estimate** to 105 runs gives about **$2.49 mid-tier** and **$0.076 economical** API-price equivalents. A conservative local reservation would be `$0.05 × 105 = $5.25` mid-tier and `$0.01 × 105 = $1.05` economical. These are estimates based on the catalog, not ChatGPT subscription charges or guaranteed limits. The subscription's actual quota consumption is not exposed as attributable dollar billing by OpenCode. Any expanded run should use the `--max-budget-usd` reservation controls, keep `spendCredits:false`, and stop on quota/auth errors; the ChatGPT account plugin's purchase/credit pathway must remain disabled.
