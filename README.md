# Figgie: a Bayesian market-making agent

A simulator of [Figgie](https://figgie.com), Jane Street's card-trading game, plus a set of trading
bots and one agent that infers the hidden deck from what it sees and makes markets around fair value.

> Work in progress. Results, charts and the write-up will land here as milestones complete.

## Setup and run

Needs Python 3.11+ and [uv](https://docs.astral.sh/uv/).

```bash
make setup   # install dependencies into .venv
make check   # lint + type check + all tests
```

## Layout

| Folder | What's in it |
|---|---|
| `figgie/engine/` | Game rules: dealing, order books, matching, settlement. Pure and seeded. |
| `figgie/agents/` | Bots. Each sees only what a real player would see. |
| `figgie/sim/` | Runs many games and tournaments in parallel. |
| `figgie/analysis/` | Statistics, charts and the report. |
| `web/` | Play against the bots in your browser. |
| `learn/` | Plain-English lessons on everything here. Start at `learn/00-START-HERE.md`. |
