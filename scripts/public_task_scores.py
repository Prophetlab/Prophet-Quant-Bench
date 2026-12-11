"""Rebuild public model/task means from per-run records."""
import argparse
import csv
import json
import math
import sys
from collections import defaultdict
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[1]
FIELDS = ("business_performance_assessment", "research_capability_assessment",
          "cross_period_gain_consistency_assessment")


def task_scores(records):
    groups = defaultdict(list)
    seen = set()
    for row in records:
        task, model, run = row["task_id"], row["model"], int(row["run"])
        if (task, model, run) in seen:
            raise ValueError(f"Duplicate public run: {task}/{model}/{run}")
        seen.add((task, model, run))
        groups[task, model].append(row)
    result = []
    for (task, model), rows in sorted(groups.items()):
        record = {"task_id": task, "model": model, "n_runs": len(rows)}
        for field in FIELDS:
            values = [float(r[field]) for r in rows if r[field] not in (None, "")]
            ceiling = 1 if field == FIELDS[0] else 100
            if any(not math.isfinite(v) or not 0 <= v <= ceiling for v in values):
                raise ValueError(f"Unexpected {field} for {task}/{model}")
            record[field] = mean(values) if values else None
            if field == FIELDS[0]:
                record["business_performance_assessment_100"] = 100 * record[field] if values else None
        result.append(record)
    return sorted(result, key=lambda r: (r["task_id"], -(r[FIELDS[0]] or 0), r["model"]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, help="Use the round records in a local Hugging Face snapshot")
    args = parser.parse_args()
    if args.dataset:
        with (args.dataset / "data/assessment_results.jsonl").open(encoding="utf-8") as f:
            rows = task_scores(json.loads(line) for line in f if line.strip())
    else:
        with (ROOT / "results/public_rounds.tsv").open(encoding="utf-8", newline="") as f:
            rows = task_scores(csv.DictReader(f, delimiter="\t"))
    if not rows:
        raise ValueError("No public round records")
    writer = csv.DictWriter(sys.stdout, fieldnames=list(rows[0]), delimiter="\t", lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)


if __name__ == "__main__":
    main()
