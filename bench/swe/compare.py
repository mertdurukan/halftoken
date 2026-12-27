#!/usr/bin/env python3
"""Usage: python3 bench/swe/compare.py ARM BASE RUNS.ndjson [MORE.ndjson ...]

Cost of ARM against BASE on the tasks that both finished, first round only: geometric and arithmetic mean of the per-task ratios
with a 95% bootstrap interval over tasks, total spend, and solved tasks; then the same per project.
"""
import json
import math
import random
import statistics
import sys


def table(label, pairs, draws=10_000):
    """`pairs` holds (run of ARM, run of BASE) per task."""
    rng = random.Random(1)
    logs = [math.log(a["cost"] / b["cost"]) for a, b in pairs]
    ratios = [a["cost"] / b["cost"] for a, b in pairs]
    totals = [(a["cost"], b["cost"]) for a, b in pairs]
    measures = {
        "geometric": (logs, lambda x: math.exp(statistics.fmean(x)) - 1),
        "arithmetic": (ratios, lambda x: statistics.fmean(x) - 1),
        "total": (totals, lambda x: sum(a for a, _ in x) / sum(b for _, b in x) - 1),
    }
    cells = []
    for name, (values, measure) in measures.items():
        spread = sorted(measure(rng.choices(values, k=len(values))) for _ in range(draws))
        low, high = spread[int(draws * 0.025)], spread[int(draws * 0.975) - 1]
        cells.append(f"{name} {measure(values):+.1%} ({low:+.1%} to {high:+.1%})")
    solved = [sum(run["passed"] for run in side) for side in zip(*pairs)]
    print(f"{label}: {len(pairs)} tasks; {'; '.join(cells)}; solved {solved[0]} / {solved[1]}")


def main(arm, base, *files):
    runs = [json.loads(line) for file in files for line in open(file, encoding="utf-8") if line.strip()]
    first = {(run["task"], run["arm"]): run for run in runs if run["pair"] == 1}
    pairs = [(run, first[task, base]) for (task, name), run in sorted(first.items()) if name == arm and (task, base) in first]
    tasks = {task for task, name in first if name in (arm, base)}
    print(f"{arm} against {base}; {len(tasks) - len(pairs)} tasks without a partner")
    table("all", pairs)
    for repo in sorted({a["repo"] for a, _ in pairs}):
        table(repo, [pair for pair in pairs if pair[0]["repo"] == repo])


if __name__ == "__main__":
    main(*sys.argv[1:])
