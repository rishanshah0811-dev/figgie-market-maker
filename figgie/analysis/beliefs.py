"""
How this file works
-------------------
How much does MyAgent learn from watching the other players?

For each field (3 copies of one opponent type), play games with MyAgent in
seat 0 and compare its belief at the START of the round (own hand only)
with its belief at the END (own hand + everything it saw). Two scores:
  - top-pick accuracy: how often its most likely suit really was the goal
  - log loss: -log(probability it gave the true goal). Lower is better.

Uses development seeds; writes results/m5/beliefs.json.
Run:  uv run python -m figgie.analysis.beliefs
"""

from __future__ import annotations

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from figgie.agents import MyAgent, make_agent
from figgie.analysis.stats import mean_ci
from figgie.engine import GameConfig
from figgie.sim.runner import play_game


def _chunk(field: str, seeds: list[int]) -> list[tuple[float, float, float, float]]:
    cfg = GameConfig()
    out = []
    for seed in seeds:
        hero = MyAgent()
        res = play_game(cfg, [hero] + [make_agent(field) for _ in range(3)], seed)
        g = res.goal_suit
        start = np.array(hero.history[0][1])
        end = hero.goal_p
        out.append(
            (
                float(np.argmax(start) == g),
                float(np.argmax(end) == g),
                float(-np.log(max(start[g], 1e-12))),
                float(-np.log(max(end[g], 1e-12))),
            )
        )
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--games", type=int, default=2_000)
    ap.add_argument("--out", type=Path, default=Path("results/m5/beliefs.json"))
    args = ap.parse_args()
    report = {}
    for field in ("counting", "noise", "random"):
        chunks = [list(range(i, min(i + 250, args.games))) for i in range(0, args.games, 250)]
        with ProcessPoolExecutor() as pool:
            rows = np.array(
                [r for part in pool.map(_chunk, [field] * len(chunks), chunks) for r in part]
            )
        names = ("acc_start", "acc_end", "logloss_start", "logloss_end")
        report[field] = {
            n: {"mean": c.mean, "low": c.low, "high": c.high}
            for n, c in zip(names, (mean_ci(rows[:, i]) for i in range(4)), strict=True)
        }
        report[field]["games"] = args.games
        r = report[field]
        print(
            f"vs 3x {field:9s} top pick {r['acc_start']['mean']:.3f} -> {r['acc_end']['mean']:.3f}"
            f"   log loss {r['logloss_start']['mean']:.3f} -> {r['logloss_end']['mean']:.3f}"
        )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
