"""
Bots. Each one sees only an Observation, never the Game.

Agents are built from *spec strings* so worker processes can rebuild them:
  "counting"                      -> CountingAgent()
  "my:w=0.3;gamma=0"              -> MyAgent(w=0.3, gamma=0.0)
The named MyAgent variants below are the step-by-step build and ablations.
"""

from collections.abc import Callable
from functools import partial
from typing import Any

from figgie.agents.base import Agent
from figgie.agents.baselines import NoiseTrader, RandomAgent
from figgie.agents.counting import CountingAgent
from figgie.agents.exploiter import ExploiterAgent
from figgie.agents.my_agent import MyAgent

_OFF = {"public_info": False, "inventory_skew": False, "adverse_selection": False}

REGISTRY: dict[str, Callable[..., Agent]] = {
    "random": RandomAgent,
    "noise": NoiseTrader,
    "counting": CountingAgent,
    # Step-by-step build of MyAgent.
    "my_mm": partial(MyAgent, **_OFF),  # step 1: own-hand values + market making
    "my_public": partial(MyAgent, **{**_OFF, "public_info": True}),  # step 2: + public info
    "my_skew": partial(MyAgent, adverse_selection=False),  # step 3: + inventory skew
    "my": MyAgent,  # step 4: + adverse selection (full agent)
    # Ablations: full agent minus one part.
    "my_no_public": partial(MyAgent, public_info=False),
    "my_no_skew": partial(MyAgent, inventory_skew=False),
    "my_no_as": partial(MyAgent, adverse_selection=False),
    # Attacker: a MyAgent clone plus tricks (all off = exact clone).
    "exploit": ExploiterAgent,
}


def _parse_value(v: str) -> Any:
    if v.lower() in ("true", "false"):
        return v.lower() == "true"
    try:
        return int(v)
    except ValueError:
        return float(v)


def make_agent(spec: str) -> Agent:
    name, _, params = spec.partition(":")
    if name not in REGISTRY:
        raise ValueError(f"unknown agent {name!r}; known: {sorted(REGISTRY)}")
    kwargs = {}
    for item in filter(None, params.split(";")):
        k, _, v = item.partition("=")
        kwargs[k.strip()] = _parse_value(v.strip())
    agent = REGISTRY[name](**kwargs)
    agent.name = spec
    return agent


__all__ = [
    "REGISTRY",
    "Agent",
    "CountingAgent",
    "ExploiterAgent",
    "MyAgent",
    "NoiseTrader",
    "RandomAgent",
    "make_agent",
]
