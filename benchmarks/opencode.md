# Run the documentation benchmark with OpenCode V2

The five candidates are documentation context packs. No upstream native workflows run. OpenCode receives the existing task prompt followed by a path-to-content bundle: the same `authority.md`, `docs/` and `source/` files for every candidate, plus that candidate's unchanged guidance. The same JSON change-map contract applies. The bundle avoids granting the model filesystem tools; this is a methodological difference from Codex's workspace reads. Treat cross-runner comparisons accordingly.

## Set up a dedicated Linux Docker host

Use Linux or WSL with a local Docker daemon and Python 3.10+. Use the exact upstream detach commands in the [main runbook](README.md); run `git fsck --no-dangling` in each clone. The runner checks each selected upstream HEAD against the recorded revision and stages tracked bytes with `git archive`. It snapshots the definitions, fixtures, packs and ground truth before executing, and records their digests. Use a clean framework checkout for the custom pack. Put the run directory on a private Linux filesystem outside the repository.

Obtain the Linux OpenCode V2 binary from the [official CLI documentation](https://opencode.ai/docs/). Save its version and SHA-256 and reuse the exact binary and Docker image throughout a comparison. Create a build context containing only that binary (named `opencode`) and the container helper:

```sh
context=$(mktemp -d)
install -m 755 /path/to/verified/opencode "$context/opencode"
sha256sum "$context/opencode"
cp benchmarks/opencode_container.py "$context/"
docker build --tag product-docs-opencode:local --file benchmarks/Opencode.Dockerfile "$context"
OPENCODE_TEST_IMAGE=product-docs-opencode:local OPENCODE_TEST_UPSTREAM=../upstream \
  python3 -m unittest discover -s benchmarks -v
```

Verified for OpenCode 2.4.5: `run --help` lists `--standalone`, `--format json`, `--model provider/model#variant`, `--archived` and `--title`. The runner also uses `session export` to read the model and variant recorded by OpenCode in the disposable session. `opencode --standalone models` and `opencode auth list` report the catalog and stored accounts for the environment in which those commands run. Discover models with benchmark-only credentials; a model listed on the desktop may be unavailable in the isolated container. Check actual inference. Record each model's input/output limits, variant and billing basis before screening.

Each run uses a fresh, non-root container with a read-only image, private temporary home and session database, no host repository/home/service mounts, no added capabilities, and `--network none`. A single read-only socket-directory mount connects the loopback relay to TCP 443 on one operator-selected public hostname. OpenCode handles TLS; the relay does not see prompts or credentials. The allowlist is at hostname/port level; it does not filter HTTPS paths on that host. Select the inference API hostname, not a general-purpose proxy. OpenCode tool, skill, web search and MCP policies deny access; no external plugin or user configuration is copied. Built-in provider integrations remain available. The OS container and network setup are the isolation boundary; `--standalone` and the CLI permissions are additional controls.

Only explicitly forwarded provider API-key environment variables reach the container. Use a benchmark-only key and a provider-side spending cap; the runner does not reuse interactive OAuth credentials or the desktop service. Use a separate invocation for providers on different hostnames. On a timeout the runner removes the named disposable container.

## Screen, then expand

Run all five candidates once for `event-driven` on the economical model before doing the same on a vetted mid-tier model. This example requests a documented free model; region, availability and free quotas still apply. Use a new output directory for each attempt:

```sh
python3 benchmarks/run_opencode.py \
  --image product-docs-opencode:local --endpoint opencode.ai \
  --model economical opencode/deepseek-v4.1-flash-free --scenario event-driven \
  --upstream ../upstream --out "$HOME/benchmark-runs/opencode-economical-screen" \
  --billing-basis "OpenCode free tier; published zero rates" \
  --max-budget-usd 0 --reserve-per-run-usd 0
```

Use `--candidate` or `--scenario` repeatedly to filter; `--repeat`, `--timeout`, and `--keep-going` are optional. Fail-fast is the default. A valid artifact needs a normal completed turn, matching CLI-observed model and explicit variant if selected, no tool calls, and a valid change map. The CLI's observed model is a session record, not an attestation of an opaque provider's backend routing.

Before any paid matrix, estimate spend from successful screening telemetry and documented rates, including cache, retries, and reasoning tokens where billable. Use `--credential-env` for the isolated key and set `--max-budget-usd` and `--reserve-per-run-usd` from the approved budget and a conservative per-run allowance. The runner reserves that allowance before each attempted run, including failures, and stops before exceeding the local reservation limit. This is a launch limit, not an invoice balance; set the hard limit at the provider. OpenCode's `cli_catalog_cost_usd` is a CLI estimate. Leave `api_cost_usd` unknown unless a provider receipt or attributable billing export substantiates it. Keep the receipt private and document the billing basis in the aggregate report.

After successful screening and budget approval, use `--all-scenarios --repeat 3` for 105 runs per tier. Start with economical and mid-tier; use advanced only for comparisons the lower tiers cannot support. No automatic fallback model is configured.

## Independent review and reporting

Provide a clean reviewer only `blind/*.json`, `inputs/fixtures/`, `inputs/scenarios.json`, and `inputs/judging/expected.md`. Copy those into a separate workspace without the surrounding run directory, use a fresh reviewer session with no generation context, and shuffle artifacts before reviewing. Candidate packs, metadata and raw events stay private. Filenames are independently randomized; reviewers return a file per blind ID, using the [existing review schema](README.md#independent-evaluation). Output prose can still suggest its authoring approach.

Use `python3 benchmarks/summarize.py RUN_DIR REVIEWS_DIR` after reviews are locked. It reports medians, sample sizes and ranges, completion and critical-failure rates, preservation and the median quality delta against the same-model, same-scenario no-skill baseline. Critical failures are failed in the quality pass count even when scored. Failed or invalid executions receive no review score. Report uncertainty and distinguish the exploratory screen from the three-repeat matrix. A range describes sample variability; it is not a confidence interval. Include only sanitized aggregates in the PR.
