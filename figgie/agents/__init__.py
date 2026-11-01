"""Bots. Each one sees only an Observation, never the Game."""

from collections.abc import Callable

from figgie.agents.base import Agent
from figgie.agents.baselines import NoiseTrader, RandomAgent

# Name -> constructor, so worker processes can build agents from plain strings.
REGISTRY: dict[str, Callable[[], Agent]] = {
    "random": RandomAgent,
    "noise": NoiseTrader,
}


def make_agent(name: str) -> Agent:
    try:
        return REGISTRY[name]()
    except KeyError:
        raise ValueError(f"unknown agent {name!r}; known: {sorted(REGISTRY)}") from None


__all__ = ["REGISTRY", "Agent", "NoiseTrader", "RandomAgent", "make_agent"]
