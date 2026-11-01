from fractions import Fraction
from itertools import permutations
from math import comb

import numpy as np
import pytest

from figgie.agents.inference import (
    LAYOUTS,
    expected_suit_sizes,
    goal_probs,
    hand_weight,
    initial_hand,
    posterior,
    posterior_exact,
)
from figgie.engine import Buy, Game, GameConfig, Layout, PostBid, PostOffer, Sell, Suit


def exact_goal(hand: tuple[int, int, int, int]) -> list[Fraction]:
    p = posterior_exact(hand)
    return [
        sum((x for x, lay in zip(p, LAYOUTS, strict=True) if lay.goal_suit == s), Fraction(0))
        for s in Suit
    ]


def test_ten_spades_by_hand() -> None:
    # Spades=12 layouts: C(12,10)=66 ways each, 3 layouts -> 198.
    # Spades=10 layouts: C(10,10)=1 way each, 6 layouts -> 6.  Spades=8: impossible.
    # P(spades is the 12) = 198/204 = 33/34, so P(clubs is goal) = 33/34.
    assert exact_goal((10, 0, 0, 0)) == [
        Fraction(2, 204),
        Fraction(198, 204),
        Fraction(2, 204),
        Fraction(2, 204),
    ]


def test_four_two_two_two_by_hand() -> None:
    s12 = comb(12, 4) * comb(8, 2) * comb(10, 2) ** 2  # spades is the 12 (x3 layouts)
    s10 = comb(10, 4) * comb(12, 2) * comb(8, 2) * comb(10, 2)  # spades is a 10 (x6)
    s8 = comb(8, 4) * comb(12, 2) * comb(10, 2) ** 2  # spades is the 8 (x3)
    total = 3 * s12 + 6 * s10 + 3 * s8
    assert total == 217_047_600
    assert exact_goal((4, 2, 2, 2))[Suit.CLUBS] == Fraction(3 * s12, total) == Fraction(45, 116)


def test_impossible_layouts_get_zero() -> None:
    p = posterior_exact((0, 0, 0, 9))
    for x, lay in zip(p, LAYOUTS, strict=True):
        if lay.counts[Suit.DIAMONDS] == 8:
            assert x == 0


def test_hand_weight_zero_when_too_many() -> None:
    assert hand_weight((9, 1, 0, 0), Layout(Suit.CLUBS, Suit.SPADES)) == 0


def test_impossible_hand_raises() -> None:
    with pytest.raises(ValueError):
        posterior_exact((13, 0, 0, 0))


def test_uniform_hand_gives_uniform_goal() -> None:
    # 5-player hand of 8: 2 of each suit tells you nothing about which is goal.
    assert exact_goal((2, 2, 2, 2)) == [Fraction(1, 4)] * 4


def test_symmetry_under_suit_relabelling() -> None:
    hand = (5, 3, 1, 1)
    base = goal_probs(posterior(hand))
    # Swapping the two black suits swaps their goal probabilities.
    swapped = goal_probs(posterior((3, 5, 1, 1)))
    assert swapped[0] == pytest.approx(base[1]) and swapped[1] == pytest.approx(base[0])
    # Swapping colours (S<->H, C<->D) keeps the colour-pairing structure.
    colour = goal_probs(posterior((1, 1, 5, 3)))
    assert colour == pytest.approx(base[[2, 3, 0, 1]])


def test_posterior_sums_to_one_for_every_hand() -> None:
    seen = set()
    for a in range(11):
        for b in range(11 - a):
            for c in range(11 - a - b):
                hand = (a, b, c, 10 - a - b - c)
                if max(hand) > 12:
                    continue
                for perm in set(permutations(hand)):
                    seen.add(perm)
    for hand in seen:
        if any(hand_weight(hand, lay) for lay in LAYOUTS):  # type: ignore[arg-type]
            assert sum(posterior_exact(hand)) == 1  # type: ignore[arg-type]
            assert goal_probs(posterior(hand)).sum() == pytest.approx(1)  # type: ignore[arg-type]


def test_expected_sizes_sum_to_forty() -> None:
    assert expected_suit_sizes(posterior((4, 2, 2, 2))).sum() == pytest.approx(40)
    # Holding 4 spades makes spades look bigger than average (10).
    assert expected_suit_sizes(posterior((4, 2, 2, 2)))[0] > 10


def test_initial_hand_undoes_own_trades() -> None:
    lay = Layout(Suit.SPADES, Suit.DIAMONDS)
    dealt = [(2, 4, 2, 2), (3, 3, 2, 2), (3, 2, 3, 2), (4, 1, 3, 2)]
    g = Game(GameConfig(), lay, dealt)
    g.apply(0, PostBid(Suit.HEARTS, 5))
    g.apply(1, Sell(Suit.HEARTS))  # 0 buys a heart
    g.apply(2, PostOffer(Suit.CLUBS, 9))
    g.apply(0, Buy(Suit.CLUBS))  # 0 buys a club
    g.apply(3, PostBid(Suit.SPADES, 4))
    g.apply(0, Sell(Suit.SPADES))  # 0 sells a spade
    obs = g.observe(0)
    assert obs.hand == (1, 5, 3, 2)
    assert initial_hand(obs) == dealt[0]
    assert initial_hand(g.observe(2)) == dealt[2]


def test_posterior_is_cached_and_read_only() -> None:
    p = posterior((4, 2, 2, 2))
    assert p is posterior((4, 2, 2, 2))
    with pytest.raises(ValueError):
        p[0] = 1.0
    assert isinstance(p, np.ndarray)
