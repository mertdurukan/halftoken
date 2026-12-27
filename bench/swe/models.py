#!/usr/bin/env python3
"""Usage: python3 bench/swe/models.py RAW_FOLDER [MORE_FOLDERS ...] > bench/swe-more-models.ndjson

Cost and tokens per model for each run, read from the session records. A task found in a later folder replaces the earlier runs.
"""
import json
import pathlib
import sys

runs = {}
for folder in sys.argv[1:]:
    for file in sorted(pathlib.Path(folder).glob("*.jsonl")):
        arm, task = file.stem.split("-")[0], next(p for p in (file.stem[i:] for i in range(len(file.stem))) if "__" in p and p.split("__")[0] in {"sphinx-doc", "pytest-dev", "pylint-dev", "pydata", "mwaskom", "pallets"})
        result = [e for e in map(json.loads, file.open(encoding="utf-8")) if e.get("type") == "result"][-1]
        runs[task, arm] = {"task": task, "arm": arm, "models": {
            model: {"cost": round(u["costUSD"], 6), "input": u["inputTokens"], "output": u["outputTokens"], "cacheRead": u["cacheReadInputTokens"], "cacheWrite": u["cacheCreationInputTokens"]}
            for model, u in result["modelUsage"].items()}}
for key in sorted(runs):
    print(json.dumps(runs[key], separators=(",", ":")))
