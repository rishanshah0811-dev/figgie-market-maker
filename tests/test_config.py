import pytest

from figgie.engine import GameConfig


def test_four_player_defaults() -> None:
    c = GameConfig()
    assert (c.ante, c.cards_per_player, c.deck_size, c.pot) == (50, 10, 40, 200)


def test_five_players() -> None:
    c = GameConfig(n_players=5)
    assert (c.ante, c.cards_per_player) == (40, 8)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"n_players": 3},
        {"n_players": 6},
        {"suit_sizes": (12, 12, 8, 8)},
        {"pot": 201},
        {"starting_cash": 10},
        {"ticks": 0},
    ],
)
def test_invalid_configs_rejected(kwargs: dict[str, object]) -> None:
    with pytest.raises(ValueError):
        GameConfig(**kwargs)  # type: ignore[arg-type]
