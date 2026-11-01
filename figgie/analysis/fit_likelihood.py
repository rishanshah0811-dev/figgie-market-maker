"""
How this file works
-------------------
Fits the reveal model MyAgent uses to read opponents, then tunes its weight.

Step 1 (fit): play practice games where every seat is a random pick from a
pool of bots. Seeds start at 2,000,000,000, so they never overlap the
evaluation seeds. A watcher in seat 0 sees exactly what an agent would see
(one observation per tick). Every 30 ticks it snapshots each opponent's
highest bid and lowest offer per suit. After the game we label each
snapshot with the suit's true role (goal / 12-suit / other) and the
opponent's true type (noise, random, or informed = counting / my_mm),
and count. The smoothed counts become P(bucket | type, side, role),
saved to figgie/agents/reveal_model.json.

Step 2 (tune w): on a *different* seed range (3,000,000,000+), play games
with MyAgent in seat 0 for each candidate w and score its end-of-round
belief by log loss (lower = more accurate). We choose w by belief accuracy,
NOT profit, so the money results aren't tuned to particular seeds.

Run:  uv run python -m figgie.analysis.fit_likelihood
"""

from __future__ import annotations

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from figgie.agents import Agent, MyAgent, make_agent
from figgie.agents.reveal_model import (
    EDGES,
    MODEL_PATH,
    N_BUCKETS,
    N_ROLES,
    SIDES,
    TYPES,
    RevealTracker,
    fit_table,
    load_log_table,
)
from figgie.engine import Action, GameConfig, Observation, Suit
from figgie.sim.runner import play_game

POOL = ("noise", "random", "counting", "my_mm")
TYPE_OF = {"noise": 0, "random": 1, "counting": 2, "my_mm": 2}  # index into TYPES
FIT_SEED = 2_000_000_000
TUNE_SEED = 3_000_000_000
SNAPSHOT_EVERY = 30


class Watcher(Agent):
    """Plays as `inner` but also records what seat 0 can see of everyone else."""

    def __init__(self, inner: Agent) -> None:
        self.inner = inner
        self.name = inner.name
        self.snapshots: list[tuple[np.ndarray, np.ndarray]] = []

    def reset(self, player: int, config: GameConfig, rng: np.random.Generator) -> None:
        super().reset(player, config, rng)
        self.inner.reset(player, config, rng)
        self.tracker = RevealTracker(config.n_players)
        self._seen = 0

    def act(self, obs: Observation) -> list[Action]:
        for t in obs.trades[self._seen :]:
            self.tracker.see_trade(t)
        self._seen = len(obs.trades)
        self.tracker.see_book(obs)
        if (obs.tick + 1) % SNAPSHOT_EVERY == 0:
            self.snapshots.append(self.tracker.buckets())
        return self.inner.act(obs)


def _lineup(seed: int, n: int) -> list[str]:
    rng = np.random.default_rng([seed, 7])
    return [POOL[int(i)] for i in rng.integers(len(POOL), size=n)]


def _count_chunk(seeds: list[int]) -> np.ndarray:
    cfg = GameConfig()
    counts = np.zeros((len(TYPES), len(SIDES), N_ROLES, N_BUCKETS))
    for seed in seeds:
        names = _lineup(seed, cfg.n_players)
        watcher = Watcher(make_agent(names[0]))
        agents: list[Agent] = [watcher] + [make_agent(n) for n in names[1:]]
        res = play_game(cfg, agents, seed)
        goal = Suit(res.goal_suit)
        roles = [0 if s == goal else 1 if s == goal.partner else 2 for s in range(4)]
        for bid_b, off_b in watcher.snapshots:
            for j in range(1, cfg.n_players):
                typ = TYPE_OF[names[j]]
                for s in range(4):
                    counts[typ, 0, roles[s], bid_b[j, s]] += 1
                    counts[typ, 1, roles[s], off_b[j, s]] += 1
    return counts


def _tune_chunk(w: float, seeds: list[int]) -> list[float]:
    cfg = GameConfig()
    losses = []
    for seed in seeds:
        hero = MyAgent(w=w)
        agents = [hero] + [make_agent(n) for n in _lineup(seed, cfg.n_players)[1:]]
        res = play_game(cfg, agents, seed)
        losses.append(float(-np.log(max(hero.goal_p[res.goal_suit], 1e-12))))
    return losses


def _chunks(start: int, n: int, size: int = 250) -> list[list[int]]:
    return [list(range(start + i, start + min(i + size, n))) for i in range(0, n, size)]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--fit-games", type=int, default=20_000)
    ap.add_argument("--tune-games", type=int, default=2_000)
    ap.add_argument("--weights", default="0,0.1,0.2,0.3,0.5,0.75,1.0")
    ap.add_argument("--out", type=Path, default=Path("results/m5/reveal_fit.json"))
    args = ap.parse_args()

    with ProcessPoolExecutor() as pool:
        counts = sum(pool.map(_count_chunk, _chunks(FIT_SEED, args.fit_games)))
    assert isinstance(counts, np.ndarray)
    log_p = fit_table(counts)
    MODEL_PATH.write_text(
        json.dumps(
            {
                "about": "log P(bucket | type, side, role). types=noise,random,informed; "
                "sides=highest bid, lowest offer; roles=goal,12-suit,other; bucket 0 = never",
                "edges": EDGES,
                "fit_games": args.fit_games,
                "fit_seed": FIT_SEED,
                "pool": POOL,
                "log_p": log_p.round(6).tolist(),
            },
            indent=1,
        )
    )
    probs = np.exp(log_p)
    kl = {}
    for t, tname in enumerate(TYPES):
        for sd, sname in enumerate(SIDES):
            p_goal, p_other = probs[t, sd, 0], probs[t, sd, 2]
            kl[f"{tname}_{sname}"] = float((p_goal * np.log(p_goal / p_other)).sum())
    print(f"fitted on {args.fit_games:,} games; KL(goal||other) per snapshot: {kl}")

    load_log_table.cache_clear()
    weights = [float(x) for x in args.weights.split(",")]
    sweep = {}
    with ProcessPoolExecutor() as pool:
        for w in weights:
            chunks = _chunks(TUNE_SEED, args.tune_games)
            parts = pool.map(_tune_chunk, [w] * len(chunks), chunks)
            sweep[w] = float(np.mean([x for part in parts for x in part]))
            print(f"  w={w:<5} end-of-round log loss {sweep[w]:.4f}")
    best = min(sweep, key=lambda k: sweep[k])
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps(
            {
                "fit_games": args.fit_games,
                "fit_seed": FIT_SEED,
                "counts": counts.astype(int).tolist(),
                "kl_goal_vs_other": kl,
                "tune_games": args.tune_games,
                "tune_seed": TUNE_SEED,
                "w_sweep_log_loss": sweep,
                "w_tried": len(weights),
                "best_w": best,
                "log_loss_uniform": float(np.log(4)),
            },
            indent=2,
        )
    )
    print(f"best w = {best}")


if __name__ == "__main__":
    main()
