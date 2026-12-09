"""Combine independent review scores and agent run telemetry."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
from statistics import median

WEIGHTS = dict(accuracy=25, completeness=20, preservation=15, consistency=15,
               traceability=10, precision=10, readability=5)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_dir", type=Path)
    parser.add_argument("reviews", type=Path)
    parser.add_argument("--extra-run-dir", type=Path, action="append", default=[],
                        help="additional unique run directories to aggregate with the first")
    parser.add_argument("--exclude-blind-id", action="append", default=[],
                        help="exclude a disclosed retry or duplicate from the primary analysis")
    args = parser.parse_args()
    groups = defaultdict(list)
    for run_dir in [args.run_dir, *args.extra_run_dir]:
        for path in sorted((run_dir / "private").glob("*/metadata.json")):
            run = json.loads(path.read_text())
            if run.get("blind_id") in args.exclude_blind_id:
                continue
            review = args.reviews / f"{run.get('blind_id', path.parent.name)}.json"
            if run["status"] == "completed" and review.is_file():
                verdict = json.loads(review.read_text())
                scores = verdict["scores"]
                if set(scores) != set(WEIGHTS) or any(type(score) is not int or not 0 <= score <= 4
                                                      for score in scores.values()):
                    raise ValueError(f"Invalid scores in {review}")
                run.update(weighted_score=sum(scores[key] * weight / 4 for key, weight in WEIGHTS.items()),
                           preservation=scores["preservation"],
                           critical_failure=bool(verdict["critical_errors"]),
                           human_corrections=verdict.get("human_corrections"))
            key = (run["tier"], run["requested_model"], run["candidate"], run["scenario"])
            groups[key].append(run)

    for key, runs in sorted(groups.items()):
        tier, model, candidate, scenario = key
        reviewed = [run for run in runs if "weighted_score" in run]
        passed_reviews = [run for run in reviewed if not run["critical_failure"]]
        completed = [run for run in runs if run["status"] == "completed"]
        summary = dict(tier=tier, model=model, candidate=candidate, scenario=scenario,
                       attempts=len(runs), completed=len(completed), reviewed=len(reviewed),
                       failed=sum(run["status"] == "execution_failed" for run in runs),
                       invalid=sum(run["status"] == "invalid_output" for run in runs),
                       completion_rate=len(completed) / len(runs),
                       critical_failures=sum(run["critical_failure"] for run in reviewed),
                       quality_passes=sum(not run["critical_failure"] for run in reviewed))
        summary["critical_error_rate"] = (summary["critical_failures"] / len(reviewed)
                                          if reviewed else None)
        for field in ("weighted_score", "preservation"):
            describe(summary, field, [run[field] for run in passed_reviews if run.get(field) is not None])
        for field in ("wall_seconds", "tool_calls", "human_corrections",
                      "cli_catalog_cost_usd", "api_cost_usd"):
            sample = runs if field == "api_cost_usd" else completed
            describe(summary, field, [run[field] for run in sample if run.get(field) is not None])
        for field in ("input_tokens", "cached_input_tokens", "cache_write_tokens",
                      "output_tokens", "reasoning_tokens"):
            describe(summary, field, [(run.get("usage") or {})[field] for run in completed
                                      if field in (run.get("usage") or {})])
        if candidate != "none":
            baseline = groups.get((tier, model, "none", scenario), [])
            scores = [run["weighted_score"] for run in baseline
                      if "weighted_score" in run and not run["critical_failure"]]
            summary["baseline_reviewed"] = len(scores)
            summary["median_quality_delta_vs_none"] = (
                summary["median_weighted_score"] - median(scores)
                if summary["median_weighted_score"] is not None and scores else None
            )
        print(json.dumps(summary))


def describe(summary, field, values):
    summary[f"n_{field}"] = len(values)
    summary[f"median_{field}"] = median(values) if values else None
    summary[f"range_{field}"] = [min(values), max(values)] if values else None


if __name__ == "__main__":
    main()
