"""
How this file works
-------------------
Turns thousands of noisy game results into honest numbers.

mean_ci:      average +/- 1.96 standard errors. The standard error is
              s / sqrt(n): how much the average itself would wobble if we
              replayed the whole experiment. 1.96 gives a 95% interval
              (from the normal distribution, valid here because n is large).
bootstrap_ci: a formula-free cross-check. Resample the n results with
              replacement many times, recompute the mean each time, and take
              the middle 95% of those means.
win_rate:     share of games where the hero has the top profit (ties split).
summarize:    all of the above for the hero (lineup position 0).
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np

from figgie.sim.tournament import MatchupResult

Z95 = 1.959963984540054


@dataclass(frozen=True)
class CI:
    mean: float
    low: float
    high: float

    def __str__(self) -> str:
        return f"{self.mean:+.3f} [{self.low:+.3f}, {self.high:+.3f}]"

    def contains(self, x: float) -> bool:
        return self.low <= x <= self.high


def mean_ci(x: np.ndarray) -> CI:
    x = np.asarray(x, dtype=float)
    m = float(x.mean())
    se = float(x.std(ddof=1) / np.sqrt(len(x)))
    return CI(m, m - Z95 * se, m + Z95 * se)


def bootstrap_ci(x: np.ndarray, n_boot: int = 10_000, seed: int = 0, batch: int = 500) -> CI:
    x = np.asarray(x, dtype=float)
    rng = np.random.default_rng(seed)
    means = np.empty(n_boot)
    for start in range(0, n_boot, batch):
        b = min(batch, n_boot - start)
        idx = rng.integers(0, len(x), size=(b, len(x)))
        means[start : start + b] = x[idx].mean(axis=1)
    lo, hi = np.percentile(means, [2.5, 97.5])
    return CI(float(x.mean()), float(lo), float(hi))


def win_rate(profit: np.ndarray, position: int = 0) -> CI:
    """profit is (games, players). Ties for first split the win."""
    top = profit.max(axis=1, keepdims=True)
    is_top = np.isclose(profit, top)
    share = is_top[:, position] / is_top.sum(axis=1)
    return mean_ci(share)


@dataclass(frozen=True)
class Summary:
    lineup: tuple[str, ...]
    n_games: int
    profit: CI
    profit_bootstrap: CI
    profit_std: float
    win_rate: CI
    goal_payout: CI
    bonus: CI
    trading_pnl: CI
    ante: float
    avg_trades: float
    avg_rejections: float

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


def summarize(r: MatchupResult, position: int = 0, n_boot: int = 10_000) -> Summary:
    p = r.profit[:, position]
    cfg = r.meta.get("config", {})
    ante = float(cfg["ante"]) if isinstance(cfg, dict) else 0.0
    return Summary(
        lineup=r.lineup,
        n_games=r.n_games,
        profit=mean_ci(p),
        profit_bootstrap=bootstrap_ci(p, n_boot=n_boot),
        profit_std=float(p.std(ddof=1)),
        win_rate=win_rate(r.profit, position),
        goal_payout=mean_ci(r.goal_payout[:, position]),
        bonus=mean_ci(r.bonus[:, position]),
        trading_pnl=mean_ci(r.trading_pnl[:, position]),
        ante=ante,
        avg_trades=float(r.n_trades.mean()),
        avg_rejections=float(r.rejections.mean()),
    )
