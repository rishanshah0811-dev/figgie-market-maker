"""
How this file works
-------------------
Suits, deck layouts and dealing.

A *layout* says how many cards each suit has. It's fully decided by two
choices: which suit is the 12 (4 options) and which of the other three is
the 8 (3 options), so there are exactly 4 x 3 = 12 layouts. The goal suit is
the 12-suit's same-colour partner.

`deal` uses a numpy random generator, so the same seed always gives the
same layout and the same hands.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum
from functools import cache

import numpy as np

from figgie.engine.config import GameConfig

Hand = tuple[int, int, int, int]


class Suit(IntEnum):
    SPADES = 0
    CLUBS = 1
    HEARTS = 2
    DIAMONDS = 3

    @property
    def partner(self) -> Suit:
        """The other suit of the same colour (spades<->clubs, hearts<->diamonds)."""
        return Suit(self ^ 1)

    @property
    def symbol(self) -> str:
        return "♠♣♥♦"[self]


@dataclass(frozen=True)
class Layout:
    long_suit: Suit  # the 12-card suit
    short_suit: Suit  # the 8-card suit

    def __post_init__(self) -> None:
        if self.long_suit == self.short_suit:
            raise ValueError("long and short suit must differ")

    @property
    def goal_suit(self) -> Suit:
        return self.long_suit.partner

    @property
    def counts(self) -> Hand:
        c = [10, 10, 10, 10]
        c[self.long_suit] = 12
        c[self.short_suit] = 8
        return (c[0], c[1], c[2], c[3])

    @property
    def goal_count(self) -> int:
        return self.counts[self.goal_suit]


@cache
def all_layouts() -> tuple[Layout, ...]:
    return tuple(Layout(long, short) for long in Suit for short in Suit if short != long)


def deal(config: GameConfig, rng: np.random.Generator) -> tuple[Layout, list[Hand]]:
    """Pick a layout uniformly at random, shuffle the deck, deal equal hands."""
    layouts = all_layouts()
    layout = layouts[int(rng.integers(len(layouts)))]
    deck = np.repeat(np.arange(4), layout.counts)
    rng.shuffle(deck)
    per = config.cards_per_player
    hands: list[Hand] = []
    for p in range(config.n_players):
        c = np.bincount(deck[p * per : (p + 1) * per], minlength=4)
        hands.append((int(c[0]), int(c[1]), int(c[2]), int(c[3])))
    return layout, hands
