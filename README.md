# Figgie: a Bayesian market-making agent

A simulator of [Figgie](https://figgie.com), the card-trading game Jane Street invented to teach trading, plus a set of bots and one agent that **infers the hidden deck from what other players quote** and **makes markets around its fair value**. It comes with statistical evidence that it wins, and you can play against it in your browser.

**Held-out result.** On 10,000 games played on seeds that were never used for building or tuning, and run exactly once, MyAgent earned **+$3.65 per game** against three own-hand Bayesian bots (95% CI [+$2.70, +$4.60]). Compared in the same seat on the same deals, it beat the own-hand bot by **+$3.68** [+$3.04, +$4.33].

![Playing against the bots](docs/img/table.jpg)

## How this differs from Jane Street's practice bots

Figgie.com has its own bots (Easy, Medium and Hard) that fill empty seats so people can practise. They play well and fast, but how they work isn't published. This project goes the other way: the bot *is* the point. Every part of its reasoning is open and explained, it shows after each round what it believed and why, and every claim is backed by statistics on hundreds of thousands of simulated games.

One caveat: MyAgent has never played against Jane Street's bots, so this repo makes no claim about which is stronger. It shows that MyAgent beats simpler bots by a measured amount, and what each of its parts is worth.

## Play it

Needs Python 3.11+ and [uv](https://docs.astral.sh/uv/).

```bash
make setup   # install dependencies into .venv
make web     # open http://localhost:8000
```

You take one seat against **MyAgent**, a **CountingAgent** and a **Noise** trader. Use the buttons or type quick orders (`b c 7` bids $7 on clubs, `a s 3` offers spades at $3, `lift h`, `hit d`, `x` cancels all). At the bell the suits flip over. You see everyone's payout, MyAgent's probability for each suit across the round, and how much it trusted each player. Open `/?seed=2026` to replay this exact deal:

![The reveal after the bell](docs/img/reveal.jpg)

## Results

Every number below is read from a file in `results/`. [`results/headline.json`](results/headline.json) gathers them in one place, with the source file of each. The full write-up, including what didn't work, is in **[REPORT.md](REPORT.md)**.

### Held-out test (10,000 games per row, seeds 1,000,000,000+, run once)

| Hero vs field | Profit / game | 95% CI | Win rate |
|---|---|---|---|
| MyAgent vs 3× CountingAgent | **+$3.65** | [+$2.70, +$4.60] | 26.2% |
| CountingAgent vs 3× CountingAgent (baseline) | **−$0.04** | [−$1.04, +$0.97] | 25.0% |
| MyAgent vs 3× Noise | **+$13.21** | [+$11.94, +$14.47] | 42.9% |
| MyAgent vs 3× Random | **+$207.21** | [+$205.88, +$208.55] | 97.8% |
| MyAgent vs Counting + Noise + Random | **+$74.04** | [+$72.86, +$75.22] | 46.1% |

A bootstrap check agrees with every interval (for example, [+$2.69, +$4.58] for the first row). One game's profit swings by about $49, so this edge only shows up over thousands of games.

### Building it one piece at a time (development seeds, paired, vs 3× CountingAgent)

![steps](results/m5/steps.png)

| Piece added | Gain per game |
|---|---|
| Market making (uncertainty-scaled spread) | −$0.30 [−$0.46, −$0.14] |
| **Reading opponents' prices** | **+$4.52** [+$3.89, +$5.15] |
| Inventory skew (Avellaneda–Stoikov) | −$0.59 [−$0.97, −$0.21] |
| Adverse-selection awareness | +$0.32 [+$0.09, +$0.54] |

### What each part is worth depends on who you play

![ablations](results/m6/ablations.png)

| Part (full minus ablated, paired) | vs 3× Counting | vs Counting + Noise + Random |
|---|---|---|
| Reading opponents | **+$5.19** | **−$5.02** |
| Inventory skew | −$0.62 | +$2.14 |
| Adverse selection | +$0.32 | +$3.44 |

Reading informed opponents is the core edge. At a table with a random trader it costs money: MyAgent ends up holding better cards but earns less from trading. Inventory skew loses a little against informed players, because Figgie is scored on average profit with no risk penalty, but it helps at the mixed table. See REPORT.md §3.3.

### Can it be exploited? (optional attacker study)

![exploit](results/exploit/explore.png)

I built an **ExploiterAgent**: an exact MyAgent clone that also lies to it. It flashes fake high bids on worthless suits, fake $1 offers on the goal suit, and "farms trust" by picking off quotes early. Every result is paired against the trick-free clone on the same deals (10,000 games each, `results/exploit/`).

- **Spoofing backfires.** Quotes are firm, so other players trade against the fakes. A fake bid costs the attacker **−$5.09** per game, while MyAgent *gains* +$1.24. All tricks together: attacker −$11.49, MyAgent +$2.48.
- **The lies do fool it a little.** With every trick on, MyAgent's top pick at the bell falls from 54.0% to 51.2%. That's not enough to pay for the fake quotes.
- **The best attack** (trust farming), re-tested on fresh seeds, earns the attacker +$0.05 [−$0.38, +$0.47] but changes MyAgent's profit by −$0.47 [−$0.83, −$0.10]: a small nuisance, not a profitable exploit.

### The beliefs are honest, and they improve

- **Calibrated from your own hand.** On 100,000 fresh deals, every probability bucket matches how often it came true (Brier 0.1769 against 0.1875 for guessing). But a hand alone is a weak clue: the top pick is right 38.4% of the time ([chart](results/m4/calibration_4p.png)).
- **Reading the table.** Against 3 CountingAgents, MyAgent's top pick goes from 43.4% right at its first look to **55.0%** by the bell. Against Noise or Random it barely moves, which is correct, since there's nothing to learn.

### Sanity checks

Random vs 3× Random averages +$0.56 per game, 95% CI [−$0.66, +$1.77] over 10,000 games, as a fair zero-sum simulator must.

## How it works

| Piece | Idea | Code | Lesson |
|---|---|---|---|
| Engine | Official rules, one book per suit, every quote wiped after a trade, no shorting, exact-fraction settlement | `figgie/engine/` | [02](learn/02-the-engine.md) |
| Own-hand beliefs | Exact posterior over the 12 layouts (multivariate hypergeometric) | `figgie/agents/inference.py` | [04](learn/04-bayesian-inference.md) |
| Fair value | P(goal) × ($10 + marginal share of the majority bonus) | `figgie/agents/valuation.py` | [05](learn/05-fair-value-and-market-making.md) |
| Reading opponents | Highest bid / lowest offer per player, 3-type mixture likelihood fitted on practice games | `figgie/agents/reveal_model.py` | [05](learn/05-fair-value-and-market-making.md) |
| Market making | Uncertainty-scaled spread, inventory skew, adverse-selection widening | `figgie/agents/my_agent.py` | [05](learn/05-fair-value-and-market-making.md) |
| Evaluation | Seeded parallel tournaments, seat rotation, CIs + bootstrap, paired ablations, locked held-out set | `figgie/sim/`, `figgie/analysis/` | [03](learn/03-simulation-and-confidence.md), [06](learn/06-ablations-and-honest-evaluation.md) |
| Web demo | FastAPI + WebSockets; hidden info only sent after the bell | `web/` | [07](learn/07-the-web-demo.md) |
| Attacker | MyAgent clone that spoofs and farms trust, to test exploitability | `figgie/agents/exploiter.py` | [08](learn/08-spoofing-and-exploitability.md) |

New to all this? Start at [learn/00-START-HERE.md](learn/00-START-HERE.md).

## Reproduce everything

```bash
make check       # ruff lint + format check, mypy --strict, 103 tests
make m3          # baselines (10,000 games per matchup)
make m4          # calibration (100,000 deals)
make fit         # fit the opponent-reading model (practice seeds 2e9+, tuning 3e9+)
make m5          # agent vs agent, step by step
make beliefs     # how much MyAgent learns from opponents
make ablations   # switch off each part, two fields
make variants    # count everything that was tried
make exploit     # optional: attack MyAgent with spoofing bots
uv run python -m figgie.analysis.headline   # rebuild results/headline.json
uv run python scripts/screenshots.py        # regenerate the README images (needs Chrome)
```

Everything is seeded, so these commands reproduce the numbers exactly. Per-game CSVs are git-ignored and regenerated by the same commands.

## Honesty notes

- **Separate seed ranges:** development 0–9,999; opponent-model fitting 2,000,000,000+; tuning 3,000,000,000+; held-out 1,000,000,000+.
- **The held-out set was used once.** `results/m6/final/HELD_OUT_USED.json` records the git commit, and the script refuses to run again.
- **Every run is disclosed:** 57 logged tournament runs over 14 agent versions (including the attacker bots, studied after the held-out test), 29 settings tried in belief experiments, and 6 early runs from before the log existed (`results/experiment_log.jsonl`).
- **Limitations:** opponents are my own bots, and the opponent model was fitted on the same kinds of bots (different seeds). Fair value looks only one card ahead. Ticks stand in for real time. See REPORT.md §6.

## Layout

| Folder | What's in it |
|---|---|
| `figgie/engine/` | Game rules: dealing, order books, matching, settlement. Pure and seeded, no I/O. |
| `figgie/agents/` | Bots, the Bayesian inference and the opponent model. Agents only ever see an `Observation`. |
| `figgie/sim/` | Game runner, parallel tournaments, the experiment ledger. |
| `figgie/analysis/` | Statistics, calibration, milestone evaluations, charts. |
| `web/` | FastAPI + WebSocket server (`server.py`), round logic (`session.py`) and the page (`static/`). |
| `results/` | Every number and chart, as JSON/CSV/PNG. |
| `learn/` | Plain-English lessons on everything here. |
| `tests/` | 103 tests: every rule, conservation properties, no-peeking, calibration, agents, web. |
