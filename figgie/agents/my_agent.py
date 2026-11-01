"""
How this file works
-------------------
MyAgent: a Bayesian market maker. Each part below can be switched off for
ablation tests.

1. BELIEFS (always on): exact posterior over the 12 layouts from my dealt hand.

2. PUBLIC INFO (`public_info`): opponents' prices are evidence. reveal_model.py
   tracks each opponent's highest bid and lowest offer per suit, and scores
   every layout with a mixture model that also works out *who* is informed.
   posterior ∝ P(layout | my hand) × P(their prices | layout).

3. QUOTING: fair value per suit = buy/sell value including the majority bonus
   (valuation.py). Quote bid = value - half_spread, offer = value + half_spread,
   where half_spread = base + unc_k * sd and sd = $10 * sqrt(p(1-p)) is how
   uncertain that suit's payout is. Less sure means quote wider.
   Take any price that beats value by `take_edge`.

4. INVENTORY SKEW (`inventory_skew`), the Avellaneda-Stoikov idea: if I hold
   more of a suit than my fair share, shift both quotes down by
   gamma * excess * sd, so I sell it more readily and buy less of it. The
   more uncertain the suit, the harder the push.

5. ADVERSE SELECTION (`adverse_selection`): when someone trades against MY
   resting quote, they chose to. Maybe they know something. I (a) raise my
   belief that they're informed (their prices then count for more), and
   (b) widen my spread in that suit by `as_widen` for `as_ticks` ticks.

`history` records (tick, goal-suit probabilities) whenever beliefs change,
for the web demo's live chart.
"""

from __future__ import annotations

import math

import numpy as np

from figgie.agents.base import Agent
from figgie.agents.counting import opponent_sizes, quote_actions, take_action
from figgie.agents.inference import COUNTS, LAYOUTS, goal_probs, initial_hand, posterior
from figgie.agents.reveal_model import RevealTracker, layout_loglik, load_log_table
from figgie.agents.valuation import suit_values
from figgie.engine import Action, GameConfig, Observation, Suit


class MyAgent(Agent):
    name = "my"

    def __init__(
        self,
        public_info: bool = True,
        inventory_skew: bool = True,
        adverse_selection: bool = True,
        w: float = 0.5,
        base_half_spread: float = 1.0,
        unc_k: float = 0.2,
        take_edge: float = 0.5,
        gamma: float = 0.1,
        as_boost: float = 0.25,
        as_widen: float = 1.0,
        as_ticks: int = 20,
    ) -> None:
        self.public_info = public_info
        self.inventory_skew = inventory_skew
        self.adverse_selection = adverse_selection
        self.w = w
        self.base_half_spread = base_half_spread
        self.unc_k = unc_k
        self.take_edge = take_edge
        self.gamma = gamma
        self.as_boost = as_boost
        self.as_widen = as_widen
        self.as_ticks = as_ticks

    def reset(self, player: int, config: GameConfig, rng: np.random.Generator) -> None:
        super().reset(player, config, rng)
        self._seen = 0
        self._dealt: tuple[int, int, int, int] | None = None
        self._log_table = load_log_table() if self.public_info else None
        self.tracker = RevealTracker(config.n_players)
        self.informed_logit = np.zeros(config.n_players)  # log-odds each player is informed
        self._key: tuple[object, ...] | None = None
        self._widen_until = [-1, -1, -1, -1]
        self.post = np.full(len(LAYOUTS), 1 / len(LAYOUTS))
        self.goal_p = np.full(4, 0.25)
        self.p_informed = np.full(config.n_players, 0.5)
        self.buy_v = np.zeros(4)
        self.sell_v = np.zeros(4)
        self.history: list[tuple[int, tuple[float, ...]]] = []

    # --------------------------------------------------------------- beliefs

    def _update(self, obs: Observation) -> None:
        if self._dealt is None:
            self._dealt = initial_hand(obs)
        for t in obs.trades[self._seen :]:
            self.tracker.see_trade(t)
            picked_off = t.aggressor != self.player and self.player in (t.buyer, t.seller)
            if self.adverse_selection and picked_off:
                self._widen_until[t.suit] = t.tick + self.as_ticks
                self.informed_logit[t.aggressor] += self.as_boost
                self.tracker.version += 1
        self._seen = len(obs.trades)
        self.tracker.see_book(obs)

        key = (len(obs.trades), obs.hand, self.tracker.version if self.public_info else 0)
        if key == self._key:
            return
        self._key = key
        with np.errstate(divide="ignore"):
            logp = np.log(posterior(self._dealt))
        if self._log_table is not None:
            ll, self.p_informed = layout_loglik(
                self.tracker, self.player, self.informed_logit, self._log_table, self.w
            )
            logp = logp + ll
        logp -= float(np.max(logp[np.isfinite(logp)]))
        p = np.exp(logp)
        self.post = p / p.sum()
        self.goal_p = goal_probs(self.post)
        self.buy_v, self.sell_v = suit_values(self.post, obs.hand, opponent_sizes(obs), obs.config)
        self.history.append((obs.tick, tuple(float(x) for x in self.goal_p)))

    # --------------------------------------------------------------- quoting

    def _reference_prices(self, obs: Observation) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        p = self.goal_p
        sd = obs.config.goal_card_value * np.sqrt(p * (1 - p))
        half = self.base_half_spread + self.unc_k * sd
        for s in range(4):
            if obs.tick < self._widen_until[s]:
                half[s] += self.as_widen
        skew = np.zeros(4)
        if self.inventory_skew:
            fair_share = obs.config.cards_per_player * (self.post @ COUNTS) / obs.config.deck_size
            skew = self.gamma * (np.array(obs.hand) - fair_share) * sd
        return self.buy_v - skew, self.sell_v - skew, half

    def act(self, obs: Observation) -> list[Action]:
        self._update(obs)
        buy_ref, sell_ref, half = self._reference_prices(obs)
        take = take_action(obs, buy_ref, sell_ref, self.take_edge)
        if take is not None:
            return [take]
        actions: list[Action] = []
        for s in Suit:
            bid = math.floor(buy_ref[s] - half[s])
            offer = max(math.ceil(sell_ref[s] + half[s]), bid + 1, 1)
            actions += quote_actions(obs, bid if bid >= 1 else None, offer, s)
        return actions
