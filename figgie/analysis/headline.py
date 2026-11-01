"""
How this file works
-------------------
Collects every number we quote in the README and CV bullets into ONE file,
results/headline.json, and records which results file each came from.
Nothing here is computed fresh: it only reads what earlier runs saved
(plus a count of tests and of simulated games from the ledger).

Run:  uv run python -m figgie.analysis.headline
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

R = Path("results")


def load(path: str) -> Any:
    return json.loads((R / path).read_text())


def main() -> None:
    final = load("m6/final/final.json")
    by_lineup = {tuple(m["lineup"]): m for m in final["matchups"]}
    vs_counting = by_lineup[("my", "counting", "counting", "counting")]
    mixed = by_lineup[("my", "counting", "noise", "random")]
    cal = load("m4/calibration_4p.json")
    beliefs = load("m5/beliefs.json")["counting"]
    abl = load("m6/ablations.json")["fields"]
    variants = load("m6/variants.json")
    m3 = [load(f"m3/{p.name}") for p in sorted((R / "m3").glob("*.json"))]

    ledger = [json.loads(x) for x in (R / "experiment_log.jsonl").read_text().splitlines() if x]
    logged_games = sum(e["games"] for e in ledger if "games" in e)
    pre_ledger_games = sum(int(s["n_games"]) for s in m3)

    collected = subprocess.run(
        ["uv", "run", "pytest", "--collect-only", "-q"], capture_output=True, text=True, check=True
    ).stdout
    # Quiet collection prints one "tests/test_x.py: N" line per file.
    n_tests = sum(
        int(line.rsplit(":", 1)[1]) for line in collected.splitlines() if line.startswith("tests/")
    )

    def part(field: str, agent: str) -> dict[str, float]:
        return next(r["value_of_part"] for r in abl[field] if r["agent"] == agent)

    explore = load("exploit/explore.json")["tables"]
    confirm = load("exploit/confirm.json")
    ex_beliefs = load("exploit/beliefs.json")

    def effect(tables: dict[str, Any], key: str, attack: str) -> dict[str, float]:
        return next(r["effect_vs_clone"] for r in tables[key]["rows"] if r["attack"] == attack)

    out = {
        "held_out": {
            "source": "results/m6/final/final.json",
            "games": final["games"],
            "my_vs_3_counting": vs_counting["profit"],
            "my_vs_3_counting_bootstrap": vs_counting["profit_bootstrap"],
            "my_minus_counting_paired": final["my_minus_counting_paired"],
            "my_vs_mixed_table": mixed["profit"],
            "profit_std_vs_counting": vs_counting["profit_std"],
        },
        "calibration": {
            "source": "results/m4/calibration_4p.json",
            "deals": cal["n_hands"],
            "brier": cal["brier"],
            "brier_prior": cal["brier_prior"],
            "top_pick_accuracy": cal["top_pick_accuracy"],
        },
        "reading_opponents": {
            "source": "results/m5/beliefs.json",
            "games": beliefs["games"],
            "top_pick_start": beliefs["acc_start"]["mean"],
            "top_pick_end": beliefs["acc_end"]["mean"],
        },
        "ablations": {
            "source": "results/m6/ablations.json",
            "public_info_vs_counting": part("3x counting", "my_no_public"),
            "public_info_vs_mixed": part("mixed (counting + noise + random)", "my_no_public"),
            "skew_vs_counting": part("3x counting", "my_no_skew"),
            "skew_vs_mixed": part("mixed (counting + noise + random)", "my_no_skew"),
            "adverse_selection_vs_counting": part("3x counting", "my_no_as"),
            "adverse_selection_vs_mixed": part("mixed (counting + noise + random)", "my_no_as"),
        },
        "exploitability": {
            "source": "results/exploit/{explore,confirm,beliefs}.json",
            "games_per_matchup": confirm["games"],
            "attacks_tried": len(explore["A"]["rows"]) - 1,
            "fake_bid_attacker_gain": effect(explore, "A", "fake bid"),
            "fake_bid_victim_effect": effect(explore, "B", "fake bid"),
            "all_tricks_attacker_gain": effect(explore, "A", "all tricks"),
            "all_tricks_victim_effect": effect(explore, "B", "all tricks"),
            "best_attack": confirm["chosen_from_explore"],
            "best_attack_gain_fresh_seeds": effect(
                confirm["tables"], "A", confirm["chosen_from_explore"]
            ),
            "best_attack_victim_effect_fresh_seeds": effect(
                confirm["tables"], "B", confirm["chosen_from_explore"]
            ),
            "victim_top_pick_clone": ex_beliefs["clone (no tricks)"]["top_pick"]["mean"],
            "victim_top_pick_all_tricks": ex_beliefs["all tricks"]["top_pick"]["mean"],
        },
        "honesty": {
            "source": "results/m6/variants.json",
            "tournament_runs_logged": variants["tournament_runs_logged"],
            "distinct_hero_agents": variants["n_distinct_hero_specs"],
            "offline_settings_tried": variants["offline_settings_tried"],
            "held_out_runs": variants["held_out_runs"],
        },
        "scale": {
            "source": "results/experiment_log.jsonl + results/m3/*.json",
            "tournament_games_simulated": logged_games + pre_ledger_games,
            "tests": n_tests,
        },
    }
    (R / "headline.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
