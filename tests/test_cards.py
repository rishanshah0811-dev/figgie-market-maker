from collections import Counter

import numpy as np

from figgie.engine import GameConfig, Layout, Suit, all_layouts, deal


def test_twelve_layouts() -> None:
    layouts = all_layouts()
    assert len(layouts) == 12
    assert len(set(layouts)) == 12
    for lay in layouts:
        assert sorted(lay.counts) == [8, 10, 10, 12]


def test_goal_is_same_colour_as_long_suit() -> None:
    assert Layout(Suit.SPADES, Suit.HEARTS).goal_suit is Suit.CLUBS
    assert Layout(Suit.CLUBS, Suit.HEARTS).goal_suit is Suit.SPADES
    assert Layout(Suit.HEARTS, Suit.SPADES).goal_suit is Suit.DIAMONDS
    assert Layout(Suit.DIAMONDS, Suit.SPADES).goal_suit is Suit.HEARTS


def test_goal_suit_has_8_or_10_cards() -> None:
    assert {lay.goal_count for lay in all_layouts()} == {8, 10}
    # Goal is the 8 exactly when the short suit is the long suit's partner.
    assert Layout(Suit.SPADES, Suit.CLUBS).goal_count == 8
    assert Layout(Suit.SPADES, Suit.HEARTS).goal_count == 10


def test_deal_shapes_and_totals() -> None:
    for n in (4, 5):
        cfg = GameConfig(n_players=n)
        for seed in range(50):
            layout, hands = deal(cfg, np.random.default_rng(seed))
            assert len(hands) == n
            assert all(sum(h) == cfg.cards_per_player for h in hands)
            assert tuple(sum(col) for col in zip(*hands, strict=True)) == layout.counts


def test_deal_is_deterministic_per_seed() -> None:
    cfg = GameConfig()
    assert deal(cfg, np.random.default_rng(7)) == deal(cfg, np.random.default_rng(7))
    assert deal(cfg, np.random.default_rng(7)) != deal(cfg, np.random.default_rng(8))


def test_layouts_roughly_uniform() -> None:
    cfg = GameConfig()
    n = 12_000
    seen = Counter(deal(cfg, np.random.default_rng(s))[0] for s in range(n))
    assert set(seen) == set(all_layouts())
    # Each should be ~1000; 4 standard deviations is ~120.
    assert all(abs(v - n / 12) < 130 for v in seen.values())
