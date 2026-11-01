"""
How this file works
-------------------
Command line entry point.

  uv run python -m figgie.sim match --lineup random,random,random,random --games 10000
  uv run python -m figgie.sim roundrobin --agents random,noise --games 10000

Every run writes a per-game CSV and a summary JSON into --out, so every
number we ever quote can be traced back to a file the code produced.

Every run, including quick probes, is also appended to
results/experiment_log.jsonl. That's our honesty ledger: it counts how many
variants and parameter settings were tried before picking the final agent.
"""

from __future__ import annotations

import argparse
import os
import re
import time
from pathlib import Path

from figgie.analysis.stats import summarize
from figgie.engine import GameConfig
from figgie.sim.ledger import record_run
from figgie.sim.tournament import run_matchup, save_csv, save_json


def _run(lineup: list[str], args: argparse.Namespace, out: Path) -> None:
    cfg = GameConfig(n_players=len(lineup), ticks=args.ticks)
    t0 = time.perf_counter()
    res = run_matchup(lineup, args.games, base_seed=args.seed, config=cfg, workers=args.workers)
    secs = time.perf_counter() - t0
    s = summarize(res)
    tag = (
        "_vs_".join([lineup[0], "x".join(lineup[1:])])
        if len(set(lineup)) > 1
        else lineup[0] + "_self"
    )
    tag = re.sub(r"[^A-Za-z0-9_.=-]+", "_", tag)
    save_csv(res, out / f"{tag}.games.csv")
    save_json(
        {**s.to_dict(), "seconds": round(secs, 2), "base_seed": args.seed}, out / f"{tag}.json"
    )
    record_run(
        lineup,
        res.n_games,
        args.seed,
        s.profit.mean,
        (s.profit.low, s.profit.high),
        out=str(out),
        note=args.note,
    )
    print(
        f"{' '.join(lineup):40s} games={res.n_games} hero profit {s.profit}  "
        f"boot [{s.profit_bootstrap.low:+.3f}, {s.profit_bootstrap.high:+.3f}]  "
        f"win {s.win_rate.mean:.3f}  trades/game {s.avg_trades:.1f}  ({secs:.1f}s)"
    )


def main() -> None:
    ap = argparse.ArgumentParser(prog="figgie.sim")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("match", "roundrobin"):
        p = sub.add_parser(name)
        p.add_argument("--games", type=int, default=10_000)
        p.add_argument("--seed", type=int, default=0)
        p.add_argument("--ticks", type=int, default=240)
        p.add_argument("--workers", type=int, default=os.cpu_count() or 1)
        p.add_argument("--out", type=Path, default=Path("results"))
        p.add_argument("--note", default="")
    sub.choices["match"].add_argument("--lineup", required=True)
    sub.choices["roundrobin"].add_argument("--agents", required=True)
    sub.choices["roundrobin"].add_argument("--players", type=int, default=4)
    args = ap.parse_args()

    if args.cmd == "match":
        _run(args.lineup.split(","), args, args.out)
    else:
        names = args.agents.split(",")
        for hero in names:
            for field in names:
                _run([hero] + [field] * (args.players - 1), args, args.out)


if __name__ == "__main__":
    main()
