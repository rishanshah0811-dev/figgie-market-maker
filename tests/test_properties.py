"""Invariants that must hold in ANY game, checked on many random games."""

from fractions import Fraction

import numpy as np
from hypothesis import given, settings
from hypothesis import strategies as st

from figgie.engine import (
    Action,
    Buy,
    CancelAll,
    Game,
    GameConfig,
    PostBid,
    PostOffer,
    Sell,
    Suit,
)


def random_action(rng: np.random.Generator) -> Action:
    suit = Suit(int(rng.integers(4)))
    kind = int(rng.integers(5))
    price = int(rng.integers(0, 40))
    if kind == 0:
        return PostBid(suit, price)
    if kind == 1:
        return PostOffer(suit, price)
    if kind == 2:
        return Buy(suit)
    if kind == 3:
        return Sell(suit)
    return CancelAll()


@settings(max_examples=200, deadline=None)
@given(seed=st.integers(0, 2**32 - 1), n_players=st.sampled_from([4, 5]))
def test_money_and_cards_conserved(seed: int, n_players: int) -> None:
    cfg = GameConfig(n_players=n_players, ticks=60)
    game = Game.new(cfg, seed)
    rng = np.random.default_rng(seed)
    total_money = cfg.starting_cash * n_players
    counts = game.layout.counts
    while not game.is_over:
        for p in rng.permutation(n_players):
            game.apply(int(p), random_action(rng))
            assert sum(game.cash) + game.pot == total_money
            assert game.pot == cfg.pot
            assert min(game.cash) >= 0
            assert min(min(h) for h in game.hands) >= 0
            assert tuple(sum(col) for col in zip(*game.hands, strict=True)) == counts
        game.advance_tick()
    s = game.settle()
    assert sum(s.final_cash) == total_money
    assert sum(s.profit) == 0
    assert sum(s.goal_payout) + sum(s.bonus) == cfg.pot
    assert all(isinstance(b, Fraction) for b in s.bonus)
    assert sum(s.trading_pnl) == 0
