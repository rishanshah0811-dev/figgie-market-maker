"""
How this file works
-------------------
Two dumb bots, used as yardsticks.

RandomAgent: on about 1 tick in 4 it picks uniformly among the actions that
are legal right now (bid, offer, buy, sell) with a random price from $1 to
$20. It knows nothing, so on average it should make $0 against copies of
itself. If it doesn't, the engine or simulator has a bug.

NoiseTrader: like a casual player. It quotes bids around $4 to $7 and offers
around $8 to $11, and takes prices that look cheap (offers of $10 or less,
bids of $5 or more). Its prices are sensible but ignore its own cards.
"""

from __future__ import annotations

from figgie.agents.base import Agent
from figgie.engine import Action, Buy, Observation, PostBid, PostOffer, Sell, Suit


def _legal_takes(obs: Observation, suit: Suit) -> tuple[bool, bool]:
    """Can I buy from the best offer / sell to the best bid in this suit?"""
    book = obs.book[suit]
    can_buy = (
        book.offer is not None and book.offer.player != obs.player and obs.cash >= book.offer.price
    )
    can_sell = book.bid is not None and book.bid.player != obs.player and obs.hand[suit] > 0
    return can_buy, can_sell


class RandomAgent(Agent):
    name = "random"

    def __init__(self, act_prob: float = 0.25, max_price: int = 20) -> None:
        self.act_prob = act_prob
        self.max_price = max_price

    def act(self, obs: Observation) -> list[Action]:
        if self.rng.random() >= self.act_prob:
            return []
        suit = Suit(int(self.rng.integers(4)))
        can_buy, can_sell = _legal_takes(obs, suit)
        options: list[Action] = []
        if obs.cash >= 1:
            options.append(
                PostBid(suit, int(self.rng.integers(1, min(self.max_price, obs.cash) + 1)))
            )
        if obs.hand[suit] > 0:
            options.append(PostOffer(suit, int(self.rng.integers(1, self.max_price + 1))))
        if can_buy:
            options.append(Buy(suit))
        if can_sell:
            options.append(Sell(suit))
        if not options:
            return []
        return [options[int(self.rng.integers(len(options)))]]


class NoiseTrader(Agent):
    name = "noise"

    def __init__(self, act_prob: float = 0.2) -> None:
        self.act_prob = act_prob

    def act(self, obs: Observation) -> list[Action]:
        if self.rng.random() >= self.act_prob:
            return []
        suit = Suit(int(self.rng.integers(4)))
        book = obs.book[suit]
        can_buy, can_sell = _legal_takes(obs, suit)
        if self.rng.random() < 0.5:
            if can_buy and book.offer is not None and book.offer.price <= 10:
                return [Buy(suit)]
            if can_sell and book.bid is not None and book.bid.price >= 5:
                return [Sell(suit)]
        if self.rng.random() < 0.5:
            price = int(self.rng.integers(4, 8))
            return [PostBid(suit, price)] if obs.cash >= price else []
        if obs.hand[suit] > 0:
            return [PostOffer(suit, int(self.rng.integers(8, 12)))]
        return []
