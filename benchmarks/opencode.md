# Run the documentation benchmark with OpenCode V2

The five candidates are documentation context packs. No upstream native workflows run. OpenCode receives the existing task prompt followed by a path-to-content bundle: the same `authority.md`, `docs/` and `source/` files for every candidate, plus that candidate's unchanged guidance. The same JSON change-map contract applies. The bundle avoids granting the model filesystem tools; this is a methodological difference from Codex's workspace reads. Treat cross-runner comparisons accordingly.

## Set up a dedicated Linux Docker host

Use Linux or WSL with a local Docker daemon and Python 3.10+. Use the exact upstream detach commands in the [main runbook](README.md); run `git fsck --no-dangling` in each clone. The runner checks each selected upstream HEAD against the recorded revision and stages tracked bytes with `git archive`. It snapshots the definitions, fixtures, packs and ground truth before executing, and records their digests. Use a clean framework checkout for the custom pack. Put the run directory on a private Linux filesystem outside the repository.

Obtain the Linux OpenCode V2 binary from the [official CLI documentation](https://opencode.ai/docs/). Save its version and SHA-256 and reuse the exact binary and Docker image throughout a comparison. The image uses the pinned Node base and npm lockfile to install the ChatGPT OAuth adapter `oc-codex-multi-auth` 6.34.1 (npm tarball SHA-512 `WIqjo9codMn1ZO0W6e3MJgpesnr7bvsIeBdlZBOwrOgZbO5VFu8UPqmu2vPtEmQP1c75Isgc6J0D1dzX84M7UA==`). This is the one necessary provider/auth plugin, not candidate guidance. Its tools are hard-denied, its spending-credits and account auto-update options are disabled, and only the plugin is allowed by the plugin policy. Create a build context containing the CLI binary (named `opencode`), the container helper, and the two checked-in `opencode-plugin-package*.json` files:

```sh
context=$(mktemp -d)
install -m 755 /path/to/verified/opencode "$context/opencode"
sha256sum "$context/opencode"
cp benchmarks/opencode_container.py "$context/"
cp benchmarks/opencode-plugin-package*.json "$context/"
docker build --tag product-docs-opencode:local --file benchmarks/Opencode.Dockerfile "$context"
OPENCODE_TEST_IMAGE=product-docs-opencode:local OPENCODE_TEST_UPSTREAM=../upstream \
  python3 -m unittest discover -s benchmarks -v
```

Verified for OpenCode 2.4.5: `run --help` lists `--standalone`, `--format json`, `--model provider/model#variant`, `--archived` and `--title`. The runner also uses `session export` to read the model and variant recorded by OpenCode in the disposable session. `opencode --standalone models` and `opencode auth list` report the catalog and stored accounts for the environment in which those commands run. Discover models with benchmark-only credentials; a model listed on the desktop may be unavailable in the isolated container. Check actual inference. Record each model's input/output limits, variant and billing basis before screening.

Each run uses a fresh, non-root container with a read-only image, private temporary home and session database, no host repository/home/service mounts, no added capabilities, and `--network none`. Read-only socket-directory mounts connect loopback relays to TCP 443 on the explicitly listed public hostnames. OpenCode handles TLS; the relay does not see prompts or credentials. The allowlist is at hostname/port level; it does not filter HTTPS paths on each host. This OpenCode version also fetches its public model catalog from `models.opencode.ai` at startup; this is model metadata, not inference. For the Codex OAuth adapter, allow only `chatgpt.com`, `models.opencode.ai`, and, if refresh is needed, `auth.openai.com`; do not allow `api.openai.com` or a general-purpose proxy. Tool, skill, web search and MCP policies deny access. Only the exact pinned auth adapter is enabled; its exposed `codex-*` tools are denied. The host's plugin cache, OpenCode database, user config and source account pool are never mounted. The OS container and network setup are the isolation boundary; CLI permission policies are additional controls.

For ChatGPT subscription inference, stage one account from the multi-auth plugin pool. The snapshot is a secret, so store it only in a private temp directory. The helper retains one account (the current active index by default), excludes the other accounts, and never prints tokens, identifiers or email:

```sh
node benchmarks/snapshot_codex_plugin_auth.mjs \
  "$HOME/.opencode/oc-codex-multi-auth-accounts.json" \
  "$HOME/.cache/opencode/benchmark-auth/codex-account.json"
```

To test a specific pool entry without switching the desktop's active account, pass its zero-based index (inspect account ordering locally with the plugin's `list` command; do not publish output containing identifiers):

```sh
node benchmarks/snapshot_codex_plugin_auth.mjs \
  "$HOME/.opencode/oc-codex-multi-auth-accounts.json" \
  "$HOME/.cache/opencode/benchmark-auth/codex-account-2.json" 1
```

When running from WSL, use a trusted Windows temp directory with a restricted ACL and pass its WSL path as `--plugin-auth`. The runner copies it into a private temporary auth directory, mounts only that one-account pool for the matrix, and deletes it when complete; refreshed plugin OAuth state is persisted only in this disposable copy. It never edits the desktop's live account pool. The plugin is configured with credits spending off, no account fallback, strict model entitlement, and GPT-6 automatic model fallback disabled. Confirm the account has quota for the screen. Use a separate invocation for each provider hostname. On a timeout the runner removes the named disposable container.

Example for the pinned ChatGPT/Codex OAuth plugin (allowing its inference and token-refresh hosts only):

```sh
python3 benchmarks/run_opencode.py \
  --image product-docs-opencode:local \
  --endpoint chatgpt.com --endpoint auth.openai.com \
  --model mid openai/gpt-6.2-sol --scenario event-driven \
  --upstream ../upstream --out "$HOME/benchmark-runs/openai-screen" \
  --plugin-auth "$HOME/.cache/opencode/benchmark-auth/codex-account.json" \
  --billing-basis "ChatGPT subscription; no per-token API price" \
  --max-budget-usd 0 --reserve-per-run-usd 0
```

## Screen, then expand

Run all five candidates once for `event-driven` on the economical model before doing the same on a vetted mid-tier model. For the ChatGPT/Codex subscription adapter, use a one-account plugin snapshot:

```sh
python3 benchmarks/run_opencode.py \
  --image product-docs-opencode:local \
  --endpoint chatgpt.com --endpoint auth.openai.com --endpoint models.opencode.ai \
  --model economical openai/gpt-6-luna --scenario event-driven \
  --upstream ../upstream --out "$HOME/benchmark-runs/economical-screen" \
  --plugin-auth "$HOME/.cache/opencode/benchmark-auth/codex-account.json" \
  --billing-basis "ChatGPT subscription; plugin credits disabled; no API per-token billing" \
  --max-budget-usd 0 --reserve-per-run-usd 0 --keep-going
```

For a provider's free tier instead, the generic example below is discovery-only; check quota and successful inference first. Use a new output directory:

```sh
python3 benchmarks/run_opencode.py \
  --image product-docs-opencode:local --endpoint opencode.ai \
  --model economical opencode/deepseek-v4.1-flash-free --scenario event-driven \
  --upstream ../upstream --out "$HOME/benchmark-runs/opencode-economical-screen" \
  --billing-basis "OpenCode free tier; published zero rates" \
  --max-budget-usd 0 --reserve-per-run-usd 0
```

Use `--candidate` or `--scenario` repeatedly to filter; `--repeat`, `--timeout`, and `--keep-going` are optional. Fail-fast is the default. A valid artifact needs a normal completed turn, matching CLI-observed model and explicit variant if selected, no tool calls, and a valid change map. A failure is an attempt, not a reason to silently substitute models. Do not rebuild or retag the Docker image during a matrix: the runner resolves the tag to an immutable image ID at startup, and retagging or pruning during the run can make later cells fail. The CLI's observed model is a session record, not an attestation of opaque-provider backend routing.

Before a substantial matrix, estimate cost from successful screening telemetry and documented rates, including cache, retries and reasoning tokens where billable. With API keys, set a provider-side hard cap and a conservative `--reserve-per-run-usd`/`--max-budget-usd`. The runner reserves each attempt—including failures—before launch. With a subscription adapter, set `spendCredits:false`, leave billing basis explicit, and do not imply catalog estimates are charges; check provider quota and get approval before consuming a substantial amount of subscription quota. `cli_catalog_cost_usd` is an estimate. `api_cost_usd` stays unknown unless an attributable receipt supports it.

After successful screening and budget approval, use `--all-scenarios --repeat 3` for 105 runs per tier. Start with economical and mid-tier; use advanced only for comparisons the lower tiers cannot support. No automatic fallback model is configured.

## Independent review and reporting

Provide a clean reviewer only `blind/*.json`, `inputs/fixtures/`, `inputs/scenarios.json`, and `inputs/judging/expected.md`. Copy those into a separate workspace without the surrounding run directory, use a fresh reviewer session with no generation context, and shuffle artifacts before reviewing. Candidate packs, metadata and raw events stay private. Filenames are independently randomized; reviewers return a file per blind ID, using the [existing review schema](README.md#independent-evaluation). Output prose can still suggest its authoring approach.

Use `python3 benchmarks/summarize.py RUN_DIR REVIEWS_DIR` after reviews are locked. It reports medians, sample sizes and ranges, completion and critical-failure rates, preservation and the median quality delta against the same-model, same-scenario no-skill baseline. Critical failures are failed in the quality pass count even when scored. Failed or invalid executions receive no review score. Report uncertainty and distinguish the exploratory screen from the three-repeat matrix. A range describes sample variability; it is not a confidence interval. Include only sanitized aggregates in the PR.
