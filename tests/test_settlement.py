from fractions import Fraction

from figgie.engine import Game, GameConfig, Layout, PostBid, Sell, Suit


def test_lesson_example(game: Game) -> None:
    # Clubs are the goal (10 cards). Clubs held: 4, 3, 2, 1. Bonus = $100.
    s = game.settle()
    assert s.goal_cards == (4, 3, 2, 1)
    assert s.goal_payout == (40, 30, 20, 10)
    assert s.bonus == (100, 0, 0, 0)
    assert s.profit == (90, -20, -30, -40)


def test_profits_sum_to_zero_and_pot_paid_out(game: Game) -> None:
    s = game.settle()
    assert sum(s.profit) == 0
    assert sum(s.goal_payout) + sum(s.bonus) == 200


def test_eight_card_goal_gives_120_bonus() -> None:
    lay = Layout(Suit.SPADES, Suit.CLUBS)  # clubs is goal AND the 8
    #        S  C  H  D
    hands = [(3, 5, 1, 1), (3, 1, 3, 3), (3, 1, 3, 3), (3, 1, 3, 3)]
    s = Game(GameConfig(), lay, hands).settle()
    assert s.goal_payout == (50, 10, 10, 10)
    assert s.bonus == (120, 0, 0, 0)


def test_two_way_tie_splits_bonus() -> None:
    lay = Layout(Suit.SPADES, Suit.DIAMONDS)
    hands = [(2, 4, 2, 2), (2, 4, 2, 2), (4, 1, 3, 2), (4, 1, 3, 2)]
    s = Game(GameConfig(), lay, hands).settle()
    assert s.bonus == (50, 50, 0, 0)
    assert s.profit == (40, 40, -40, -40)


def test_three_way_tie_uses_exact_fractions() -> None:
    lay = Layout(Suit.SPADES, Suit.DIAMONDS)
    hands = [(2, 3, 3, 2), (2, 3, 3, 2), (3, 3, 2, 2), (5, 1, 2, 2)]
    s = Game(GameConfig(), lay, hands).settle()
    third = Fraction(100, 3)
    assert s.bonus == (third, third, third, 0)
    assert sum(s.bonus) == 100
    assert sum(s.profit) == 0


def test_trading_pnl_in_breakdown(game: Game) -> None:
    game.apply(0, PostBid(Suit.CLUBS, 8))
    game.apply(3, Sell(Suit.CLUBS))  # player 3 sells their only club
    s = game.settle()
    assert s.trading_pnl == (-8, 0, 0, 8)
    assert s.goal_cards == (5, 3, 2, 0)
    assert s.profit[0] == -8 + 50 + 100 - 50
    assert sum(s.profit) == 0


def test_five_player_settlement() -> None:
    cfg = GameConfig(n_players=5)
    lay = Layout(Suit.HEARTS, Suit.SPADES)  # diamonds goal, 10 cards
    #        S  C  H  D
    hands = [(2, 2, 2, 2), (2, 2, 2, 2), (2, 2, 2, 2), (1, 2, 3, 2), (1, 2, 3, 2)]
    s = Game(cfg, lay, hands).settle()
    assert s.bonus == (20, 20, 20, 20, 20)  # 5-way tie of the $100 bonus
    assert all(p == 0 for p in s.profit)  # 20 + 20 - 40 ante
