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
