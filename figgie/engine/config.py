"""
How this file works
-------------------
Every rule number in Figgie lives here, in one frozen (unchangeable) object.
Change a number here and the whole engine follows. The ante and the cards
per player are *worked out* from the pot and the deck, so they can never
disagree with each other.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class GameConfig:
    n_players: int = 4
    pot: int = 200
    # Sizes of the four suits before they're randomly assigned to suits.
    suit_sizes: tuple[int, int, int, int] = (12, 10, 10, 8)
    goal_card_value: int = 10
    ticks: int = 240
    # Money each player walks in with. The ante comes out of this.
    starting_cash: int = 350

    def __post_init__(self) -> None:
        if self.n_players not in (4, 5):
            raise ValueError("Figgie supports 4 or 5 players")
        if self.pot % self.n_players:
            raise ValueError("pot must split evenly into antes")
        if self.deck_size % self.n_players:
            raise ValueError("deck must split evenly into hands")
        if sorted(self.suit_sizes) != sorted((12, 10, 10, 8)):
            raise ValueError("suit sizes must be one 12, two 10s and one 8")
        if self.starting_cash < self.ante:
            raise ValueError("starting cash must cover the ante")
        if self.ticks < 1:
            raise ValueError("need at least one tick of trading")

    @property
    def deck_size(self) -> int:
        return sum(self.suit_sizes)

    @property
    def ante(self) -> int:
        return self.pot // self.n_players

    @property
    def cards_per_player(self) -> int:
        return self.deck_size // self.n_players
