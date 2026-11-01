# Start here

## The whole project in one paragraph

We build a computer version of Figgie, a card-trading game from Jane Street. First comes the **engine**, which deals cards, keeps the bids and offers, matches trades and pays out. Then come **bots**: some dumb ones as a baseline, and one smart bot (`MyAgent`). `MyAgent` works out the odds of each hidden deck layout from its own cards and from what it sees others trade, then **makes markets**: it quotes a buy price and a sell price around what it thinks a card is worth. We run tens of thousands of games and use statistics to show whether `MyAgent` really wins and which of its parts matter. Last, a browser demo lets you play against it and see its probabilities change live.

## Lesson order

1. [01 · What is Figgie?](01-what-is-figgie.md)
2. [02 · The engine: books, trades and settlement](02-the-engine.md)
3. [03 · Simulating thousands of games, and how sure we are](03-simulation-and-confidence.md)
4. [04 · Bayesian inference: guessing the deck from your hand](04-bayesian-inference.md)
5. [05 · Fair value and market making](05-fair-value-and-market-making.md)
6. [06 · Ablations and honest evaluation](06-ablations-and-honest-evaluation.md)
7. [07 · The web demo: playing against the bot live](07-the-web-demo.md)
8. [08 · Spoofing: can you lie to a bot that reads prices?](08-spoofing-and-exploitability.md)

The full write-up of results is [REPORT.md](../REPORT.md).

Look up any word in the [Glossary](GLOSSARY.md).
