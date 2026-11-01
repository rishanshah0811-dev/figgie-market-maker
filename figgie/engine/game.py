"""
How this file works
-------------------
`Game` holds the full hidden state of one round and enforces every rule.

1. Setup: deal from a seed (or build an exact state for tests). Each player
   pays the ante into the pot.
2. Trading: `apply(player, action)` checks the action is legal, updates the
   book, and executes a trade when a buyer and seller meet. After ANY trade,
   every quote in every suit is wiped (official rule). Illegal actions are
   rejected with a reason, never crash the game.
3. Settlement: `settle()` pays $10 per goal card, then splits the leftover
   pot between whoever holds the most goal cards.

Money rules: cash never goes below zero (you can't bid more than you have)
and you can't offer or sell a suit you hold none of (no shorting).
Settlement uses exact fractions so a $100 bonus split three ways adds back
up to exactly $100.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction

import numpy as np

from figgie.engine.actions import (
    Action,
    Buy,
    Cancel,
    CancelAll,
    PostBid,
    PostOffer,
    Sell,
    Side,
)
from figgie.engine.cards import Hand, Layout, Suit, deal
from figgie.engine.config import GameConfig
from figgie.engine.observation import BookView, Observation, Quote, Trade


@dataclass(frozen=True)
class ActionResult:
    ok: bool
    reason: str = ""
    trade: Trade | None = None


@dataclass(frozen=True)
class Settlement:
    layout: Layout
    goal_cards: tuple[int, ...]  # goal-suit cards each player ends with
    goal_payout: tuple[int, ...]  # $10 x goal cards
    bonus: tuple[Fraction, ...]  # share of the leftover pot
    trading_pnl: tuple[int, ...]  # cash gained or lost by trading
    final_cash: tuple[Fraction, ...]
    profit: tuple[Fraction, ...]  # final cash minus starting cash


class Game:
    def __init__(self, config: GameConfig, layout: Layout, hands: list[Hand]) -> None:
        if len(hands) != config.n_players:
            raise ValueError("one hand per player")
        if [sum(col) for col in zip(*hands, strict=True)] != list(layout.counts):
            raise ValueError("hands must add up to the layout")
        self.config = config
        self.layout = layout
        self.hands: list[list[int]] = [list(h) for h in hands]
        self.cash: list[int] = [config.starting_cash - config.ante] * config.n_players
        self.pot = config.ante * config.n_players
        self.tick = 0
        self.trades: list[Trade] = []
        self._trades_view: tuple[Trade, ...] = ()
        self.bids: list[Quote | None] = [None] * 4
        self.offers: list[Quote | None] = [None] * 4
        self.rejections = 0

    @classmethod
    def new(cls, config: GameConfig, seed: int | np.random.SeedSequence) -> Game:
        layout, hands = deal(config, np.random.default_rng(seed))
        return cls(config, layout, hands)

    # ---------------------------------------------------------------- views

    def observe(self, player: int) -> Observation:
        h = self.hands[player]
        return Observation(
            config=self.config,
            player=player,
            tick=self.tick,
            hand=(h[0], h[1], h[2], h[3]),
            cash=self.cash[player],
            card_counts=tuple(sum(hand) for hand in self.hands),
            book=(
                BookView(self.bids[0], self.offers[0]),
                BookView(self.bids[1], self.offers[1]),
                BookView(self.bids[2], self.offers[2]),
                BookView(self.bids[3], self.offers[3]),
            ),
            trades=self._trades_view,
        )

    @property
    def is_over(self) -> bool:
        return self.tick >= self.config.ticks

    def advance_tick(self) -> None:
        self.tick += 1

    # -------------------------------------------------------------- actions

    def apply(self, player: int, action: Action) -> ActionResult:
        if self.is_over:
            return self._reject("trading is over")
        match action:
            case PostBid(suit, price):
                return self._post_bid(player, suit, price)
            case PostOffer(suit, price):
                return self._post_offer(player, suit, price)
            case Buy(suit):
                return self._buy(player, suit)
            case Sell(suit):
                return self._sell(player, suit)
            case Cancel(suit, side):
                book = self.bids if side is Side.BID else self.offers
                q = book[suit]
                if q is None or q.player != player:
                    return self._reject("no quote of yours to cancel")
                book[suit] = None
                return ActionResult(True)
            case CancelAll():
                for s in range(4):
                    if (b := self.bids[s]) is not None and b.player == player:
                        self.bids[s] = None
                    if (o := self.offers[s]) is not None and o.player == player:
                        self.offers[s] = None
                return ActionResult(True)
        return self._reject("unknown action")

    def _post_bid(self, player: int, suit: Suit, price: int) -> ActionResult:
        if price < 1:
            return self._reject("price must be at least $1")
        if price > self.cash[player]:
            return self._reject("not enough cash")
        offer = self.offers[suit]
        if offer is not None and price >= offer.price:
            # Bidding through the offer = buying at the offer's price.
            return self._buy(player, suit)
        bid = self.bids[suit]
        if bid is not None and bid.player != player and price <= bid.price:
            return self._reject("bid must beat the current best bid")
        self.bids[suit] = Quote(player, price)
        return ActionResult(True)

    def _post_offer(self, player: int, suit: Suit, price: int) -> ActionResult:
        if price < 1:
            return self._reject("price must be at least $1")
        if self.hands[player][suit] < 1:
            return self._reject("can't offer a suit you don't hold")
        bid = self.bids[suit]
        if bid is not None and price <= bid.price:
            return self._sell(player, suit)
        offer = self.offers[suit]
        if offer is not None and offer.player != player and price >= offer.price:
            return self._reject("offer must beat the current best offer")
        self.offers[suit] = Quote(player, price)
        return ActionResult(True)

    def _buy(self, player: int, suit: Suit) -> ActionResult:
        offer = self.offers[suit]
        if offer is None:
            return self._reject("no offer to buy from")
        if offer.player == player:
            return self._reject("can't trade with yourself")
        if self.cash[player] < offer.price:
            return self._reject("not enough cash")
        return self._execute(suit, offer.price, buyer=player, seller=offer.player, aggressor=player)

    def _sell(self, player: int, suit: Suit) -> ActionResult:
        bid = self.bids[suit]
        if bid is None:
            return self._reject("no bid to sell to")
        if bid.player == player:
            return self._reject("can't trade with yourself")
        if self.hands[player][suit] < 1:
            return self._reject("can't sell a suit you don't hold")
        return self._execute(suit, bid.price, buyer=bid.player, seller=player, aggressor=player)

    def _execute(
        self, suit: Suit, price: int, *, buyer: int, seller: int, aggressor: int
    ) -> ActionResult:
        # Re-check the resting side too, so state can never go invalid.
        if self.cash[buyer] < price or self.hands[seller][suit] < 1:
            return self._reject("counterparty can no longer trade")
        self.cash[buyer] -= price
        self.cash[seller] += price
        self.hands[buyer][suit] += 1
        self.hands[seller][suit] -= 1
        trade = Trade(self.tick, suit, price, buyer, seller, aggressor)
        self.trades.append(trade)
        self._trades_view = tuple(self.trades)
        # Official rule: any trade clears every quote in every suit.
        self.bids = [None] * 4
        self.offers = [None] * 4
        return ActionResult(True, trade=trade)

    def _reject(self, reason: str) -> ActionResult:
        self.rejections += 1
        return ActionResult(False, reason)

    # ----------------------------------------------------------- settlement

    def settle(self) -> Settlement:
        cfg = self.config
        goal = self.layout.goal_suit
        goal_cards = tuple(h[goal] for h in self.hands)
        goal_payout = tuple(cfg.goal_card_value * g for g in goal_cards)
        leftover = self.pot - sum(goal_payout)
        best = max(goal_cards)
        winners = [p for p, g in enumerate(goal_cards) if g == best]
        bonus = tuple(
            Fraction(leftover, len(winners)) if p in winners else Fraction(0)
            for p in range(cfg.n_players)
        )
        start_trading_cash = cfg.starting_cash - cfg.ante
        trading_pnl = tuple(c - start_trading_cash for c in self.cash)
        final_cash = tuple(self.cash[p] + goal_payout[p] + bonus[p] for p in range(cfg.n_players))
        profit = tuple(fc - cfg.starting_cash for fc in final_cash)
        return Settlement(
            self.layout, goal_cards, goal_payout, bonus, trading_pnl, final_cash, profit
        )
