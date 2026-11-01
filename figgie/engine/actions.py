"""
How this file works
-------------------
The only things a player can *do*. Agents return a list of these each tick.

- PostBid / PostOffer: put a price on the table.
- Buy: lift the best offer (pay their price).  Sell: hit the best bid.
- Cancel: pull your own quote.  CancelAll: pull all of them.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from figgie.engine.cards import Suit


class Side(Enum):
    BID = "bid"
    OFFER = "offer"


@dataclass(frozen=True)
class PostBid:
    suit: Suit
    price: int


@dataclass(frozen=True)
class PostOffer:
    suit: Suit
    price: int


@dataclass(frozen=True)
class Buy:
    suit: Suit


@dataclass(frozen=True)
class Sell:
    suit: Suit


@dataclass(frozen=True)
class Cancel:
    suit: Suit
    side: Side


@dataclass(frozen=True)
class CancelAll:
    pass


Action = PostBid | PostOffer | Buy | Sell | Cancel | CancelAll
