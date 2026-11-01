"""
How this file works
-------------------
The contract every bot follows.

At the start of a round the runner calls `reset` with the bot's seat number,
the rules, and a private random generator (seeded, so games replay exactly).
Every tick it calls `act` with an Observation (only what a real player could
see) and the bot returns a list of actions. That's the whole interface: a bot
never gets a reference to the Game object.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

import numpy as np

from figgie.engine import Action, GameConfig, Observation


class Agent(ABC):
    name: str = "agent"

    def reset(self, player: int, config: GameConfig, rng: np.random.Generator) -> None:
        self.player = player
        self.config = config
        self.rng = rng

    @abstractmethod
    def act(self, obs: Observation) -> list[Action]: ...
