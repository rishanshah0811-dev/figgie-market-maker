import numpy as np
import pytest

from figgie.agents import NoiseTrader, RandomAgent, make_agent
from figgie.analysis.stats import bootstrap_ci, mean_ci, win_rate
from figgie.engine import GameConfig
from figgie.sim.runner import play_game
from figgie.sim.tournament import run_matchup

CFG = GameConfig(ticks=60)


def test_same_seed_same_game() -> None:
    a = play_game(CFG, [RandomAgent() for _ in range(4)], seed=11)
    b = play_game(CFG, [RandomAgent() for _ in range(4)], seed=11)
    c = play_game(CFG, [RandomAgent() for _ in range(4)], seed=12)
    assert a == b
    assert a != c


def test_game_result_is_zero_sum() -> None:
    r = play_game(CFG, [NoiseTrader(), RandomAgent(), NoiseTrader(), RandomAgent()], seed=5)
    assert sum(r.profit) == pytest.approx(0)
    assert sum(r.trading_pnl) == 0
    assert r.n_trades > 0


def test_five_player_game_runs() -> None:
    r = play_game(GameConfig(n_players=5, ticks=60), [NoiseTrader() for _ in range(5)], seed=2)
    assert len(r.profit) == 5 and sum(r.profit) == pytest.approx(0)


def test_unknown_agent_name() -> None:
    with pytest.raises(ValueError):
        make_agent("nope")


def test_matchup_rotation_and_parallel_match_serial() -> None:
    lineup = ["noise", "random", "random", "random"]
    serial = run_matchup(lineup, 40, base_seed=100, config=CFG, workers=1, chunk=7)
    par = run_matchup(lineup, 40, base_seed=100, config=CFG, workers=2, chunk=7)
    np.testing.assert_array_equal(serial.profit, par.profit)
    np.testing.assert_allclose(serial.profit.sum(axis=1), 0, atol=1e-9)
    # Game 1 shifts the lineup by one: position j sits in seat (j - 1) % 4, so the hero is seat 3.
    seated = ["random", "random", "random", "noise"]
    direct = play_game(CFG, [make_agent(n) for n in seated], 101)
    assert serial.profit[1, 0] == pytest.approx(direct.profit[3])


def test_mean_ci_matches_formula() -> None:
    x = np.array([1.0, 2.0, 3.0, 4.0])
    ci = mean_ci(x)
    se = x.std(ddof=1) / 2
    assert ci.mean == 2.5
    assert ci.high - ci.mean == pytest.approx(1.96 * se, rel=1e-3)


def test_ci_covers_true_mean_about_95_percent() -> None:
    rng = np.random.default_rng(0)
    hits = sum(mean_ci(rng.normal(3.0, 10.0, 200)).contains(3.0) for _ in range(2000))
    assert 0.93 < hits / 2000 < 0.97


def test_bootstrap_agrees_with_normal_ci() -> None:
    x = np.random.default_rng(1).exponential(5.0, 3000)
    a, b = mean_ci(x), bootstrap_ci(x, n_boot=2000)
    assert abs(a.low - b.low) < 0.05 and abs(a.high - b.high) < 0.05


def test_win_rate_splits_ties() -> None:
    profit = np.array([[10.0, 10.0, -10.0, -10.0], [5.0, 1.0, -3.0, -3.0]])
    assert win_rate(profit).mean == pytest.approx(0.75)
