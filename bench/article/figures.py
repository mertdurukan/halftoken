"""Draws the article's three figures and prints every number the text uses.

Usage: uv run --with matplotlib bench/article/figures.py [OUTPUT_FOLDER]
"""
import json
import math
import pathlib
import random
import statistics as st
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

BENCH = pathlib.Path(__file__).resolve().parents[1]
OUT = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else pathlib.Path(__file__).parent
BLUE, ORANGE, INK, SOFT, LINE = "#257de0", "#f47230", "#191919", "#666666", "#d9d9d9"
plt.rcParams.update({"font.family": ["Helvetica Neue", "Arial", "DejaVu Sans"], "font.size": 13, "text.color": INK, "axes.edgecolor": LINE,
                     "xtick.color": SOFT, "ytick.color": INK, "axes.spines.top": False, "axes.spines.right": False, "axes.spines.left": False})


def load(*names):
    runs = [json.loads(line) for name in names for line in open(BENCH / name)]
    return {(r["task"], r["pair"], r["arm"]): r for r in runs}


def ratios(runs, arm="builder", base="slimskills"):
    """One cost ratio per task; repeats of a task are averaged on the log scale."""
    tasks = sorted({t for t, _, a in runs if a == arm})
    logs = {t: [math.log(runs[t, p, arm]["cost"] / runs[t, p, base]["cost"]) for p in (1, 2, 3) if (t, p, arm) in runs] for t in tasks}
    return {t: math.exp(st.fmean(v)) for t, v in logs.items()}


def change(values):
    return math.exp(st.fmean(map(math.log, values))) - 1


def interval(values, draws=10_000):
    rng = random.Random(1)
    s = sorted(change(rng.choices(values, k=len(values))) for _ in range(draws))
    return s[int(draws * .025)], s[int(draws * .975) - 1]


def show(label, values):
    low, high = interval(values)
    print(f"{label:<34} n={len(values):<4} {change(values):+.1%} ({low:+.1%} to {high:+.1%})")
    return change(values), low, high


def percent(axis, ticks):
    axis.set_ticks([math.log(1 + t) for t in ticks], [f"{t:+.0%}".replace("-", "−") if t else "0" for t in ticks])
    axis.set_tick_params(length=0)


def finish(fig, name):
    fig.savefig(OUT / name, dpi=200, facecolor="white", bbox_inches="tight", pad_inches=0.25)


ten, first, second = load("screen-agents.ndjson"), load("swe-builder.ndjson"), load("swe-more.ndjson", "swe-more-rerun.ndjson")
r10, r73, r100 = (list(ratios(d).values()) for d in (ten, first, second))
r173 = r73 + r100

# Figure 1: the same comparison on four sets of tasks
rows = [("Ten Django bugs", show("ten bugs", r10)), ("73 other tasks", show("73 tasks", r73)), ("100 more, rule set first", show("100 tasks", r100)), ("All 173", show("173 tasks", r173))]
fig, ax = plt.subplots(figsize=(9, 3.4))
ax.axvline(0, color=SOFT, lw=1)
for y, (label, (mid, low, high)) in enumerate(reversed(rows)):
    color = ORANGE if label.startswith("Ten") else BLUE
    ax.plot([math.log(1 + low), math.log(1 + high)], [y, y], color=color, lw=2, solid_capstyle="round")
    ax.plot(math.log(1 + mid), y, "o", ms=10, color=color, mec="white", mew=2)
    ax.text(math.log(1 + mid), y + .22, f"{mid:+.0%}".replace("-", "−"), ha="center", fontweight="bold", bbox={"fc": "white", "ec": "none", "pad": 1.5})
ax.set_yticks(range(4), [r[0] for r in reversed(rows)]); ax.tick_params(axis="y", length=0)
ax.set_ylim(-.5, 3.7); percent(ax.xaxis, [-.4, -.3, -.2, -.1, 0, .1, .2, .3])
ax.set_xlabel("← cheaper        cost with the small model        more expensive →", color=SOFT, labelpad=10)
finish(fig, "figure-1.png")

# Figure 2: every task
fig, ax = plt.subplots(figsize=(9, 3.6))
rng = random.Random(4)
ax.axvline(0, color=SOFT, lw=1)
for y, values, color, spread in ((1, r10, ORANGE, .0), (0, r173, BLUE, .3)):
    ax.scatter([math.log(v) for v in values], [y + rng.uniform(-spread, spread) for _ in values], s=70, color=color, edgecolor="white", lw=1, alpha=.85, zorder=3)
ax.set_yticks([0, 1], ["173 other tasks", "Ten Django bugs"]); ax.tick_params(axis="y", length=0)
ax.set_ylim(-.5, 1.4); percent(ax.xaxis, [-.7, -.5, -.3, 0, .5, 1, 1.7])
ax.set_xlabel("← cheaper        cost with the small model, one dot per task        more expensive →", color=SOFT, labelpad=10)
finish(fig, "figure-2.png")

# Figure 3: what a test of n tasks can show
fig, ax = plt.subplots(figsize=(9, 3))
rng = random.Random(3)
ax.axvline(math.log(1 + change(r173)), color=SOFT, lw=1.5, ls=(0, (4, 2.7)))
ax.text(math.log(1 + change(r173)), 2.62, f"all 173 tasks: {change(r173):+.0%}", ha="center", color=SOFT, bbox={"fc": "white", "ec": "none", "pad": 3})
for y, n in enumerate((100, 30, 10)):
    s = sorted(change(rng.choices(r173, k=n)) for _ in range(50_000))
    low, high = s[1250], s[48749]
    print(f"random {n} of 173: {low:+.0%} to {high:+.0%}; at or below -22%: {sum(v <= -.22 for v in s) / len(s):.2%}")
    ax.plot([math.log(1 + low), math.log(1 + high)], [y, y], color=BLUE, lw=8, solid_capstyle="round")
    for v, align, gap in ((low, "right", -.015), (high, "left", .015)):
        ax.text(math.log(1 + v) + gap, y, f"{v:+.0%}".replace("-", "−"), ha=align, va="center")
ax.set_yticks(range(3), ["100 tasks", "30 tasks", "10 tasks"]); ax.tick_params(axis="y", length=0)
ax.set_ylim(-.5, 2.9); percent(ax.xaxis, [-.3, -.2, -.1, 0, .1, .2, .3])
ax.set_xlabel("where 95% of the results land", color=SOFT, labelpad=10)
finish(fig, "figure-3.png")

# The rest of the numbers in the text
pairs = [ten[t, p, "builder"]["cost"] / ten[t, p, "slimskills"]["cost"] for t, p, a in ten if a == "builder"]
print(f"ten bugs, plain mean of the 30 pairs {st.fmean(pairs) - 1:+.1%}; cheaper on {sum(v < 1 for v in r10)} of 10 bugs")
print(f"73 tasks, plain mean {st.fmean(r73) - 1:+.1%}; total {sum(first[t, 1, 'builder']['cost'] for t, _, a in first if a == 'builder') / sum(first[t, 1, 'slimskills']['cost'] for t, _, a in first if a == 'builder') - 1:+.1%}")
show("36 Django tasks of the 73", [v for t, v in ratios(first).items() if t.startswith("django")])
show("100: small model / same style", list(ratios(second, "builder", "style").values()))
show("100: style / lean", list(ratios(second, "style").values()))
style = load("screen-style.ndjson")
print(f"ten bugs: style / lean, plain mean {st.fmean(style[t, p, 'style']['cost'] / style[t, p, 'slimskills']['cost'] for t, p, a in style if a == 'style') - 1:+.1%}")
for name, data in (("ten", ten), ("73", first), ("100", second)):
    keys = [(t, p) for t, p, a in data if a == "builder"]
    print(name, "solved", {a: sum(data[t, p, a]["passed"] for t, p in keys) for a in ("builder", "slimskills", "style") if (*keys[0], a) in data},
          "median time ratio", round(st.median(data[t, p, "builder"]["seconds"] / data[t, p, "slimskills"]["seconds"] for t, p in keys), 2),
          "median token ratio", round(st.median(data[t, p, "builder"]["tokens"] / data[t, p, "slimskills"]["tokens"] for t, p in keys), 2))
change100 = ratios(second)
order = sorted(change100, key=lambda t: second[t, 1, "style"]["cost"])
for label, part in (("cheapest third", order[:33]), ("middle", order[33:67]), ("most expensive third", order[67:])):
    show(f"100 by size, {label}", [change100[t] for t in part])
print("extremes over 173", f"{min(r173) - 1:+.0%} {max(r173) - 1:+.0%}", "cheaper on", sum(v < 1 for v in r173))

# Solved tasks and cost per solved task over the 173 tasks
both = [(d[t, 1, "builder"], d[t, 1, "slimskills"]) for d in (first, second) for t, _, a in d if a == "builder"]
lost, won = sum(a["passed"] < b["passed"] for a, b in both), sum(a["passed"] > b["passed"] for a, b in both)
chance = min(1, 2 * sum(math.comb(lost + won, k) for k in range(min(lost, won) + 1)) / 2 ** (lost + won))
print(f"173 solved {sum(a['passed'] for a, _ in both)} / {sum(b['passed'] for _, b in both)}; lost {lost}, won {won}, exact McNemar p = {chance:.2f}")


def per_solved(rows):
    a, b = zip(*rows)
    return sum(r["cost"] for r in a) / sum(r["passed"] for r in a) / (sum(r["cost"] for r in b) / sum(r["passed"] for r in b)) - 1


rng = random.Random(1)
s = sorted(per_solved(rng.choices(both, k=len(both))) for _ in range(10_000))
print(f"173 cost per solved task {per_solved(both):+.1%} ({s[250]:+.1%} to {s[9749]:+.1%})")

# Which model the money goes to, on the 100 tasks
money, written = {}, {}
for run in map(json.loads, open(BENCH / "swe-more-models.ndjson")):
    for model, use in run["models"].items():
        money[run["arm"], model] = money.get((run["arm"], model), 0) + use["cost"]
        written[run["arm"], model] = written.get((run["arm"], model), 0) + use["output"]
big, small = "claude-sonnet-5-6", "claude-haiku-5-5"
total = money["builder", big] + money["builder", small]
assert abs(total - sum(r["cost"] for (_, _, a), r in second.items() if a == "builder")) < .05, "the two files disagree"
print(f"100: big model ${money['builder', big]:.2f} + small ${money['builder', small]:.2f} = ${total:.2f}, lean ${money['slimskills', big]:.2f}; big model's share {money['builder', big] / total:.0%}, "
      f"its cost against lean {money['builder', big] / money['slimskills', big] - 1:+.1%}, its output tokens against lean {written['builder', big] / written['slimskills', big] - 1:+.1%}")

# The 21 tasks the first set lost
missing = [r["cost"] for (t, _, a), r in first.items() if a == "slimskills" and (t, 1, "builder") not in first]
kept = [b["cost"] for (t, _, a), b in first.items() if a == "slimskills" and (t, 1, "builder") in first]
like = change([change100[t] for t in order[67:]])
print(f"missing {len(missing)} tasks, lean median ${st.median(missing):.3f} against ${st.median(kept):.3f}; if they behaved like the most expensive third: {change(r73 + [1 + like] * len(missing)):+.1%}")
sympy = [v for t, v in ratios(first).items() if t.startswith("sympy")]
kept_sympy = [b["cost"] for (t, _, a), b in first.items() if a == "slimskills" and t.startswith("sympy") and (t, 1, "builder") in first]
print(f"kept SymPy tasks: lean median ${st.median(kept_sympy):.3f}, change {change(sympy):+.1%}; if the missing ones matched them: {change(r73 + [1 + change(sympy)] * len(missing)):+.1%}; "
      f"kept small-model runs at the 30-minute limit: {sum(r['seconds'] >= 1795 for (_, _, a), r in first.items() if a == 'builder')}")
print(f"173 total spend {sum(a['cost'] for a, _ in both) / sum(b['cost'] for _, b in both) - 1:+.1%}")

# The ceiling with a free small model
models = {(r["task"], r["arm"]): r["models"] for r in map(json.loads, open(BENCH / "swe-more-models.ndjson"))}
print(f"free small model: total {money['builder', big] / money['slimskills', big] - 1:+.1%}, per task {change([m[big]['cost'] / models[t, 'slimskills'][big]['cost'] for (t, a), m in models.items() if a == 'builder']):+.1%}")

# How often a test of n tasks finds a true saving: the 173 ratios, shifted so that their mean is that saving
rng = random.Random(5)
logs = [math.log(v) - math.log(1 + change(r173)) for v in r173]
for saving in (.20, .10, .05):
    for n in (10, 30, 100, 300):
        hits = 0
        for _ in range(4_000):
            draw = rng.choices(logs, k=n)
            hits += st.fmean(draw) + math.log(1 - saving) + 1.96 * st.stdev(draw) / math.sqrt(n) < 0
        print(f"true saving {saving:.0%}, {n} tasks: found in {hits / 4_000:.0%} of tests")
