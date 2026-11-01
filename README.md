# Figgie: a Bayesian market-making agent

A simulator of [Figgie](https://figgie.com), Jane Street's card-trading game, plus a set of trading
bots and one agent that infers the hidden deck from what it sees and makes markets around fair value.

> Work in progress. Results, charts and the write-up will land here as milestones complete.

## Setup and run

Needs Python 3.11+ and [uv](https://docs.astral.sh/uv/).

```bash
make setup   # install dependencies into .venv
make check   # lint + type check + all tests
make m3      # baseline tournament: 10,000 games per matchup (~20s on 10 cores)
make m4      # calibration of the Bayesian posterior (100,000 deals)
```

Run any lineup yourself:

```bash
uv run python -m figgie.sim match --lineup noise,random,random,random --games 10000
```

## Results so far

Baseline sanity check (`results/m3/`, 10,000 games each, seeds 0–9,999, hero's profit per game, 95% CI):

| Hero vs field | Mean profit | 95% CI | Win rate |
|---|---|---|---|
| Random vs 3× Random | +$0.56 | [−$0.66, +$1.77] | 24.9% |
| Noise vs 3× Noise | +$0.74 | [−$0.33, +$1.82] | 25.6% |
| Noise vs 3× Random | +$53.53 | [+$52.58, +$54.47] | 44.6% |
| Random vs 3× Noise | −$64.44 | [−$65.67, −$63.20] | 12.9% |

Self-play averages ≈ $0, as it must in a zero-sum game, which confirms the simulator isn't biased.

### Bayesian inference from your own hand

With 12 possible layouts, `figgie/agents/inference.py` computes the exact posterior with a multivariate hypergeometric likelihood. It's calibrated on 100,000 independent deals (`results/m4/`):

![calibration](results/m4/calibration_4p.png)

| Players | Brier (prior 0.1875) | Log loss (prior 1.386) | Top pick correct |
|---|---|---|---|
| 4 | 0.1769 | 1.3052 | 38.4% |
| 5 | 0.1793 | 1.3240 | 36.9% |

Your own hand is a weak signal (the top pick is right 38.4% of the time against 25% by chance), so the rest of the edge has to come from reading other players' trades.

## Layout

| Folder | What's in it |
|---|---|
| `figgie/engine/` | Game rules: dealing, order books, matching, settlement. Pure and seeded. |
| `figgie/agents/` | Bots. Each sees only what a real player would see. |
| `figgie/sim/` | Runs many games and tournaments in parallel. |
| `figgie/analysis/` | Statistics, charts and the report. |
| `web/` | Play against the bots in your browser. |
| `learn/` | Plain-English lessons on everything here. Start at `learn/00-START-HERE.md`. |
