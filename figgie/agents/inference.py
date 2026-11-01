"""
How this file works
-------------------
Exact Bayesian inference about the hidden deck, from your own hand.

There are only 12 possible layouts. Before looking at your cards, each is
equally likely (1/12). Bayes' rule says

    P(layout | hand) = P(hand | layout) * P(layout) / P(hand)

P(hand | layout) is the multivariate hypergeometric probability: the number
of ways to pick your exact hand from that deck, divided by the number of
ways to pick any hand of that size:

    P(hand | layout) = C(n_S, h_S) * C(n_C, h_C) * C(n_H, h_H) * C(n_D, h_D) / C(40, 10)

where n_s is the suit's size in that layout and h_s is how many you hold.
C(40, 10) and the 1/12 prior are the same for every layout, so they cancel
when we normalise. The posterior is just "product of binomials", scaled to
sum to 1. We do the arithmetic in whole numbers, so it's exact.

The goal suit is the 12-suit's partner, so P(goal = g) adds up the
posterior of every layout whose goal is g.

`initial_hand` rebuilds the hand you were dealt from your current hand and
your own trades. That matters because buying a spade doesn't make spades
more likely to be the long suit. Only the deal tells you about the deck.
"""

from __future__ import annotations

from fractions import Fraction
from functools import cache
from math import comb

import numpy as np

from figgie.engine import Hand, Layout, Observation, Suit, all_layouts

LAYOUTS: tuple[Layout, ...] = all_layouts()
# GOAL_MATRIX[i, s] = 1 if layout i has goal suit s. Posterior @ GOAL_MATRIX = P(goal).
GOAL_MATRIX = np.zeros((len(LAYOUTS), 4))
for _i, _lay in enumerate(LAYOUTS):
    GOAL_MATRIX[_i, _lay.goal_suit] = 1.0
COUNTS = np.array([lay.counts for lay in LAYOUTS], dtype=float)  # (12, 4)


def hand_weight(hand: Hand, layout: Layout) -> int:
    """Number of ways to be dealt `hand` from this layout (unnormalised likelihood)."""
    w = 1
    for n, h in zip(layout.counts, hand, strict=True):
        w *= comb(n, h)  # comb(n, h) is 0 when h > n: that layout is impossible
    return w


def posterior_exact(hand: Hand) -> tuple[Fraction, ...]:
    """P(layout | hand) for every layout, as exact fractions (order = LAYOUTS)."""
    weights = [hand_weight(hand, lay) for lay in LAYOUTS]
    total = sum(weights)
    if total == 0:
        raise ValueError(f"hand {hand} is impossible under every layout")
    return tuple(Fraction(w, total) for w in weights)


@cache
def posterior(hand: Hand) -> np.ndarray:
    """Same as posterior_exact, as floats. Cached: there are few distinct hands."""
    p = np.array([float(x) for x in posterior_exact(hand)])
    p.setflags(write=False)
    return p


def goal_probs(layout_posterior: np.ndarray) -> np.ndarray:
    """P(goal suit = s) for s in spades, clubs, hearts, diamonds."""
    return np.asarray(layout_posterior @ GOAL_MATRIX)


def expected_suit_sizes(layout_posterior: np.ndarray) -> np.ndarray:
    """Expected number of cards in each suit in the whole deck."""
    return np.asarray(layout_posterior @ COUNTS)


def initial_hand(obs: Observation) -> Hand:
    """Undo my own trades to recover the hand I was dealt."""
    h = list(obs.hand)
    for t in obs.trades:
        if t.buyer == obs.player:
            h[t.suit] -= 1
        elif t.seller == obs.player:
            h[t.suit] += 1
    return (h[0], h[1], h[2], h[3])


def most_likely_goal(hand: Hand) -> Suit:
    return Suit(int(np.argmax(goal_probs(posterior(hand)))))
