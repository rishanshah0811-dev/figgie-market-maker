# Figgie: a Bayesian market-making agent

A simulator of [Figgie](https://figgie.com), Jane Street's card-trading game, plus a set of trading
bots and one agent that infers the hidden deck from what it sees and makes markets around fair value.

**Headline (held-out test, 10,000 unseen games, run once):** MyAgent earns **+$3.65 per game** against three own-hand-only CountingAgents (95% CI [+$2.70, +$4.60]). In the same seat on the same deals it beats CountingAgent by **+$3.68** [+$3.04, +$4.33]. The full write-up is in [REPORT.md](REPORT.md).

## Play it

```bash
make setup
make web     # then open http://localhost:8000
```

You take one seat against **MyAgent**, a **CountingAgent** and a **Noise** trader. Bid, offer, lift or hit with the buttons, or type quick orders (`b c 7`, `a s 3`, `lift h`, `hit d`, `x` to cancel all). At the bell you see the layout, everyone's payout, MyAgent's probability for each suit over the round, and how much it trusted each player. Open `http://localhost:8000/?seed=123` to replay a particular deal (the reveal shows each deal's number).

## Setup and run

Needs Python 3.11+ and [uv](https://docs.astral.sh/uv/).

```bash
make setup   # install dependencies into .venv
make check   # lint + type check + all tests
make m3      # baseline tournament: 10,000 games per matchup (~20s on 10 cores)
make m4      # calibration of the Bayesian posterior (100,000 deals)
make fit     # fit the opponent-reading model (~1 min)
make m5      # every agent vs the previous ones, 10,000 games each (~3 min)
make ablations   # switch off each part of MyAgent, two fields (~2 min)
make variants    # count every variant and setting tried
```

Run any lineup yourself:

```bash
uv run python -m figgie.sim match --lineup noise,random,random,random --games 10000
```

## Results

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

### Agents vs agents (`results/m5/`, 10,000 games per matchup, dev seeds 0–9,999)

| Hero vs field | Profit per game | 95% CI | Win rate |
|---|---|---|---|
| CountingAgent vs 3× Noise | +15.11 | [+13.81, +16.41] | 44.4% |
| CountingAgent vs 3× Random | +168.09 | [+166.78, +169.40] | 95.1% |
| MyAgent vs 3× Counting | +3.91 | [+2.97, +4.85] | 25.8% |
| MyAgent vs 3× Noise | +13.48 | [+12.22, +14.75] | 43.1% |
| MyAgent vs 3× Random | +208.71 | [+207.40, +210.02] | 98.2% |
| MyAgent vs Counting + Noise + Random | +73.08 | [+71.91, +74.25] | 45.8% |

Building MyAgent one piece at a time against 3 CountingAgents. These are paired differences: every step plays the same 10,000 deals.

![steps](results/m5/steps.png)

| Step added | Gain vs previous step |
|---|---|
| Market making (uncertainty-scaled spread) | -0.30 [-0.46, -0.14] |
| Public info (reading opponents' prices) | +4.52 [+3.89, +5.15] |
| Inventory skew (Avellaneda–Stoikov) | -0.59 [-0.97, -0.21] |
| Adverse-selection awareness | +0.32 [+0.09, +0.54] |

Reading opponents is where the edge comes from. Against 3 CountingAgents, MyAgent's top pick for the goal suit goes from 43.4% at the start of the round to 55.0% at the end (`results/m5/beliefs.json`). Inventory skew **costs** money here. Figgie is scored on average profit with no risk penalty, so shading quotes away from fair value just gives up edge. One honest wrinkle: against Noise traders, MyAgent (+13.48) earns slightly less than CountingAgent (+15.11).

![breakdown](results/m5/breakdown.png)

### Ablations (`results/m6/ablations.json`, paired, 10,000 dev games each)

![ablations](results/m6/ablations.png)

What each part is worth depends on the opponents. Reading opponents earns +$5.19 a game against informed CountingAgents but costs $5.02 at a mixed table that includes a random trader. Inventory skew and adverse-selection awareness do the reverse. [REPORT.md](REPORT.md) digs into why.

## Layout

| Folder | What's in it |
|---|---|
| `figgie/engine/` | Game rules: dealing, order books, matching, settlement. Pure and seeded. |
| `figgie/agents/` | Bots. Each sees only what a real player would see. |
| `figgie/sim/` | Runs many games and tournaments in parallel. |
| `figgie/analysis/` | Statistics, charts and the report. |
| `web/` | FastAPI + WebSocket server (`server.py`), round logic (`session.py`) and the page (`static/`). |
| `learn/` | Plain-English lessons on everything here. Start at `learn/00-START-HERE.md`. |
