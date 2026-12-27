# The rule for the 100-task test

Translated from my notes. I committed it to a private repository at 22:41 on 26 December 2026 (commit `deef76a`); the first run started at 23:01. Nobody outside can check that time, so treat it as my word.

- **Question:** does the 22% saving on ten Django bugs show up in other projects?
- **Tasks:** from SWE-bench, 20 each from sphinx, pytest, pylint and xarray, and 20 from seaborn and flask together. Random order (`random.Random(20261227)`), the first tasks whose tests pass with the real fix on this machine. requests is left out because its tests need an outside server.
- **Setups:** `builder` (Haiku makes the change, Sonnet reviews it), `slimskills` (HalfToken) and `style` (the answer style of `builder` without the subagent). One run per task, Claude Code 2.1.358, Sonnet 5.6, 60 minutes per session, subagent effort `medium`.
- **Main measure:** the geometric mean of the cost ratio per task, `builder` / `slimskills`, with a 95% bootstrap interval.
- **Decision:** whole interval below zero, "it saves money"; above zero, "it costs more"; zero inside, "no difference shown". If −22% is outside the interval, "the gain on ten bugs did not generalize".
- **Side measures:** arithmetic mean, total spend, solved tasks, result per project, the result together with the earlier 73 tasks, and `builder` / `style`.
- **Missing runs:** quota and network failures are run again. A session that hits 60 minutes leaves the cost comparison and is counted. The result is published whatever it is.

## Changes, all made before looking at costs

- **26 December, 23:32:** the first attempt was stopped after 125 sessions and none of it counts. With 30 sessions at once the load reached 130 on 12 cores, commands timed out in 29 sessions and some hidden tests were cut off. All 100 tasks started again in all three setups, with at most 12 sessions at once. Measure and decision stayed the same.
- **27 December, 01:07:** in 7 of the 300 finished sessions a command ran longer than 120 seconds. Repeated on an idle machine, 6 were slow because of the command itself, so they count. Only pylint-6903 was slow because of the load; it was run again in all three setups, and those runs replace the first ones ([swe-more-rerun.ndjson](../swe-more-rerun.ndjson)).

## Recompute

```bash
python3 bench/swe/compare.py builder slimskills bench/swe-more.ndjson bench/swe-more-rerun.ndjson
uv run --with matplotlib bench/article/figures.py
```

The first prints the main measure, the second draws the figures and prints every other number in the article. [swe-more-models.ndjson](../swe-more-models.ndjson) holds the cost and tokens of each model per run, read from the session records with [models.py](../swe/models.py).
