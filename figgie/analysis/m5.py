"""
How this file works
-------------------
Milestone 5 evaluation: does each agent beat the ones before it?

All matchups use 10,000 games on the DEVELOPMENT seeds (0-9,999). The
held-out seeds are saved for the single final test in Milestone 6.

1. CountingAgent vs fields of Noise and Random.
2. Each MyAgent build step vs a field of 3 CountingAgents.
3. Full MyAgent vs Noise and Random fields, and a mixed table.
4. Paired step-vs-step differences: every step plays the SAME deals, so
   we compare game by game. That cancels out much of the card luck.

Writes results/m5/summary.csv, summary.json, steps.json and two charts.
Run:  uv run python -m figgie.analysis.m5
"""

from __future__ import annotations

import argparse
import csv
import json
import os
from pathlib import Path

import numpy as np

from figgie.analysis.stats import CI, mean_ci, summarize
from figgie.sim.ledger import record_run
from figgie.sim.tournament import MatchupResult, run_matchup

STEPS = [
    ("counting", "CountingAgent (own hand only)"),
    ("my_mm", "1. + market making"),
    ("my_public", "2. + public info"),
    ("my_skew", "3. + inventory skew"),
    ("my", "4. + adverse selection (MyAgent)"),
]
MATCHUPS = [
    ["counting", "noise", "noise", "noise"],
    ["counting", "random", "random", "random"],
    *[[s, "counting", "counting", "counting"] for s, _ in STEPS],
    ["my", "noise", "noise", "noise"],
    ["my", "random", "random", "random"],
    ["my", "counting", "noise", "random"],
]


def label(lineup: list[str]) -> str:
    field = lineup[1:]
    rest = f"3x {field[0]}" if len(set(field)) == 1 else " + ".join(field)
    return f"{lineup[0]} vs {rest}"


def ci_dict(c: CI) -> dict[str, float]:
    return {"mean": c.mean, "low": c.low, "high": c.high}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--games", type=int, default=10_000)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", type=Path, default=Path("results/m5"))
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    workers = os.cpu_count() or 1

    results: dict[str, MatchupResult] = {}
    rows = []
    for lineup in MATCHUPS:
        r = run_matchup(lineup, args.games, base_seed=args.seed, workers=workers)
        s = summarize(r, n_boot=2_000)
        results[label(lineup)] = r
        record_run(
            lineup,
            r.n_games,
            args.seed,
            s.profit.mean,
            (s.profit.low, s.profit.high),
            out=str(args.out),
            note="m5 evaluation",
        )
        rows.append(
            {
                "matchup": label(lineup),
                "games": r.n_games,
                "profit": s.profit.mean,
                "ci_low": s.profit.low,
                "ci_high": s.profit.high,
                "boot_low": s.profit_bootstrap.low,
                "boot_high": s.profit_bootstrap.high,
                "win_rate": s.win_rate.mean,
                "goal_payout": s.goal_payout.mean,
                "bonus": s.bonus.mean,
                "trading_pnl": s.trading_pnl.mean,
                "ante": s.ante,
                "trades_per_game": s.avg_trades,
            }
        )
        print(f"{label(lineup):42s} {s.profit}  win {s.win_rate.mean:.3f}")

    with (args.out / "summary.csv").open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        for row in rows:
            w.writerow({k: round(v, 4) if isinstance(v, float) else v for k, v in row.items()})
    (args.out / "summary.json").write_text(json.dumps(rows, indent=2))

    # Paired differences between consecutive build steps (same seeds, same field).
    steps = []
    prev: np.ndarray | None = None
    for name, desc in STEPS:
        hero = results[label([name, "counting", "counting", "counting"])].profit[:, 0]
        entry: dict[str, object] = {"agent": name, "step": desc, "profit": ci_dict(mean_ci(hero))}
        if prev is not None:
            entry["gain_vs_previous"] = ci_dict(mean_ci(hero - prev))
        steps.append(entry)
        prev = hero
    first = results[label(["counting", "counting", "counting", "counting"])].profit[:, 0]
    last = results[label(["my", "counting", "counting", "counting"])].profit[:, 0]
    paired = {"steps": steps, "my_minus_counting_selfplay": ci_dict(mean_ci(last - first))}
    (args.out / "steps.json").write_text(json.dumps(paired, indent=2))
    for e in steps:
        g = e.get("gain_vs_previous")
        extra = (
            f"  gain vs previous {g['mean']:+.2f} [{g['low']:+.2f}, {g['high']:+.2f}]"
            if isinstance(g, dict)
            else ""
        )
        p = e["profit"]
        assert isinstance(p, dict)
        print(f"{e['step']:36s} {p['mean']:+.2f} [{p['low']:+.2f}, {p['high']:+.2f}]{extra}")

    plot(rows, steps, args.out)


def plot(rows: list[dict[str, object]], steps: list[dict[str, object]], out: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    ink, accent, muted, bg = "#1b1f24", "#d9480f", "#868e96", "#fbf8f3"
    goal_c, bonus_c, trade_c = "#2b8a3e", "#1971c2", "#d9480f"

    # Chart 1: the build, step by step, vs 3 CountingAgents.
    fig, ax = plt.subplots(figsize=(7.5, 3.8))
    fig.patch.set_facecolor(bg)
    ax.set_facecolor(bg)
    names = [str(e["step"]) for e in steps]
    means = [e["profit"]["mean"] for e in steps]  # type: ignore[index]
    lows = [e["profit"]["mean"] - e["profit"]["low"] for e in steps]  # type: ignore[index]
    highs = [e["profit"]["high"] - e["profit"]["mean"] for e in steps]  # type: ignore[index]
    y = np.arange(len(names))[::-1]
    colors = [muted] + [accent] * (len(names) - 1)
    ax.barh(y, means, color=colors, height=0.6)
    ax.errorbar(means, y, xerr=[lows, highs], fmt="none", ecolor=ink, capsize=3, lw=1)
    ax.axvline(0, color=ink, lw=0.8)
    ax.set_yticks(y, names)
    ax.set_xlabel("Profit per game vs 3 CountingAgents ($, 95% CI)")
    ax.set_title(
        "Building MyAgent one piece at a time (10,000 games each)", loc="left", fontsize=11
    )
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    fig.tight_layout()
    fig.savefig(out / "steps.png", dpi=150, facecolor=bg)
    plt.close(fig)

    # Chart 2: where the money comes from. Random fields are left out: their
    # ~$200 trading profits would squash everything else flat.
    short = {
        "counting vs 3x noise": "Counting\nvs 3 Noise",
        "my vs 3x noise": "MyAgent\nvs 3 Noise",
        "my vs 3x counting": "MyAgent\nvs 3 Counting",
        "my vs counting + noise + random": "MyAgent vs\nmixed table",
    }
    keep = [r for r in rows if r["matchup"] in short]
    fig, ax = plt.subplots(figsize=(7.5, 4.2))
    fig.patch.set_facecolor(bg)
    ax.set_facecolor(bg)
    x = np.arange(len(keep))
    parts = [
        ("goal_payout", "goal cards ($10 each)", goal_c),
        ("bonus", "majority bonus", bonus_c),
        ("trading_pnl", "trading P&L", trade_c),
    ]
    width = 0.2
    for i, (key, name, color) in enumerate(parts):
        vals = [float(r[key]) for r in keep]  # type: ignore[arg-type]
        ax.bar(x + (i - 1.5) * width, vals, width, color=color, label=name)
    total = [float(r["profit"]) for r in keep]  # type: ignore[arg-type]
    ax.bar(x + 1.5 * width, total, width, color=ink, label="profit (= sum - $50 ante)")
    ax.axhline(0, color=ink, lw=0.8)
    ax.set_xticks(x, [short[str(r["matchup"])] for r in keep], fontsize=9)
    ax.set_ylabel("$ per game (hero)")
    ax.set_title("Where the profit comes from (10,000 games each)", loc="left", fontsize=11)
    ax.legend(frameon=False, fontsize=8, ncol=2)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    fig.tight_layout()
    fig.savefig(out / "breakdown.png", dpi=150, facecolor=bg)
    plt.close(fig)


if __name__ == "__main__":
    main()
