"""
How this file works
-------------------
Reading other players: what their prices reveal about the deck.

THE SIGNAL. Every time a player bids on a suit (or buys at a price), they
show they'd pay at least that much. Every offer (or sale) shows they'd
accept that little. For each opponent and suit we remember:
  - their highest bid so far   (0 if they've never bid)
  - their lowest offer so far  (0 if they've never offered)
An informed player bids high on the suit they think is the goal and offers
low on suits they think are worthless.

THE MODEL. Each suit has a role in each layout (goal / 12-suit / other).
From practice games we measured P(highest-bid bucket | role, type) and
P(lowest-offer bucket | role, type), where type is "informed" (prices
come from its cards), "noise" (casual $4-$11 prices) or "random" (any
price). We don't know anyone's type, so for each opponent j we average over
all three (a mixture):

  P(j's prices | layout) = sum over types t of P(t) * P(prices | layout, t)

The noise and random tables hardly change between layouts, so a random player ends up
moving our beliefs very little. That happens automatically, not as a
hand-made rule. Each player's log-likelihood is scaled by w < 1 so
correlated evidence doesn't make us overconfident.

Adverse selection hooks in through `informed_logit`: when someone picks off
my quote, the agent raises its belief that that player is informed.

Tables are fitted by `python -m figgie.analysis.fit_likelihood`.
"""

from __future__ import annotations

import json
from functools import cache
from pathlib import Path

import numpy as np

from figgie.agents.inference import LAYOUTS
from figgie.engine import Observation, Trade

MODEL_PATH = Path(__file__).with_name("reveal_model.json")
EDGES = (2, 4, 6, 8, 10, 13)  # bucket 0 = never; 1: $1-2, 2: $3-4, ... 7: $14+
N_BUCKETS = len(EDGES) + 2
TYPES = ("noise", "random", "informed")  # behaviour styles in the mixture
INFORMED = 2
SIDES = ("bid", "offer")
N_ROLES = 3

ROLE = np.full((len(LAYOUTS), 4), 2, dtype=np.int64)  # ROLE[layout, suit]
for _i, _lay in enumerate(LAYOUTS):
    ROLE[_i, _lay.goal_suit] = 0
    ROLE[_i, _lay.long_suit] = 1


def bucket(price: int) -> int:
    if price <= 0:
        return 0
    for b, edge in enumerate(EDGES, start=1):
        if price <= edge:
            return b
    return N_BUCKETS - 1


class RevealTracker:
    """Highest bid and lowest offer each player has shown in each suit."""

    def __init__(self, n_players: int) -> None:
        self.max_bid = np.zeros((n_players, 4), dtype=np.int64)
        self.min_offer = np.zeros((n_players, 4), dtype=np.int64)  # 0 = never offered
        self.version = 0

    def _bid(self, p: int, s: int, price: int) -> None:
        if price > self.max_bid[p, s]:
            self.max_bid[p, s] = price
            self.version += 1

    def _offer(self, p: int, s: int, price: int) -> None:
        if self.min_offer[p, s] == 0 or price < self.min_offer[p, s]:
            self.min_offer[p, s] = price
            self.version += 1

    def see_book(self, obs: Observation) -> None:
        for s, view in enumerate(obs.book):
            if view.bid is not None:
                self._bid(view.bid.player, s, view.bid.price)
            if view.offer is not None:
                self._offer(view.offer.player, s, view.offer.price)

    def see_trade(self, t: Trade) -> None:
        # Both sides showed a price: the buyer would pay it, the seller accept it.
        self._bid(t.buyer, t.suit, t.price)
        self._offer(t.seller, t.suit, t.price)

    def buckets(self) -> tuple[np.ndarray, np.ndarray]:
        vb = np.vectorize(bucket)
        return vb(self.max_bid), vb(self.min_offer)


def fit_table(counts: np.ndarray, smoothing: float = 1.0) -> np.ndarray:
    """counts (types, sides, roles, buckets) -> log P(bucket | type, side, role)."""
    c = counts + smoothing
    return np.log(c / c.sum(axis=-1, keepdims=True))


@cache
def load_log_table(path: Path = MODEL_PATH) -> np.ndarray:
    table = np.array(json.loads(path.read_text())["log_p"], dtype=float)
    if table.shape != (len(TYPES), len(SIDES), N_ROLES, N_BUCKETS):
        raise ValueError("reveal model has the wrong shape; refit it")
    table.setflags(write=False)
    return table


def _logsumexp(a: np.ndarray, axis: int) -> np.ndarray:
    """log(sum(exp(a))) along an axis, computed without overflow."""
    m = np.max(a, axis=axis, keepdims=True)
    return np.asarray(np.squeeze(m + np.log(np.sum(np.exp(a - m), axis=axis, keepdims=True)), axis))


def player_loglik(bid_b: np.ndarray, off_b: np.ndarray, log_table: np.ndarray) -> np.ndarray:
    """log P(one player's 4 bid + 4 offer buckets | layout, type) -> (types, 12)."""
    # log_table[type, side, ROLE[layout, suit], bucket[suit]] summed over suits.
    bid_part = log_table[:, 0, ROLE, bid_b[None, :]]  # (types, 12, 4)
    off_part = log_table[:, 1, ROLE, off_b[None, :]]
    return np.asarray((bid_part + off_part).sum(axis=-1))


def layout_loglik(
    tracker: RevealTracker,
    me: int,
    informed_logit: np.ndarray,
    log_table: np.ndarray,
    w: float,
) -> tuple[np.ndarray, np.ndarray]:
    """Total log-likelihood per layout, and each player's P(informed | data).

    Returns (loglik (12,), p_informed (n_players,)).
    """
    bid_b, off_b = tracker.buckets()
    n = bid_b.shape[0]
    total = np.zeros(len(LAYOUTS))
    p_inf = np.zeros(n)
    for j in range(n):
        if j == me:
            continue
        ll = w * player_loglik(bid_b[j], off_b[j], log_table)  # (types, 12)
        logits = np.array([0.0, 0.0, informed_logit[j]])
        log_prior = logits - _logsumexp(logits, axis=0)
        joint = ll + log_prior[:, None]  # (types, layouts)
        mix = _logsumexp(joint, axis=0)
        total += mix - mix.max()
        # P(informed | data) averaging over layouts (for display and diagnostics).
        flat = joint - joint.max()
        p_inf[j] = float(np.exp(flat[INFORMED]).sum() / np.exp(flat).sum())
    return total, p_inf
