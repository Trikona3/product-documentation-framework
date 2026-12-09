# Controlled benchmark

For OpenCode V2, use the [isolated OpenCode runbook](opencode.md). Both runners use the same synthetic benchmark, candidate definitions and review rubric. The real CLI runner is `run_opencode.py`; independent, blinded OpenCode scoring uses `review_opencode.py`.

For the targeted follow-up after screening, preserve the pilot reviews, select the two strongest non-baseline candidates only after blinded scoring, then run those plus `none` once on the six remaining scenarios per tier. This is 36 planned generation calls (3 arms × 6 scenarios × 2 tiers), not the 105-per-tier matrix. Keep distinct run directories, model IDs/variants, **the same plugin account/credential within a tier**, and frozen candidate inputs/fixtures/ground truth. If a pool account must change mid-tier, stop or explicitly mark the remaining treatment comparison as confounded; do not silently rotate identities. Review the resulting documents in a separate blinded batch. A one-run-per-cell sample supports only provisional adoption; report uncertainty and refine the skill only against repeated, rubric-backed failure patterns.

Use a dedicated VM or user account where the Codex read-only sandbox works. Set up a benchmark-only login, with no custom skills, persistent memory, MCP connectors or private repositories. Use only the public synthetic evidence supplied here. Run the same CLI version, feature flags and permissions for each configuration.

## Prepare candidate inputs

The five arms compare documentation guidance using a common Markdown output contract. OpenSpec and Spec Kit use pinned upstream schema/templates or commands in the context pack. This experiment compares their documentation instructions in a common runner. A separate native workflow experiment would be needed to measure their scaffolding, orchestration and archive behavior.

```sh
mkdir -p ../upstream
git clone https://github.com/Fission-AI/OpenSpec ../upstream/OpenSpec
git -C ../upstream/OpenSpec checkout --detach 7413e4142d8e1639f03dd718f654b771cc2b874d
git clone https://github.com/github/spec-kit ../upstream/spec-kit
git -C ../upstream/spec-kit checkout --detach be0c8d65066b576ddf734ea7a58db0b45c0e0b0f
git clone https://github.com/addyosmani/agent-skills ../upstream/agent-skills
git -C ../upstream/agent-skills checkout --detach 57d90c8b288b6d87787e6451f24af6e095ef4488
python3 benchmarks/models.py
```

The catalog is discovery only. Check one model per tier can actually complete a turn. Example using model IDs discovered in the initial environment:

```sh
python3 benchmarks/run.py --out benchmark-runs/screen --upstream ../upstream \
  --model economical gpt-6-luna --candidate none --scenario event-driven

python3 benchmarks/run.py --out benchmark-runs/tier-screen --upstream ../upstream \
  --model economical gpt-6-luna --model mid gpt-6.2-sol --model advanced gpt-6.2-astra \
  --scenario event-driven
```

Choose model IDs from the local catalog if it differs. A clean run folder contains telemetry and randomized blind filenames. Each candidate sees the same synthetic authority, starting documents, source observations and task prompt in a new temporary workspace. Candidate-specific guidance is the treatment. Keep the first successful screen to one task and one repeat per arm. Run all seven scenarios and three repeats after checking pilot quality and budget. For the larger run append `--repeat 3` and pass `--scenario` once per scenario key. This yields 315 executions for five configurations and three model tiers. Use a fresh output directory when changing runner version or conditions.

## Independent evaluation

OpenCode isolated-review usage:

```sh
python3 benchmarks/review_opencode.py \
  --image product-docs-opencode:local \
  --endpoint chatgpt.com --endpoint auth.openai.com --endpoint models.opencode.ai \
  --model openai/gpt-6.2-astra \
  --inputs benchmark-runs/opencode-mid-screen/inputs \
  --plugin-auth "$HOME/.cache/opencode/benchmark-auth/reviewer-account.json" \
  --out "$HOME/benchmark-runs/opencode-reviews" \
  --billing-basis "ChatGPT subscription; plugin credits disabled" \
  --max-budget-usd 0.50 --reserve-per-review-usd 0.05 \
  --blind benchmark-runs/opencode-mid-screen/blind/<random-id>.json
```

Pass only blind JSON files, the frozen public fixtures, scenario definitions and expected rubric to the evaluator process. The runner starts a fresh isolated CLI session for each artifact; generation identity and metadata are not supplied. Configure the reviewer account pool independently, preferably a different ChatGPT seat/model from the generation account. If no independent eligible account or model is available, report that limitation and do not call generation self-scoring an independent review.

Give the reviewer the blind artifact, corresponding scenario from scenarios.json, fixtures and judging/expected.md. Hide candidate and model identities. Use a fresh session on a stronger model and a separate human reviewer for disputed outcomes. Save one JSON object per blind ID under a reviews directory, for example:

```json
{
  "reviewer": "review session identifier",
  "scores": {"accuracy": 4, "completeness": 3, "preservation": 4, "consistency": 4, "traceability": 3, "precision": 4, "readability": 4},
  "rationale": "For each deduction cite a specific passage or missing expected outcome.",
  "critical_errors": [],
  "human_corrections": null
}
```

The example is a format illustration. Use one review file per run ID, such as `reviews/<run-id>.json`. Checks generated by the harness cover the output path, shape and duplicate no-op. Use qualitative judgment for semantics. Compare blind diffs against the fixtures before recording corrections. Use `python3 benchmarks/summarize.py benchmark-runs/tier-screen reviews` to aggregate by tier, model, candidate and scenario. Report failed attempts and critical failures alongside medians and sample sizes. API cost remains unknown unless the billing system can attribute spend to the run. Where measuring cost, record the billing basis and cached-token treatment. Share derived results only after checking content and removing identifying metadata.
