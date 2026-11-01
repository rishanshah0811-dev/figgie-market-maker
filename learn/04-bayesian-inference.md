# 04 · Bayesian inference: guessing the deck from your hand

**In one sentence:** Count how many ways each possible deck could have dealt you your exact hand. The decks with more ways are more likely.

**Why it matters for trading:** Fair value starts with probability. If you can't say "clubs is the goal with 39% chance", you can't say what a club is worth.

## The analogy

A friend pulls 5 sweets from a bag without looking, and all 5 are red. Was it the bag with 12 red sweets or the one with 8? Both bags *could* give 5 reds, but the 12-red bag has many more ways to do it. So you lean towards it. That's Bayes' rule.

## The formula

**P(layout | hand) ∝ P(hand | layout) × P(layout)**

- **P(layout)**: the *prior*, what you believed before looking. Here it's 1/12 for every layout.
- **P(hand | layout)**: the *likelihood*, how probable your hand is if that layout is true.
- **P(layout | hand)**: the *posterior*, what you believe after looking.
- **∝** means "proportional to". Work out the right side for all 12 layouts, then divide each by their total so they add up to 1.

The likelihood is a **hypergeometric** count, meaning you draw cards without putting them back:

**P(hand | layout) ∝ C(n♠, h♠) × C(n♣, h♣) × C(n♥, h♥) × C(n♦, h♦)**

- **n** = cards of that suit in the deck (12, 10 or 8). **h** = how many you hold.
- **C(n, h)** = "n choose h", the number of ways to pick h cards from n.

The prior (1/12) and the "all possible hands" bottom line are the same for every layout, so they cancel.

## Worked example: you're dealt 10 spades

- Spades is the 12: C(12, 10) = **66** ways. There are 3 such layouts (the 8 can be ♣, ♥ or ♦), so 3 × 66 = **198**.
- Spades is a 10: C(10, 10) = **1** way. There are 6 such layouts, so **6**.
- Spades is the 8: you can't hold 10 of an 8-card suit, so **0**.

Total = 204. P(spades is the 12) = 198/204 = **97%**, so **clubs is the goal with 97%** (33/34).

A normal hand like ♠4 ♣2 ♥2 ♦2 is much vaguer: clubs comes out at 45/116 = **38.8%**, and each other suit at 20.4%.

## Is it honest? Calibration

We dealt **100,000** fresh hands and grouped the predictions into buckets. In every bucket, the true hit rate matched the prediction to within about 1.7 standard errors. See `results/m4/calibration_4p.png`. When it says 60%, it's right about 60% of the time.

## The big finding

From your own hand alone, the top guess is right only **38.4%** of the time (blind guessing gets 25%). Your hand is a weak clue. The rest of the information is in **what other people do**, so `MyAgent` has to read the trading, not just its cards.

## Interview questions you could be asked

1. **You hold 0 hearts out of 10 cards. What does that tell you?** Hearts is probably not the 12, since there are fewer ways to miss a big suit completely. That makes diamonds less likely to be the goal.
2. **What does "calibrated" mean, and how do you test it?** Of all the times you say p, it happens about p of the time. Bucket predictions and compare each bucket's average prediction with its observed frequency.
3. **Why rebuild the hand you were dealt before doing inference?** Buying a spade doesn't change the deck. Only the random deal carries information about the layout, so you undo your own trades first.
