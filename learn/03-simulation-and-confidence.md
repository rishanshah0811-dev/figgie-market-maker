# 03 · Simulating thousands of games, and how sure we are

**In one sentence:** One game tells you almost nothing, so we play 10,000 and use a confidence interval to say how sure we are about the average.

**Why it matters for trading:** A strategy that made money last week might just have been lucky. Quant firms care far more about *how sure* you are than about one big number.

## The analogy

Flip a coin 10 times and get 7 heads. Is it rigged? Can't tell. Flip it 10,000 times and get 7,000 heads, and you know. More games shrink the luck. A confidence interval tells you *how much* luck is left.

## The formula

95% confidence interval = **x̄ ± 1.96 × s / √n**

- **x̄** ("x-bar"): the average profit over all games.
- **s**: the standard deviation. How much one game's profit typically swings.
- **n**: the number of games.
- **s / √n**: the *standard error*. How much the **average** would swing if we redid the whole experiment.
- **1.96**: the number that captures the middle 95% of a bell curve.

## Worked example (our real Milestone 3 numbers)

Random vs 3 Randoms, 10,000 games (from `results/m3/random_self.json`):

- x̄ = +$0.56, s = $61.9, n = 10,000
- standard error = 61.9 / √10,000 = 61.9 / 100 = **$0.62**
- interval = 0.56 ± 1.96 × 0.62 = 0.56 ± 1.21 = **[−$0.66, +$1.77]**

One game swings by ±$62, yet we pin the average down to about ±$1. The interval contains $0, which is what a fair, bug-free game should give. ✅

To halve the interval you need **4×** the games, because of the √n.

## The bootstrap: a second opinion

The formula assumes a bell curve. The bootstrap doesn't. It pretends our 10,000 results *are* the world, draws 10,000 games from them at random (repeats allowed), and averages. Do that 10,000 times and see where the middle 95% of those averages land. We got **[−$0.66, +$1.77]**, the same as the formula, so we can trust it.

## Bonus finding: what "edge" looks like

Noise vs 3 Randoms made **+$53.53 a game** [+52.58, +54.47]. Yet Noise ended with *fewer* goal cards than average. All its profit came from trading (+$71.88). An average card is worth $200 ÷ 40 = **$5**. Random bids $1 to $20 at random, about $10.50 on average, and Noise happily sells to it. **Edge** = trading at prices better than what the thing is worth.

## Interview questions you could be asked

1. **Your strategy made $2/game over 100 games, with a per-game std of $60. Is it good?** Standard error = 60/√100 = $6, so the CI is about 2 ± 12. Can't tell it from zero. Need far more games.
2. **Why rotate seats between games?** So no strategy benefits from a lucky seat or turn order. Every agent sits everywhere equally often.
3. **Why use fixed seeds?** So anyone can rerun and get the exact same numbers. That makes results checkable and bugs findable.
