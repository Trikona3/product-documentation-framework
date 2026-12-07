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
    args = parser.parse_args()
    groups = defaultdict(list)
    for path in sorted((args.run_dir / "private").glob("*/metadata.json")):
        run = json.loads(path.read_text())
        review = args.reviews / f"{path.parent.name}.json"
        if run["status"] == "completed" and review.is_file():
            verdict = json.loads(review.read_text())
            scores = verdict["scores"]
            if set(scores) != set(WEIGHTS) or any(type(score) is not int or not 0 <= score <= 4
                                                  for score in scores.values()):
                raise ValueError(f"Invalid scores in {review}")
            run.update(weighted_score=sum(scores[key] * weight / 4 for key, weight in WEIGHTS.items()),
                       critical_failure=bool(verdict["critical_errors"]),
                       human_corrections=verdict.get("human_corrections"))
        key = (run["tier"], run["requested_model"], run["candidate"], run["scenario"])
        groups[key].append(run)

    for key, runs in sorted(groups.items()):
        tier, model, candidate, scenario = key
        reviewed = [run for run in runs if "weighted_score" in run]
        completed = [run for run in runs if run["status"] == "completed"]
        summary = dict(tier=tier, model=model, candidate=candidate, scenario=scenario,
                       attempts=len(runs), completed=len(completed), reviewed=len(reviewed),
                       critical_failures=sum(run["critical_failure"] for run in reviewed))
        for field in ("weighted_score", "wall_seconds", "tool_calls", "human_corrections", "api_cost_usd"):
            values = [run[field] for run in completed if run.get(field) is not None]
            summary[f"median_{field}"] = median(values) if values else None
        for field in ("input_tokens", "cached_input_tokens", "output_tokens"):
            values = [run["usage"][field] for run in completed if field in (run["usage"] or {})]
            summary[f"median_{field}"] = median(values) if values else None
        print(json.dumps(summary))


if __name__ == "__main__":
    main()
