"""
How this file works
-------------------
CountingAgent: values each suit using ONLY the hand it was dealt.

1. Exact posterior over the 12 layouts from its dealt hand (inference.py).
2. Buy value and sell value per suit, including the majority bonus
   (valuation.py).
3. Take any price that beats its value by at least `take_edge` dollars:
   buy offers below buy value, sell into bids above sell value.
4. Otherwise quote: bid = buy value - margin, offer = sell value + margin.

It ignores everything other players do. That makes it the benchmark for
"how far can you get with just your own cards?"
"""

from __future__ import annotations

import math

import numpy as np

from figgie.agents.base import Agent
from figgie.agents.inference import initial_hand, posterior
from figgie.agents.valuation import suit_values
from figgie.engine import Action, Buy, Cancel, Observation, PostBid, PostOffer, Sell, Side, Suit


def opponent_sizes(obs: Observation) -> tuple[int, ...]:
    return tuple(c for p, c in enumerate(obs.card_counts) if p != obs.player)


def quote_actions(obs: Observation, bid: int | None, offer: int | None, suit: Suit) -> list[Action]:
    """Actions to show my bid/offer in a suit, skipping anything the engine would refuse.

    Rules this respects: a new quote must beat other players' best (or replace
    my own), I can't bid more cash than I have or offer what I don't hold,
    and I never cross my own quote or accidentally trade by crossing someone's.
    """
    out: list[Action] = []
    book = obs.book[suit]
    me = obs.player
    own_bid = book.bid.price if book.bid is not None and book.bid.player == me else None
    own_off = book.offer.price if book.offer is not None and book.offer.player == me else None
    other_bid = book.bid.price if book.bid is not None and own_bid is None else None
    other_off = book.offer.price if book.offer is not None and own_off is None else None
    if bid is not None and offer is not None:
        offer = max(offer, bid + 1)

    if bid is not None and 1 <= bid <= obs.cash:
        changed = bid != own_bid and (other_bid is None or bid > other_bid)
        crosses = other_off is not None and bid >= other_off
        if changed and not crosses:
            if own_off is not None and bid >= own_off:
                out.append(Cancel(suit, Side.OFFER))  # get my old offer out of the way
                own_off = None
            out.append(PostBid(suit, bid))
            own_bid = bid

    if offer is not None and offer >= 1 and obs.hand[suit] > 0:
        changed = offer != own_off and (other_off is None or offer < other_off)
        crosses = (other_bid is not None and offer <= other_bid) or (
            own_bid is not None and offer <= own_bid
        )
        if changed and not crosses:
            out.append(PostOffer(suit, offer))
    return out


def take_action(
    obs: Observation, buy_ref: np.ndarray, sell_ref: np.ndarray, edge: float
) -> Action | None:
    """Best single trade available against the book, if any beats our reference prices."""
    best: tuple[float, Action] | None = None
    for s in Suit:
        book = obs.book[s]
        o = book.offer
        if o is not None and o.player != obs.player and o.price <= obs.cash:
            gain = buy_ref[s] - o.price
            if gain >= edge and (best is None or gain > best[0]):
                best = (gain, Buy(s))
        b = book.bid
        if b is not None and b.player != obs.player and obs.hand[s] > 0:
            gain = b.price - sell_ref[s]
            if gain >= edge and (best is None or gain > best[0]):
                best = (gain, Sell(s))
    return best[1] if best else None


class CountingAgent(Agent):
    name = "counting"

    def __init__(self, margin: float = 2.0, take_edge: float = 0.5) -> None:
        self.margin = margin
        self.take_edge = take_edge

    def reset(self, player: int, config, rng) -> None:  # type: ignore[no-untyped-def]
        super().reset(player, config, rng)
        self._key: tuple[object, ...] | None = None
        self.buy_v = np.zeros(4)
        self.sell_v = np.zeros(4)

    def _refresh(self, obs: Observation) -> None:
        key = (len(obs.trades), obs.hand)
        if key == self._key:
            return
        self._key = key
        post = posterior(initial_hand(obs))
        self.buy_v, self.sell_v = suit_values(post, obs.hand, opponent_sizes(obs), obs.config)

    def act(self, obs: Observation) -> list[Action]:
        self._refresh(obs)
        take = take_action(obs, self.buy_v, self.sell_v, self.take_edge)
        if take is not None:
            return [take]
        actions: list[Action] = []
        for s in Suit:
            bid = math.floor(self.buy_v[s] - self.margin)
            offer = math.ceil(self.sell_v[s] + self.margin)
            actions += quote_actions(obs, bid if bid >= 1 else None, offer, s)
        return actions
