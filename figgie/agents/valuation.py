"""
How this file works
-------------------
What is one more (or one fewer) card of a suit worth to ME?

If suit s is the goal, a card of s is worth:
  $10 (paid for sure at the end)
  + the change in my expected share of the bonus from holding one more.

That second part is the *marginal* bonus value. If I hold 3 goal cards and
the other players are likely to hold 4, a 4th card turns a likely loss into
a likely tie: big marginal value. If I already hold 7, one more barely
changes anything.

To get my expected bonus share I need to know how the goal cards I *don't*
hold are spread among the other players. Simple model: those R cards are
scattered at random among the opponents' current hands (sizes are public).
The chance of a particular split (a1, a2, a3) is

    C(n1, a1) * C(n2, a2) * C(n3, a3) / C(n1 + n2 + n3, R)

I win the whole bonus if I beat the biggest opponent count, and split it if
I tie. We enumerate every split exactly and cache the answer.

Finally, sum over the 12 layouts weighted by their probability. Only layouts
where s is the goal give s any value. We return two numbers per suit:
  buy_value  = worth of gaining a card  (k -> k+1)
  sell_value = worth of losing a card   (k -> k-1)
They differ because of the bonus, and that gap is what makes the agents
naturally keen to buy what they need for the majority.
"""

from __future__ import annotations

from functools import cache
from math import comb

import numpy as np

from figgie.agents.inference import LAYOUTS
from figgie.engine import GameConfig, Hand


def _splits(remaining: int, sizes: tuple[int, ...]) -> list[tuple[tuple[int, ...], int]]:
    """Every way to spread `remaining` cards over hands of `sizes`, with its weight."""
    if not sizes:
        return [((), 1)] if remaining == 0 else []
    out = []
    first, rest = sizes[0], sizes[1:]
    for a in range(min(first, remaining) + 1):
        for tail, w in _splits(remaining - a, rest):
            out.append(((a, *tail), comb(first, a) * w))
    return out


@cache
def expected_bonus_share(k: int, remaining: int, opp_sizes: tuple[int, ...], bonus: int) -> float:
    """My expected bonus if I hold k goal cards and opponents hold `remaining` between them."""
    if k < 0:
        return 0.0
    remaining = min(remaining, sum(opp_sizes))
    total = 0
    acc = 0.0
    for split, w in _splits(remaining, opp_sizes):
        top = max(split, default=0)
        if k > top:
            acc += w * bonus
        elif k == top:
            acc += w * bonus / (1 + split.count(top))
        total += w
    return acc / total if total else float(bonus)


def suit_values(
    layout_post: np.ndarray, hand: Hand, opp_sizes: tuple[int, ...], config: GameConfig
) -> tuple[np.ndarray, np.ndarray]:
    """(buy_value, sell_value) per suit, in dollars."""
    buy = np.zeros(4)
    sell = np.zeros(4)
    sizes = tuple(sorted(opp_sizes))  # order doesn't matter; sorting improves cache hits
    for p, lay in zip(layout_post, LAYOUTS, strict=True):
        if p <= 0:
            continue
        g = lay.goal_suit
        n_goal = lay.goal_count
        bonus = config.pot - config.goal_card_value * n_goal
        k = hand[g]
        r = max(n_goal - k, 0)
        now = expected_bonus_share(k, r, sizes, bonus)
        up = expected_bonus_share(k + 1, max(r - 1, 0), sizes, bonus)
        buy[g] += p * (config.goal_card_value + up - now)
        if k >= 1:
            down = expected_bonus_share(k - 1, r + 1, sizes, bonus)
            sell[g] += p * (config.goal_card_value + now - down)
    return buy, sell
