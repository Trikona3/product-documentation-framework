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
