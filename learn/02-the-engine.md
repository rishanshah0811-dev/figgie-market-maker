# 02 · The engine: books, trades and settlement

**In one sentence:** The engine is the referee. It deals the cards, keeps the bids and offers, makes trades happen, and pays everyone at the end.

**Why it matters for trading:** Every real exchange has a **matching engine** like this. If the referee has a bug (say, money appears from nowhere) every result built on top of it is worthless.

## The order book, simply

Picture a whiteboard with four columns, one per suit. Each column has two slots: the **best bid** (highest price someone will pay) and the **best offer** (lowest price someone will sell at).

- To post a bid, it must be *higher* than the one already there. That's "pennying": beating someone by $1.
- If you bid at or above the offer, you've agreed to their price. A trade happens at **their** price, not yours.
- After any trade the whole whiteboard is wiped. Everyone has to think again.

That last rule matters. A quote that was safe a second ago might be stale now, because a trade just revealed new information.

## Rules the engine enforces

| Rule | What happens if you break it |
|---|---|
| Can't sell or offer a suit you hold none of (no shorting) | Rejected |
| Can't bid more cash than you have | Rejected |
| Can't trade with yourself | Rejected |
| New quote must beat the current best | Rejected (unless it's your own quote) |

Rejected actions don't crash the game. They're counted, and play goes on.

## Worked example

Start: everyone has $300 cash after paying the $50 ante, and the pot holds $200.

1. Player 0 bids $7 for clubs. Player 1 sells (**hits the bid**).
2. Cash: player 0 → $293, player 1 → $307. One club moves from 1 to 0.
3. Every quote in every suit is wiped.

Check: total cash + pot = 293 + 307 + 300 + 300 + 200 = **$1,400** = 4 × $350 start. Nothing was created or destroyed.

## Invariants: our safety net

An **invariant** is something that must *always* be true. Ours:

- cash + pot never changes
- nobody's cash or card count goes below zero
- the cards in each suit always add up to the layout
- at the end, profits sum to exactly $0

The **property test** plays 200 random games (about 20 trades each) and checks all of these after *every single action*. Bonus splits use exact fractions, so $100 ÷ 3 adds back to exactly $100 with no rounding dust.

## Interview questions you could be asked

1. **Why does a crossing bid trade at the resting offer's price?** The person who posted first set the price, and the newcomer agreed to *at least* that much. Real exchanges work the same way, which rewards people for posting quotes.
2. **Why might an exchange wipe all quotes after a trade?** A trade is new information. Old quotes were set before it, so they may now be mispriced. Wiping stops people being picked off on stale prices.
3. **How would you test a matching engine?** Unit tests for each rule, plus property tests that check conservation laws (money, inventory) across many random action sequences.
