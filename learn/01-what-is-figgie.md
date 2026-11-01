# 01 · What is Figgie?

**In one sentence:** Figgie is a card game where four players trade cards for 4 minutes, trying to work out which suit is secretly valuable before everyone else does.

**Why it matters for trading:** Jane Street made it to teach exactly what traders do all day. You have partial information, other people have different partial information, and prices leak what they know.

## The game, simply

Think of a school swap market for trading cards. Nobody knows which card will be "the rare one" until the bell rings. You only know the cards in your own pocket. But if a kid keeps buying one type of card at high prices, you start to wonder what they know.

The rules:

- **Deck:** 40 cards, 4 suits. One suit has 12 cards, two have 10, one has 8. Which suit is which is secret and random.
- **Goal suit:** the suit with the *same colour* as the 12-card suit. Spades and clubs are black, hearts and diamonds are red. If spades has 12 cards, clubs is the goal suit. The goal suit therefore always has 8 or 10 cards, never 12.
- **Pot:** everyone pays $50 in (4 players), so the pot is $200. Each player gets 10 cards.
- **Trading:** for 4 minutes anyone can post a **bid** (a price they'll buy at) or an **offer** (a price they'll sell at) on any suit. Someone else can accept it. One card moves per trade. **After any trade, every bid and offer on the table is wiped.**
- **End:** each goal-suit card pays $10 from the pot. Whoever holds the most goal-suit cards takes the rest of the pot (the **bonus**: $100 or $120). Ties split it.

Only the goal suit is worth anything. The other three suits are worth $0.

## Worked example (no trading)

Spades has 12 cards → **clubs is the goal suit**. Say clubs has 10 cards, so the bonus is 200 − 10×10 = **$100**.

| Player | Clubs held | $10 payouts | Bonus | Got back | Paid in | Profit |
|---|---|---|---|---|---|---|
| A | 4 | $40 | $100 | $140 | $50 | **+$90** |
| B | 3 | $30 | $0 | $30 | $50 | −$20 |
| C | 2 | $20 | $0 | $20 | $50 | −$30 |
| D | 1 | $10 | $0 | $10 | $50 | −$40 |

Profits add to $0. Figgie is **zero-sum**: one player's gain is someone else's loss. That's why we expect random bots to average $0.

## The clever bit

Holding lots of one suit is a clue. If you have 6 spades out of 10 cards, spades is probably the 12-card suit, which makes clubs probably the goal. Later we'll turn that hunch into exact probabilities.

## Interview questions you could be asked

1. **Why can't the 12-card suit be the goal suit?** The goal is defined as the *other* suit of the same colour as the 12-card suit, so it has 10 or 8 cards.
2. **Why is the bonus bigger when the goal suit has 8 cards?** The pot is fixed at $200. Fewer goal cards means less paid out at $10 each, so more is left over: 200 − 80 = $120.
3. **What's a goal card worth to you, roughly?** $10 for sure *if* the suit is the goal, plus a slice of the bonus if that card helps you win the majority. So the value depends on both probability and your position.
