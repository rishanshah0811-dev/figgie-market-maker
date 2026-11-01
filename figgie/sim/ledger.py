"""
How this file works
-------------------
The honesty ledger. Every tournament run, including quick probes, appends
one line to results/experiment_log.jsonl. The report counts these lines to
disclose how many variants and settings were tried before the final pick.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path

LEDGER = Path("results/experiment_log.jsonl")


def record_run(
    lineup: Sequence[str],
    games: int,
    base_seed: int,
    profit: float,
    ci: tuple[float, float],
    out: str = "",
    note: str = "",
) -> None:
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    entry = {
        "time": datetime.now(UTC).isoformat(timespec="seconds"),
        "lineup": list(lineup),
        "games": games,
        "base_seed": base_seed,
        "out": out,
        "note": note,
        "profit": profit,
        "ci": list(ci),
    }
    with LEDGER.open("a") as fh:
        fh.write(json.dumps(entry) + "\n")
