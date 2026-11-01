# CV bullet options

Three options, each in the form **action + method + scale + measured result**. Pick one, or use A as the lead bullet with B or C under it. Every number comes from [`results/headline.json`](results/headline.json), and the table at the bottom gives the source of each.

**A. The agent (lead with the result)**

> Built a Bayesian market-making agent for Jane Street's Figgie in Python that infers the hidden deck from opponents' quotes using an exact 12-layout posterior and a fitted mixture likelihood; beat an own-hand Bayesian baseline by $3.68 per game (95% CI $3.04–$4.33) on 10,000 held-out games.

**B. The engineering (lead with scale)**

> Engineered a seeded, multi-core Figgie simulator (per-suit order books, clear-on-trade matching, exact-fraction settlement) with 94 tests including property-based cash and card conservation checks, and ran 306,000 tournament games to compare 8 agent variants with 95% confidence intervals and bootstrap checks.

**C. The research rigour (lead with method)**

> Designed a leak-free evaluation for trading bots (separate fitting, tuning and held-out seed ranges; paired ablations; a single locked held-out run; all 33 runs disclosed) and showed that reading opponents is worth +$5.19 per game against informed players but −$5.02 at a table with a random trader.

## Where each number comes from

| Number | Meaning | Source |
|---|---|---|
| $3.68, $3.04–$4.33 | MyAgent minus CountingAgent, same seat and deals, held-out | `results/m6/final/final.json` → `my_minus_counting_paired` |
| 10,000 | held-out games, seeds 1,000,000,000+ | `results/m6/final/final.json` → `games` |
| 12 | possible deck layouts (4 choices of 12-suit × 3 of 8-suit) | `figgie/engine/cards.py`, `tests/test_cards.py` |
| 94 | automated tests | `results/headline.json` → `scale.tests` |
| 306,000 | tournament games simulated (logged runs + 4 baseline runs) | `results/headline.json` → `scale` |
| 8 | distinct agent variants evaluated | `results/m6/variants.json` |
| 33 | logged tournament runs | `results/m6/variants.json` |
| +$5.19 / −$5.02 | value of reading opponents vs 3× Counting / mixed table | `results/m6/ablations.json` |

## If an interviewer asks "what would you do next?"

- Model *joint* evidence instead of treating each player's prices as independent (naive Bayes is the biggest simplification).
- Plan beyond one card: buying two goal cards can be worth more than twice one.
- Work out why reading opponents costs trading profit at the mixed table (the report has a hypothesis, not proof).
- Test against human play or bots that bluff, where the fitted opponent model may not transfer.
