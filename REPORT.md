# Reading the table: a Bayesian market maker for Figgie

## 1. The question

Figgie is a card-trading game Jane Street designed to teach trading. Four players each hold 10 cards. One suit is secretly the **goal suit**. Its cards pay $10 each at the end, and whoever holds the most of them takes a $100 or $120 bonus. Nobody knows which suit it is, so the game is about working out what everyone else knows from how they trade.

The question for this project:

> Can a bot that infers the hidden deck from its own cards **and from other players' prices**, and then makes markets around its fair value, beat a bot that only looks at its own cards? By how much, and which parts of it actually matter?

**Short answer.** Yes. On 10,000 held-out games it earned **+$3.65 per game** against three own-hand-only bots (95% CI [+$2.70, +$4.60]). In the same seat on the same deals, it beat the own-hand bot by **+$3.68** [+$3.04, +$4.33]. Nearly all of that edge comes from reading other players. How much each part is worth depends on the opponents, though, and one part (inventory skew) loses money against the strongest field.

## 2. Method

### 2.1 The simulator

The engine follows the official rules on figgie.com: a 40-card deck (12/10/10/8), $200 pot, $50 ante, 10 cards each, and the goal suit is the same colour as the 12-card suit. One card moves per trade, and **every quote in every suit is cancelled after any trade**. The page doesn't cover shorting or negative cash, so the engine forbids both. Trading runs for 240 discrete *ticks*. Each tick, the players act in a freshly shuffled order. Prices are whole dollars, and a new quote must beat the current best unless it replaces your own.

The project has 103 tests, including one for each rule (ties, no shorting, crossing prices, clear-on-trade). A *property test* also plays 200 random games and checks after every action that cash plus pot, and the number of cards in each suit, never change. A further test proves agents can't see hidden information. Two games that differ only in hidden cards give a player the exact same view.

### 2.2 The agents

| Agent | What it does |
|---|---|
| Random | Random legal actions, prices $1–$20. A sanity baseline. |
| Noise | Bids $4–$7, offers $8–$11, takes prices that look cheap. Ignores its cards. |
| Counting | Exact Bayesian beliefs from its own hand, then fair value including the bonus. Takes good prices and quotes ±$2 around value. |
| **MyAgent** | Counting's beliefs **plus** reading opponents' prices, an uncertainty-scaled spread, inventory skew, and adverse-selection awareness. |

**Beliefs from your own hand.** There are only 12 possible layouts. The chance of your hand under each layout is a product of binomial coefficients (multivariate hypergeometric). Normalising gives the exact posterior. On 100,000 fresh deals it is well calibrated (every bucket within about 1.7 standard errors of the diagonal; Brier 0.1769 against 0.1875 for guessing). But your own hand is a weak clue: the top pick is right only **38.4%** of the time, against 25% by chance (`results/m4/`).

**Fair value.** A card of suit *s* is worth P(*s* is goal) × ($10 + ΔBonus). ΔBonus is how much one more card raises my expected share of the bonus. To get it, we spread the goal cards I don't hold at random over the opponents' hands, enumerate every split exactly, and score win, tie and lose. Gaining and losing a card have different values. That difference is what makes the agents chase the majority.

**Reading opponents.** MyAgent tracks each opponent's highest bid and lowest offer in each suit. From 20,000 practice games we measured how these look when a suit is the goal, the 12-suit or another suit, separately for informed, noisy and random players. Opponents' types are hidden, so the likelihood is a **mixture** over the three types. A player whose prices look random is automatically discounted. Each player's evidence is tempered by a weight *w* = 0.5, chosen by belief accuracy (log loss) on separate games, never by profit.

**Market making.** The bid sits at value − *h* and the offer at value + *h*. Here *h* = $1 + 0.2 × $10 × √(p(1−p)), so the spread widens when the suit's payout is uncertain. **Inventory skew** shifts both quotes down by γ × (excess cards) × uncertainty, following Avellaneda–Stoikov. **Adverse selection**: when someone takes MyAgent's quote, it widens that suit's spread by $1 for 20 ticks and nudges up its belief that the taker is informed.

### 2.3 How we evaluated

- **10,000 games per matchup**, with the hero (position 0) rotated through every seat.
- **Separate seed ranges** for each purpose: development 0–9,999; fitting the opponent model 2,000,000,000+; tuning *w* 3,000,000,000+; **held-out 1,000,000,000–1,000,009,999**, used once at the very end. The held-out script writes a lock file recording the git commit, and refuses to run twice.
- **95% confidence intervals** (mean ± 1.96 standard errors), cross-checked with a 10,000-resample bootstrap. They agreed in every matchup.
- **Paired comparisons** for ablations: every variant plays the same deals, so card luck largely cancels.

## 3. Results

### 3.1 Held-out test (`results/m6/final/final.json`)

| Hero vs field | Profit / game | 95% CI | Bootstrap 95% | Win rate |
|---|---|---|---|---|
| **MyAgent vs 3× Counting** | **+$3.65** | [+2.70, +4.60] | [+2.69, +4.58] | 26.2% |
| Counting vs 3× Counting (baseline) | −$0.04 | [−1.04, +0.97] | [−1.05, +0.94] | 25.0% |
| MyAgent vs 3× Noise | +$13.21 | [+11.94, +14.47] | [+11.94, +14.42] | 42.9% |
| MyAgent vs 3× Random | +$207.21 | [+205.88, +208.55] | [+205.88, +208.54] | 97.8% |
| MyAgent vs Counting + Noise + Random | +$74.04 | [+72.86, +75.22] | [+72.86, +75.23] | 46.1% |

**Paired:** MyAgent minus Counting, same seat, same deals: **+$3.68 [+3.04, +4.33]**. The development estimate was +$3.91, so the edge held up on unseen data.

For scale, one game's profit has a standard deviation of about $48, so a $3.65 edge is invisible in any single game. It takes thousands of games to see it.

**Where the money comes from** (held-out, per game, ante $50):

| Matchup | Goal payouts | Bonus | Trading P&L |
|---|---|---|---|
| MyAgent vs 3× Counting | $26.02 | $28.25 | −$0.62 |
| Counting vs 3× Counting | $23.52 | $26.70 | −$0.25 |
| MyAgent vs 3× Noise | $25.75 | $49.78 | −$12.32 |

Against CountingAgents, MyAgent doesn't win by out-trading anyone. It **ends up holding better cards**: +$2.50 of goal payouts and +$1.55 of bonus per game over the baseline. Against Noise it deliberately overpays (−$12.32 in trading) and collects about twice the bonus of an average player ($49.78, against $26.70 for a CountingAgent among equals).

How the agent was built, one piece at a time, on development seeds (`results/m5/steps.json`):

![steps](results/m5/steps.png)

### 3.2 Does it really read the table? (`results/m5/beliefs.json`)

| Field (2,000 games each) | Top pick right: first look → end of round | Log loss |
|---|---|---|
| 3× Counting | 43.4% → **55.0%** | 1.259 → 1.141 |
| 3× Noise | 40.0% → 40.5% | 1.290 → 1.287 |
| 3× Random | 39.8% → 39.6% | 1.289 → 1.296 |

Against informed players it learns a lot. Against players with nothing to reveal, it correctly learns almost nothing.

### 3.3 Ablations (`results/m6/ablations.json`, development seeds, paired)

The value of each part is the full agent's profit minus the profit with only that part switched off.

![ablations](results/m6/ablations.png)

| Part | vs 3× Counting | vs Counting + Noise + Random |
|---|---|---|
| Reading opponents (public info) | **+$5.19** [+4.55, +5.82] | **−$5.02** [−6.16, −3.88] |
| Inventory skew | −$0.62 [−0.98, −0.25] | **+$2.14** [+1.17, +3.11] |
| Adverse-selection awareness | +$0.32 [+0.09, +0.54] | **+$3.44** [+2.58, +4.30] |

**The parts change sign with the opponents.** That's the most interesting result in the project.

- **Against informed players**, reading them is worth over $5 a game. Skew costs money because Figgie scores average profit with no risk penalty, so shading quotes away from fair value just gives up edge.
- **At the mixed table** (which contains a Random player), reading opponents *costs* $5.02. A diagnostic split (`results/m6/diag/`) shows why in accounting terms. With public info, MyAgent holds better cards (+$1.47 goal payouts, +$2.52 bonus) but makes **$9.00 less from trading**, mostly because the Random player loses $9.56 less. My guess is that sharper beliefs concentrate MyAgent's buying in one suit, so it harvests less from the random player's mispriced quotes. **I haven't proven this.** Skew and adverse-selection widening both help here, presumably because they protect against a counterparty whose trades are unpredictable.

### 3.4 How exploitable is it? (`results/exploit/`, added after the held-out test)

I built an **ExploiterAgent**: an exact copy of MyAgent (a test checks they play identically) plus tricks aimed at MyAgent's main weakness, which is that it believes prices. **Fake bid**: flash a $14 bid on the suit it thinks is worthless. **Fake offer**: flash a $1 offer on the suit it thinks is the goal. **Trust farming**: take prices at a small loss early on, so MyAgent rates it as informed. Each attack is paired against the trick-free clone on the same 10,000 development games:

| Attack | A. Attacker's gain vs 3× MyAgent | B. MyAgent's profit change (victim) | C. Control: attacker vs 3× Counting |
|---|---|---|---|
| fake bid | −$5.09 [−$5.36, −$4.82] | +$1.24 [+$1.07, +$1.41] | −$4.76 [−$4.98, −$4.54] |
| fake offer | −$6.57 [−$6.94, −$6.19] | +$1.77 [+$1.53, +$2.01] | −$6.50 [−$6.82, −$6.17] |
| trust farming | −$0.04 [−$0.46, +$0.38] | −$0.38 [−$0.75, −$0.01] | +$0.85 [+$0.49, +$1.20] |
| trust farming + fake bid | −$5.73 [−$6.21, −$5.25] | +$0.78 [+$0.39, +$1.17] | −$2.91 [−$3.31, −$2.51] |
| all tricks | −$11.49 [−$12.05, −$10.92] | +$2.48 [+$2.04, +$2.91] | −$8.73 [−$9.22, −$8.24] |

![exploit](results/exploit/explore.png)

- **Spoofing backfires.** Quotes here are firm, so other players trade against the fakes. The spoofer buys worthless cards at $14 and sells goal cards at $1, and MyAgent ends up *richer*.
- **The lies do work, a little.** With every trick on, MyAgent's top pick at the bell falls from 54.0% to 51.2% (`beliefs.json`, 2,000 games). The cost of the fake quotes is far larger than anything that dent gains.
- **Trust farming isn't really deception.** It also helps against CountingAgents, who ignore quotes, so it's mostly a more aggressive trading style.
- **Confirmation on fresh seeds (4,000,000,000+).** The attacker's best option (trust farming) earned it +$0.05 [−$0.38, +$0.47] per game and changed MyAgent's profit by −$0.47 [−$0.83, −$0.10]. That's a small nuisance, about 13% of MyAgent's edge, and it doesn't profit the attacker.

**Caveat.** This result depends on quotes being firm. In a market where a fake quote can be pulled before anyone trades on it, MyAgent's "highest bid ever shown" memory would be easy to abuse. The defence would be to weight quotes that actually trade more heavily than quotes that are only shown.

## 4. What didn't work

1. **Hand-made opponent likelihood (v1).** "A seller of hearts probably holds many hearts." In an exploratory run (recorded in the experiment log; that code was later replaced) this *reduced* belief accuracy against CountingAgents, and made it worse the more weight it got. The buyer and seller of the same trade pull in opposite directions, and it ignored price.
2. **Trade-only naive Bayes (v2).** Learned from 20,000 practice games, it improved end-of-round log loss only from 1.297 to 1.290 (experiment log). Trades are rarer and noisier than quotes.
3. **Two-type mixture (v3a).** It lumped Noise and Random together and got worse beliefs against Random. Splitting them into three types fixed it.
4. **Strong adverse-selection belief boost.** Treating every taker as informed made the bot trust *random* traders most. The boost was cut from 1.0 to 0.25, chosen by belief accuracy.
5. **Market making alone** was slightly worse than CountingAgent's fixed ±$2 quotes: −$0.30 [−0.46, −0.14] per game.
6. **A bug the tests caught.** CountingAgent could post an offer below its own bid. It's fixed, and a test now checks the smart agents never send an illegal action.

## 5. How much was tried (`results/m6/variants.json`, `results/experiment_log.jsonl`)

- **33** tournament runs logged automatically, over **8** distinct hero agents (Counting, four build steps, three ablations).
- **6** earlier runs happened before the log existed (4 baseline matchups, 2 CountingAgent probes).
- **29** settings tried in offline belief experiments, across 4 versions of the opponent model: 3 values of *w* for v1, 7 values of *w* for each of v2, v3a and v3b, 3 values of the adverse-selection boost, and 2 one-off analyses.
- Never tuned, set once by judgment: spread base ($1), uncertainty factor (0.2), take edge ($0.50), skew γ (0.1), widening ($1 for 20 ticks), and Counting's ±$2 margin.
- The final agent was fixed (full spec, git `b5ef6f3`) before the held-out set was touched. The held-out set was run **once**.
- The counts above are as of the held-out test. The later attacker study (§3.4) added runs, bringing the ledger to 57 runs over 14 agents. It used its own seeds and doesn't touch the held-out result.

## 6. Limitations

- **The opponents are my own bots.** The opponent model was fitted on practice games against the same kinds of bots it's evaluated against (different seeds, same behaviours). Against humans, or bots that bluff, it would need refitting and might not help at all.
- **The edge is small:** about 7% of the ante per game against the strongest field.
- **Naive Bayes treats evidence as independent.** It isn't. The weight *w* patches over this rather than modelling it.
- **Fair value is one card at a time.** Buying two cards can be worth more than twice one, and the agent doesn't plan for that. It also assumes opponents' goal cards are spread at random, even though their trades say something about where those cards are.
- **Ticks are not real time.** Real Figgie is a 4-minute race where speed matters. Here everyone acts once per tick in random order.
- **The ablation results depend on the field.** I tested two fields. A different mix could rank the parts differently.

## 7. Reproduce it

```bash
make setup && make check   # install, lint, type-check, 103 tests
make m3 m4 fit m5          # baselines, calibration, opponent model, agent build
uv run python -m figgie.analysis.m6 ablations
uv run python -m figgie.analysis.m6 variants
# The held-out run is locked after its single use (results/m6/final/HELD_OUT_USED.json).
```

Every run is seeded, so these commands reproduce every number in this report exactly.
