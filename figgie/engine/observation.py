"""
How this file works
-------------------
What one player is allowed to see, and nothing more. This is the *only*
thing agents receive. It never contains the layout, the goal suit, or other
players' hands. A test in tests/ checks that.

Public: the book, every trade so far, how many cards each player holds
(the real app shows this too), the clock.
Private: your own hand and cash.
"""

from __future__ import annotations

from dataclasses import dataclass

from figgie.engine.cards import Hand, Suit
from figgie.engine.config import GameConfig


@dataclass(frozen=True)
class Quote:
    player: int
    price: int


@dataclass(frozen=True)
class Trade:
    tick: int
    suit: Suit
    price: int
    buyer: int
    seller: int
    aggressor: int  # who accepted the resting quote (the buyer or the seller)


@dataclass(frozen=True)
class BookView:
    bid: Quote | None
    offer: Quote | None


@dataclass(frozen=True)
class Observation:
    config: GameConfig
    player: int
    tick: int
    hand: Hand
    cash: int
    card_counts: tuple[int, ...]
    book: tuple[BookView, BookView, BookView, BookView]
    trades: tuple[Trade, ...]

    @property
    def ticks_left(self) -> int:
        return self.config.ticks - self.tick
