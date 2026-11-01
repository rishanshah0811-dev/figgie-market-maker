import pytest

from figgie.engine import Game, GameConfig, Layout, Suit

# Spades is the 12-suit, diamonds the 8 -> clubs (10 cards) is the goal.
LAYOUT = Layout(long_suit=Suit.SPADES, short_suit=Suit.DIAMONDS)
#          S  C  H  D
HANDS = [(2, 4, 2, 2), (3, 3, 2, 2), (3, 2, 3, 2), (4, 1, 3, 2)]


@pytest.fixture
def game() -> Game:
    return Game(GameConfig(), LAYOUT, list(HANDS))
