"""Agents must only see what a real player at the table could see."""

import dataclasses

import numpy as np

from figgie.agents import Agent
from figgie.engine import (
    Action,
    Game,
    GameConfig,
    Layout,
    Observation,
    PostBid,
    Sell,
    Suit,
)
from figgie.sim.runner import play_game

ALLOWED = {"config", "player", "tick", "hand", "cash", "card_counts", "book", "trades"}


def test_observation_has_only_public_and_own_fields() -> None:
    assert {f.name for f in dataclasses.fields(Observation)} == ALLOWED


def _walk(obj: object, seen: set[int]) -> list[object]:
    """Every object reachable from obj."""
    if id(obj) in seen:
        return []
    seen.add(id(obj))
    found = [obj]
    if isinstance(obj, (tuple, list)):
        for x in obj:
            found += _walk(x, seen)
    elif dataclasses.is_dataclass(obj) and not isinstance(obj, type):
        for f in dataclasses.fields(obj):
            found += _walk(getattr(obj, f.name), seen)
    return found


def test_no_hidden_objects_reachable_from_observation() -> None:
    game = Game.new(GameConfig(), seed=3)
    game.apply(0, PostBid(Suit.CLUBS, 5))
    game.apply(1, Sell(Suit.CLUBS))
    reachable = _walk(game.observe(0), set())
    assert not any(isinstance(x, (Game, Layout)) for x in reachable)
    assert not any(isinstance(x, list) for x in reachable)  # only immutable tuples


def test_observation_identical_when_only_hidden_info_differs() -> None:
    """Same own hand, different layout and opponents' hands -> same view."""
    cfg = GameConfig()
    #                        S  C  H  D
    a = Game(
        cfg,
        Layout(Suit.SPADES, Suit.DIAMONDS),
        [(3, 3, 2, 2), (3, 3, 2, 2), (3, 2, 3, 2), (3, 2, 3, 2)],
    )
    b = Game(
        cfg,
        Layout(Suit.HEARTS, Suit.CLUBS),
        [(3, 3, 2, 2), (1, 1, 4, 4), (3, 2, 3, 2), (3, 2, 3, 2)],
    )
    for g in (a, b):
        g.apply(2, PostBid(Suit.HEARTS, 6))
        g.apply(0, Sell(Suit.HEARTS))
    assert a.observe(0) == b.observe(0)
    assert a.observe(1) != b.observe(1)  # sanity: player 1's hand does differ


def test_observation_is_frozen() -> None:
    obs = Game.new(GameConfig(), seed=0).observe(0)
    try:
        obs.cash = 10_000  # type: ignore[misc]
    except dataclasses.FrozenInstanceError:
        return
    raise AssertionError("Observation should be immutable")


class Spy(Agent):
    name = "spy"

    def __init__(self) -> None:
        self.seen: list[object] = []

    def act(self, obs: Observation) -> list[Action]:
        self.seen.append(obs)
        return []


def test_runner_hands_agents_only_observations() -> None:
    spies = [Spy() for _ in range(4)]
    play_game(GameConfig(ticks=10), spies, seed=1)
    for seat, spy in enumerate(spies):
        assert len(spy.seen) == 10
        assert all(type(o) is Observation for o in spy.seen)
        assert all(o.player == seat for o in spy.seen)  # type: ignore[attr-defined]
        assert not hasattr(spy, "game")
    assert isinstance(spies[0].rng, np.random.Generator)
