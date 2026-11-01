"""
How this file works
-------------------
Checks that our probabilities are *honest* (calibrated).

1. Deal many fresh games. Take one hand per deal (seat 0), so every sample
   is independent.
2. For each hand, ask the inference code for P(goal = s) for all 4 suits,
   and note which suit really was the goal.
3. Put every prediction in a bucket (0-10%, 10-20%, ...). In each bucket,
   compare the average prediction with how often it actually came true.
   Calibrated means those match, within the noise (standard error).

We also report two scores where lower is better, against the "know nothing"
answer of 25% for every suit:
  - Brier score: average of (prediction - outcome)^2.
  - Log loss: average of -log(probability given to the true goal suit).

Run:  uv run python -m figgie.analysis.calibration
"""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np

from figgie.agents.inference import goal_probs, posterior
from figgie.engine import GameConfig, deal


@dataclass(frozen=True)
class Bin:
    low: float
    high: float
    n: int
    mean_pred: float
    observed: float
    std_err: float
    ci_low: float  # Wilson 95% interval for `observed`; stays inside [0, 1]
    ci_high: float


def wilson(k: float, n: int, z: float = 1.96) -> tuple[float, float]:
    phat = k / n
    denom = 1 + z * z / n
    centre = (phat + z * z / (2 * n)) / denom
    half = z * np.sqrt(phat * (1 - phat) / n + z * z / (4 * n * n)) / denom
    return float(centre - half), float(centre + half)


@dataclass(frozen=True)
class CalibrationReport:
    n_hands: int
    n_players: int
    base_seed: int
    bins: list[Bin]
    brier: float
    brier_prior: float
    log_loss: float
    log_loss_prior: float
    top_pick_accuracy: float
    mean_top_prob: float


def collect(n_hands: int, n_players: int = 4, base_seed: int = 0) -> tuple[np.ndarray, np.ndarray]:
    """Returns predictions (n, 4) and one-hot outcomes (n, 4)."""
    cfg = GameConfig(n_players=n_players)
    preds = np.empty((n_hands, 4))
    outcome = np.zeros((n_hands, 4))
    for i in range(n_hands):
        layout, hands = deal(cfg, np.random.default_rng(base_seed + i))
        preds[i] = goal_probs(posterior(hands[0]))
        outcome[i, layout.goal_suit] = 1.0
    return preds, outcome


def calibrate(
    preds: np.ndarray,
    outcome: np.ndarray,
    n_bins: int = 10,
    *,
    n_players: int = 4,
    base_seed: int = 0,
) -> CalibrationReport:
    p, y = preds.ravel(), outcome.ravel()
    edges = np.linspace(0.0, 1.0, n_bins + 1)
    which = np.clip(np.digitize(p, edges) - 1, 0, n_bins - 1)
    bins = []
    for b in range(n_bins):
        mask = which == b
        n = int(mask.sum())
        if n == 0:
            continue
        mp, obs = float(p[mask].mean()), float(y[mask].mean())
        se = float(np.sqrt(max(mp * (1 - mp), 1e-12) / n))
        lo, hi = wilson(float(y[mask].sum()), n)
        bins.append(Bin(float(edges[b]), float(edges[b + 1]), n, mp, obs, se, lo, hi))
    p_true = (preds * outcome).sum(axis=1)
    return CalibrationReport(
        n_hands=len(preds),
        n_players=n_players,
        base_seed=base_seed,
        bins=bins,
        brier=float(((p - y) ** 2).mean()),
        brier_prior=float(((0.25 - y) ** 2).mean()),
        log_loss=float(-np.log(np.maximum(p_true, 1e-15)).mean()),
        log_loss_prior=float(np.log(4)),
        top_pick_accuracy=float((preds.argmax(axis=1) == outcome.argmax(axis=1)).mean()),
        mean_top_prob=float(preds.max(axis=1).mean()),
    )


def plot(report: CalibrationReport, preds: np.ndarray, path: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    ink, accent, muted, bg = "#1b1f24", "#d9480f", "#868e96", "#fbf8f3"
    fig, (ax, hx) = plt.subplots(
        2, 1, figsize=(6.4, 7.2), gridspec_kw={"height_ratios": [3, 1]}, sharex=True
    )
    fig.patch.set_facecolor(bg)
    for a in (ax, hx):
        a.set_facecolor(bg)
        for side in ("top", "right"):
            a.spines[side].set_visible(False)
    ax.plot([0, 1], [0, 1], ls="--", color=muted, lw=1, label="perfectly calibrated")
    shown = [b for b in report.bins if b.n >= 30]  # tiny buckets are noise
    x = [b.mean_pred for b in shown]
    y = [b.observed for b in shown]
    err = [[b.observed - b.ci_low for b in shown], [b.ci_high - b.observed for b in shown]]
    ax.errorbar(x, y, yerr=err, fmt="o", color=accent, ms=7, capsize=3, label="our model (95% CI)")
    ax.set_ylabel("How often it was actually the goal", color=ink)
    ax.set_ylim(0, 1)
    ax.set_xlim(0, 1)
    ax.set_title(
        f"Is the goal-suit posterior honest?\n{report.n_hands:,} independent deals, "
        f"{report.n_players} players",
        color=ink,
        loc="left",
        fontsize=11,
    )
    ax.legend(frameon=False, loc="upper left")
    ax.text(
        0.98,
        0.04,
        f"Brier {report.brier:.4f} (prior {report.brier_prior:.4f})\n"
        f"Top pick right {report.top_pick_accuracy:.1%}",
        transform=ax.transAxes,
        ha="right",
        va="bottom",
        color=ink,
        fontsize=9,
    )
    hx.hist(preds.ravel(), bins=40, range=(0, 1), color=ink, alpha=0.75)
    hx.set_xlabel("Predicted P(suit is the goal)", color=ink)
    hx.set_ylabel("count", color=ink)
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=150, facecolor=bg)
    plt.close(fig)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--hands", type=int, default=100_000)
    ap.add_argument("--players", type=int, default=4)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", type=Path, default=Path("results/m4"))
    args = ap.parse_args()
    preds, outcome = collect(args.hands, args.players, args.seed)
    report = calibrate(preds, outcome, n_players=args.players, base_seed=args.seed)
    tag = f"calibration_{args.players}p"
    plot(report, preds, args.out / f"{tag}.png")
    (args.out / f"{tag}.json").write_text(json.dumps(asdict(report), indent=2))
    print(
        f"{tag}: brier {report.brier:.4f} vs prior {report.brier_prior:.4f}, "
        f"log loss {report.log_loss:.4f} vs {report.log_loss_prior:.4f}, "
        f"top pick {report.top_pick_accuracy:.3f}, mean top prob {report.mean_top_prob:.3f}"
    )
    for b in report.bins:
        z = (b.observed - b.mean_pred) / b.std_err
        print(
            f"  [{b.low:.1f},{b.high:.1f}) n={b.n:6d} "
            f"pred {b.mean_pred:.3f} obs {b.observed:.3f} z={z:+.2f}"
        )


if __name__ == "__main__":
    main()
