"""
How this file works
-------------------
Plays one full round of Figgie between a list of agents.

Seeding: one integer seed per game is split (numpy SeedSequence.spawn) into
independent random streams: one for the deal, one for turn order, and one
per agent. Same seed + same agents = the exact same game, every time.

Each tick, players move in a freshly shuffled order (so nobody always gets
first pick). Each player gets one Observation and may send up to
`max_actions` actions. Then the clock ticks. At the end we settle and
return a GameResult with the profit breakdown for every seat.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from figgie.agents.base import Agent
from figgie.engine import Game, GameConfig, Trade

MAX_ACTIONS_PER_TURN = 8


@dataclass(frozen=True)
class GameResult:
    seed: int
    agents: tuple[str, ...]
    profit: tuple[float, ...]
    goal_payout: tuple[int, ...]
    bonus: tuple[float, ...]
    trading_pnl: tuple[int, ...]
    goal_suit: int
    goal_count: int
    n_trades: int
    rejections: int
    trades: tuple[Trade, ...] = ()  # only filled when keep_trades=True


def play_game(
    config: GameConfig,
    agents: Sequence[Agent],
    seed: int,
    max_actions: int = MAX_ACTIONS_PER_TURN,
    keep_trades: bool = False,
) -> GameResult:
    if len(agents) != config.n_players:
        raise ValueError("need one agent per seat")
    deal_ss, order_ss, *agent_ss = np.random.SeedSequence(seed).spawn(2 + config.n_players)
    game = Game.new(config, deal_ss)
    order_rng = np.random.default_rng(order_ss)
    for seat, (agent, ss) in enumerate(zip(agents, agent_ss, strict=True)):
        agent.reset(seat, config, np.random.default_rng(ss))

    while not game.is_over:
        for seat in order_rng.permutation(config.n_players):
            p = int(seat)
            for action in agents[p].act(game.observe(p))[:max_actions]:
                game.apply(p, action)
        game.advance_tick()

    s = game.settle()
    return GameResult(
        seed=seed,
        agents=tuple(a.name for a in agents),
        profit=tuple(float(x) for x in s.profit),
        goal_payout=s.goal_payout,
        bonus=tuple(float(x) for x in s.bonus),
        trading_pnl=s.trading_pnl,
        goal_suit=int(s.layout.goal_suit),
        goal_count=s.layout.goal_count,
        n_trades=len(game.trades),
        rejections=game.rejections,
        trades=tuple(game.trades) if keep_trades else (),
    )
