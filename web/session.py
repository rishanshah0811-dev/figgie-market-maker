"""
How this file works
-------------------
One round of Figgie with a human in seat 0 and three bots, with no networking.

The web server owns the clock: every tick it calls `bots_act()` then
`advance()`. Whenever a message arrives from the browser it calls
`human(msg)`. Both go through the same engine the simulator uses, so the
rules are identical.

`view()` is what the human may see right now: their hand and cash, the book,
the trade tape, card counts, and the clock. Nothing hidden.
`reveal()` is only sent after the bell: the layout, every hand, the payout
breakdown, and MyAgent's beliefs over time (the "why did it do that?" part).
"""

from __future__ import annotations

from typing import Any

import numpy as np

from figgie.agents import Agent, MyAgent, make_agent
from figgie.engine import (
    Action,
    Buy,
    Cancel,
    CancelAll,
    Game,
    GameConfig,
    PostBid,
    PostOffer,
    Sell,
    Side,
    Suit,
)

BOT_LABELS = {"my": "MyAgent", "counting": "Counter", "noise": "Noise", "random": "Random"}


class Session:
    def __init__(
        self,
        seed: int,
        bots: tuple[str, str, str] = ("my", "counting", "noise"),
        ticks: int = 240,
        tick_seconds: float = 0.5,
    ) -> None:
        self.seed = seed
        self.config = GameConfig(ticks=ticks)
        self.tick_seconds = tick_seconds
        deal_ss, order_ss, *agent_ss = np.random.SeedSequence(seed).spawn(5)
        self.game = Game.new(self.config, deal_ss)
        self.dealt = [tuple(h) for h in self.game.hands]
        self.order_rng = np.random.default_rng(order_ss)
        self.bots: dict[int, Agent] = {}
        self.names = ["You"]
        for seat, (spec, ss) in enumerate(zip(bots, agent_ss, strict=True), start=1):
            agent = make_agent(spec)
            agent.reset(seat, self.config, np.random.default_rng(ss))
            self.bots[seat] = agent
            self.names.append(BOT_LABELS.get(spec.split(":")[0], spec))
        self.last_error = ""

    # ------------------------------------------------------------- clock

    @property
    def over(self) -> bool:
        return self.game.is_over

    def bots_act(self) -> None:
        for seat in self.order_rng.permutation(list(self.bots)):
            s = int(seat)
            for action in self.bots[s].act(self.game.observe(s))[:8]:
                self.game.apply(s, action)

    def advance(self) -> None:
        self.game.advance_tick()

    # ------------------------------------------------------------- human

    def human(self, msg: dict[str, Any]) -> bool:
        """Apply one action from the browser. Returns True if accepted."""
        try:
            action = parse_action(msg)
        except (KeyError, ValueError, TypeError) as exc:
            self.last_error = f"bad message: {exc}"
            return False
        result = self.game.apply(0, action)
        self.last_error = "" if result.ok else result.reason
        return result.ok

    # -------------------------------------------------------------- views

    def view(self) -> dict[str, Any]:
        obs = self.game.observe(0)
        return {
            "type": "state",
            "tick": obs.tick,
            "ticks": self.config.ticks,
            "tick_seconds": self.tick_seconds,
            "names": self.names,
            "hand": list(obs.hand),
            "cash": obs.cash,
            "start_cash": self.config.starting_cash,
            "ante": self.config.ante,
            "card_counts": list(obs.card_counts),
            "book": [
                {
                    "bid": None
                    if b.bid is None
                    else {"price": b.bid.price, "player": b.bid.player},
                    "offer": None
                    if b.offer is None
                    else {"price": b.offer.price, "player": b.offer.player},
                }
                for b in obs.book
            ],
            "trades": [
                {
                    "tick": t.tick,
                    "suit": int(t.suit),
                    "price": t.price,
                    "buyer": t.buyer,
                    "seller": t.seller,
                    "aggressor": t.aggressor,
                }
                for t in obs.trades[-40:]
            ],
            "n_trades": len(obs.trades),
            "error": self.last_error,
        }

    def reveal(self) -> dict[str, Any]:
        s = self.game.settle()
        lay = s.layout
        out: dict[str, Any] = {
            "type": "reveal",
            "names": self.names,
            "seed": self.seed,
            "counts": list(lay.counts),
            "goal": int(lay.goal_suit),
            "long": int(lay.long_suit),
            "dealt": [list(h) for h in self.dealt],
            "final": [list(h) for h in self.game.hands],
            "goal_cards": list(s.goal_cards),
            "goal_payout": list(s.goal_payout),
            "bonus": [float(b) for b in s.bonus],
            "trading_pnl": list(s.trading_pnl),
            "profit": [float(p) for p in s.profit],
            "ticks": self.config.ticks,
            "agents": [],
        }
        for seat, agent in self.bots.items():
            if isinstance(agent, MyAgent):
                history = [(t, list(p)) for t, p in agent.history]
                history.append((self.config.ticks, [float(x) for x in agent.goal_p]))
                out["agents"].append(
                    {
                        "seat": seat,
                        "name": self.names[seat],
                        "history": history,
                        "p_informed": [float(x) for x in agent.p_informed],
                        "buy_value": [round(float(x), 2) for x in agent.buy_v],
                        "sell_value": [round(float(x), 2) for x in agent.sell_v],
                    }
                )
        return out


def parse_action(msg: dict[str, Any]) -> Action:
    kind = msg["action"]
    if kind == "cancel_all":
        return CancelAll()
    suit = Suit(int(msg["suit"]))
    if kind == "bid":
        return PostBid(suit, int(msg["price"]))
    if kind == "offer":
        return PostOffer(suit, int(msg["price"]))
    if kind == "buy":
        return Buy(suit)
    if kind == "sell":
        return Sell(suit)
    if kind == "cancel":
        return Cancel(suit, Side(msg["side"]))
    raise ValueError(f"unknown action {kind!r}")
