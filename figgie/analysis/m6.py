"""
How this file works
-------------------
Milestone 6: ablations, the one-time held-out test, and the variant count.

  ablations  Full MyAgent vs the same agent with ONE part switched off, on
             two fields (3 CountingAgents; a mixed Counting+Noise+Random
             table). Development seeds 0-9,999. Every variant plays the same
             deals, so "full minus ablated" is a paired difference: the
             dollar value of that part.

  final      The held-out test. Seeds start at 1,000,000,000 and were never
             used for building or tuning anything. It writes a lock file and
             refuses to run a second time, so the held-out set really is used
             once. The agent is the full spec MyAgent, chosen before this ran.

  variants   Reads results/experiment_log.jsonl and counts how many agent
             variants and parameter settings were tried along the way.

Run:  uv run python -m figgie.analysis.m6 ablations|final|variants
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

from figgie.analysis.stats import CI, mean_ci, summarize
from figgie.sim.ledger import LEDGER, record_run
from figgie.sim.tournament import MatchupResult, run_matchup

HELD_OUT_SEED = 1_000_000_000
OUT = Path("results/m6")
FIELDS = {
    "3x counting": ["counting", "counting", "counting"],
    "mixed (counting + noise + random)": ["counting", "noise", "random"],
}
ABLATIONS = [
    ("my", "full MyAgent"),
    ("my_no_public", "without public info"),
    ("my_no_skew", "without inventory skew"),
    ("my_no_as", "without adverse selection"),
]
FINAL_LINEUPS = [
    ["my", "counting", "counting", "counting"],
    ["counting", "counting", "counting", "counting"],  # baseline on the same deals
    ["my", "noise", "noise", "noise"],
    ["my", "random", "random", "random"],
    ["my", "counting", "noise", "random"],
]


def ci_dict(c: CI) -> dict[str, float]:
    return {"mean": c.mean, "low": c.low, "high": c.high}


def run_and_record(lineup: list[str], games: int, seed: int, note: str) -> MatchupResult:
    r = run_matchup(lineup, games, base_seed=seed, workers=os.cpu_count() or 1)
    p = mean_ci(r.profit[:, 0])
    record_run(lineup, games, seed, p.mean, (p.low, p.high), out=str(OUT), note=note)
    return r


def summary_row(r: MatchupResult) -> dict[str, object]:
    s = summarize(r, n_boot=10_000)
    return {
        "lineup": list(r.lineup),
        "games": r.n_games,
        "profit": ci_dict(s.profit),
        "profit_bootstrap": ci_dict(s.profit_bootstrap),
        "profit_std": s.profit_std,
        "win_rate": ci_dict(s.win_rate),
        "goal_payout": ci_dict(s.goal_payout),
        "bonus": ci_dict(s.bonus),
        "trading_pnl": ci_dict(s.trading_pnl),
        "ante": s.ante,
        "trades_per_game": s.avg_trades,
    }


# ------------------------------------------------------------------ ablations


def ablations(games: int) -> None:
    out: dict[str, object] = {"games": games, "base_seed": 0, "fields": {}}
    for field_name, field in FIELDS.items():
        runs = {
            name: run_and_record([name, *field], games, 0, "m6 ablation") for name, _ in ABLATIONS
        }
        full = runs["my"].profit[:, 0]
        rows = []
        for name, desc in ABLATIONS:
            hero = runs[name].profit[:, 0]
            row: dict[str, object] = {"agent": name, "desc": desc, "profit": ci_dict(mean_ci(hero))}
            if name != "my":
                row["value_of_part"] = ci_dict(mean_ci(full - hero))  # full minus ablated
            rows.append(row)
            v = row.get("value_of_part")
            extra = (
                f"   part is worth {v['mean']:+.2f} [{v['low']:+.2f}, {v['high']:+.2f}]"
                if isinstance(v, dict)
                else ""
            )
            print(f"{field_name:34s} {desc:28s} {mean_ci(hero)}{extra}")
        out["fields"][field_name] = rows  # type: ignore[index]
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "ablations.json").write_text(json.dumps(out, indent=2))
    plot_ablations(out)


def plot_ablations(data: dict[str, object]) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    ink, bg = "#1b1f24", "#fbf8f3"
    colors = ["#d9480f", "#1971c2"]
    fields = data["fields"]
    assert isinstance(fields, dict)
    parts = [d for n, d in ABLATIONS if n != "my"]
    fig, ax = plt.subplots(figsize=(7.5, 3.8))
    fig.patch.set_facecolor(bg)
    ax.set_facecolor(bg)
    y = np.arange(len(parts))[::-1]
    h = 0.36
    for k, (fname, rows) in enumerate(fields.items()):
        vals = [r["value_of_part"] for r in rows if "value_of_part" in r]
        m = np.array([v["mean"] for v in vals])
        err = [m - np.array([v["low"] for v in vals]), np.array([v["high"] for v in vals]) - m]
        pos = y + (0.5 - k) * h
        ax.barh(pos, m, height=h, color=colors[k], label=f"vs {fname}")
        ax.errorbar(m, pos, xerr=err, fmt="none", ecolor=ink, capsize=3, lw=1)
    ax.axvline(0, color=ink, lw=0.8)
    ax.set_yticks(y, [p.replace("without ", "") for p in parts])
    ax.set_xlabel("What the part is worth: full minus ablated ($/game, paired 95% CI)")
    ax.set_title(
        "Ablations: switch off one part of MyAgent (10,000 games each)", loc="left", fontsize=11
    )
    ax.legend(frameon=False, fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=2)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    fig.tight_layout()
    fig.savefig(OUT / "ablations.png", dpi=150, facecolor=bg)
    plt.close(fig)


# ---------------------------------------------------------------- held-out


def final(games: int) -> None:
    lock = OUT / "final" / "HELD_OUT_USED.json"
    if lock.exists():
        raise SystemExit(f"The held-out set was already used ({lock}). It is used exactly once.")
    lock.parent.mkdir(parents=True, exist_ok=True)
    lock.write_text(
        json.dumps(
            {
                "started": datetime.now(UTC).isoformat(timespec="seconds"),
                "base_seed": HELD_OUT_SEED,
                "games": games,
                "agent": "my (full spec, defaults as committed)",
                "git_commit": subprocess.run(
                    ["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=False
                ).stdout.strip(),
                "working_tree_clean": not subprocess.run(
                    ["git", "status", "--porcelain", "figgie"],
                    capture_output=True,
                    text=True,
                    check=False,
                ).stdout.strip(),
            },
            indent=2,
        )
    )
    rows = []
    runs = {}
    for lineup in FINAL_LINEUPS:
        r = run_and_record(lineup, games, HELD_OUT_SEED, "m6 HELD-OUT final")
        runs[tuple(lineup)] = r
        row = summary_row(r)
        rows.append(row)
        p = row["profit"]
        b = row["profit_bootstrap"]
        assert isinstance(p, dict) and isinstance(b, dict)
        print(
            f"{' '.join(lineup):36s} {p['mean']:+.2f} [{p['low']:+.2f}, {p['high']:+.2f}]  "
            f"boot [{b['low']:+.2f}, {b['high']:+.2f}]"
        )
    paired = (
        runs[("my", "counting", "counting", "counting")].profit[:, 0]
        - runs[("counting", "counting", "counting", "counting")].profit[:, 0]
    )
    result = {
        "base_seed": HELD_OUT_SEED,
        "games": games,
        "matchups": rows,
        "my_minus_counting_paired": ci_dict(mean_ci(paired)),
    }
    (OUT / "final" / "final.json").write_text(json.dumps(result, indent=2))
    c = ci_dict(mean_ci(paired))
    print(
        "paired: MyAgent minus CountingAgent, same seat, same deals "
        f"{c['mean']:+.2f} [{c['low']:+.2f}, {c['high']:+.2f}]"
    )


# ---------------------------------------------------------------- variants


def variants() -> None:
    entries = [json.loads(line) for line in LEDGER.read_text().splitlines() if line.strip()]
    runs = [e for e in entries if "lineup" in e]
    offline = [e for e in entries if "kind" in e]
    hero_specs = sorted({e["lineup"][0] for e in runs})
    offline_settings = sum(len(e["settings_tried"]) for e in offline)
    held_out = [e for e in runs if e.get("base_seed") == HELD_OUT_SEED]
    report = {
        "tournament_runs_logged": len(runs),
        "distinct_hero_agent_specs": hero_specs,
        "n_distinct_hero_specs": len(hero_specs),
        "offline_experiments": [
            {"note": e["note"], "settings_tried": e["settings_tried"]} for e in offline
        ],
        "offline_settings_tried": offline_settings,
        "held_out_runs": len(held_out),
        "held_out_lineups": [e["lineup"] for e in held_out],
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "variants.json").write_text(json.dumps(report, indent=2))
    print(json.dumps({k: v for k, v in report.items() if k != "offline_experiments"}, indent=2))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["ablations", "final", "variants"])
    ap.add_argument("--games", type=int, default=10_000)
    args = ap.parse_args()
    if args.cmd == "ablations":
        ablations(args.games)
    elif args.cmd == "final":
        final(args.games)
    else:
        variants()


if __name__ == "__main__":
    main()
