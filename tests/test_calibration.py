"""When the posterior says p, the suit should be the goal about p of the time."""

import pytest

from figgie.analysis.calibration import calibrate, collect, wilson


@pytest.mark.parametrize("n_players", [4, 5])
def test_posterior_is_calibrated(n_players: int) -> None:
    preds, outcome = collect(20_000, n_players=n_players, base_seed=500_000)
    report = calibrate(preds, outcome, n_players=n_players)
    for b in report.bins:
        if b.n >= 200:
            assert abs(b.observed - b.mean_pred) < 4 * b.std_err, b
    # Knowing your hand must beat knowing nothing.
    assert report.brier < report.brier_prior
    assert report.log_loss < report.log_loss_prior
    assert report.top_pick_accuracy > 0.30
    # For a calibrated model, average confidence in the top pick ~ its hit rate.
    assert abs(report.mean_top_prob - report.top_pick_accuracy) < 0.02


def test_wilson_stays_in_unit_interval() -> None:
    lo, hi = wilson(1, 1)
    assert 0 <= lo < hi <= 1
    lo, hi = wilson(0, 50)
    assert lo == pytest.approx(0, abs=1e-12) and hi < 0.1
