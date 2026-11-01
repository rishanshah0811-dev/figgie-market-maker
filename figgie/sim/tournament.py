"""
How this file works
-------------------
Runs many games of one lineup, fast, and saves the results.

- A *lineup* is a list of agent names, e.g. ["my", "noise", "noise", "noise"].
  Position 0 is the "hero": the agent we're measuring.
- Game i uses seed `base_seed + i`, so seed ranges never overlap if you pick
  different bases (we keep a separate base for the held-out final test).
- Seats rotate each game: in game i the lineup is shifted by i % n, so the
  hero sits in every seat equally often. Results are stored by lineup
  position, not seat.
- Games are split into chunks and run on several CPU cores at once
  (ProcessPoolExecutor). Agents are rebuilt inside each worker from their
  names, which is why we use a name -> class registry.
"""

from __future__ import annotations

import csv
import json
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from figgie.agents import make_agent
from figgie.engine import GameConfig
from figgie.sim.runner import play_game

FIELDS = ("profit", "goal_payout", "bonus", "trading_pnl")


@dataclass
class MatchupResult:
    lineup: tuple[str, ...]
    seeds: np.ndarray  # (games,)
    # Each array is (games, n_players), column j = lineup position j.
    profit: np.ndarray
    goal_payout: np.ndarray
    bonus: np.ndarray
    trading_pnl: np.ndarray
    n_trades: np.ndarray  # (games,)
    rejections: np.ndarray  # (games,)
    meta: dict[str, object] = field(default_factory=dict)

    @property
    def n_games(self) -> int:
        return len(self.seeds)


def _run_chunk(
    lineup: tuple[str, ...], config: GameConfig, seeds: list[int], game_indices: list[int]
) -> dict[str, np.ndarray]:
    n = config.n_players
    out = {f: np.zeros((len(seeds), n)) for f in FIELDS}
    n_trades = np.zeros(len(seeds), dtype=np.int64)
    rejections = np.zeros(len(seeds), dtype=np.int64)
    for row, (seed, gi) in enumerate(zip(seeds, game_indices, strict=True)):
        k = gi % n
        seated = lineup[k:] + lineup[:k]  # lineup position j sits in seat (j - k) % n
        res = play_game(config, [make_agent(name) for name in seated], seed)
        for j in range(n):
            seat = (j - k) % n
            for f in FIELDS:
                out[f][row, j] = getattr(res, f)[seat]
        n_trades[row] = res.n_trades
        rejections[row] = res.rejections
    return {**out, "n_trades": n_trades, "rejections": rejections}


def run_matchup(
    lineup: Sequence[str],
    n_games: int,
    base_seed: int = 0,
    config: GameConfig | None = None,
    workers: int = 1,
    chunk: int = 250,
) -> MatchupResult:
    config = config or GameConfig()
    lineup_t = tuple(lineup)
    if len(lineup_t) != config.n_players:
        raise ValueError("lineup length must equal number of players")
    indices = list(range(n_games))
    seeds = [base_seed + i for i in indices]
    chunks = [(seeds[i : i + chunk], indices[i : i + chunk]) for i in range(0, n_games, chunk)]

    if workers <= 1:
        parts = [_run_chunk(lineup_t, config, s, g) for s, g in chunks]
    else:
        with ProcessPoolExecutor(max_workers=workers) as pool:
            futures = [pool.submit(_run_chunk, lineup_t, config, s, g) for s, g in chunks]
            parts = [f.result() for f in futures]  # kept in submission order

    def cat(key: str) -> np.ndarray:
        return np.concatenate([p[key] for p in parts])

    return MatchupResult(
        lineup=lineup_t,
        seeds=np.array(seeds, dtype=np.int64),
        profit=cat("profit"),
        goal_payout=cat("goal_payout"),
        bonus=cat("bonus"),
        trading_pnl=cat("trading_pnl"),
        n_trades=cat("n_trades"),
        rejections=cat("rejections"),
        meta={
            "base_seed": base_seed,
            "n_games": n_games,
            "config": {**config.__dict__, "ante": config.ante},
        },
    )


def save_csv(result: MatchupResult, path: Path) -> None:
    """One row per (game, lineup position)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["seed", "position", "agent", "is_hero", *FIELDS, "n_trades"])
        for i in range(result.n_games):
            for j, name in enumerate(result.lineup):
                w.writerow(
                    [
                        int(result.seeds[i]),
                        j,
                        name,
                        int(j == 0),
                        *(round(float(getattr(result, f)[i, j]), 4) for f in FIELDS),
                        int(result.n_trades[i]),
                    ]
                )


def save_json(obj: object, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, default=str))
