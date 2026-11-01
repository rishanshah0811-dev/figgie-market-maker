# 05 · Fair value and market making

**In one sentence:** Work out what a card is worth *to you*, quote a buy price a bit below and a sell price a bit above, and learn from the prices other people show.

**Why it matters for trading:** This is the job of a market maker at Optiver or SIG: always quote two prices, earn the gap, and don't get picked off by people who know more.

## 1. Fair value = probability × (payout + majority bonus)

**FV(s) = P(s is goal) × ($10 + ΔBonus)**

- **P(s is goal)**: from our Bayesian beliefs (lesson 04).
- **$10**: every goal card pays this at the end.
- **ΔBonus**: how much *one more card* raises your expected share of the bonus. This is the **marginal value**.

Example: clubs is the goal (10 cards) and you hold 3. The other 7 are spread over 3 players, so someone almost always has 3 or more. Your expected bonus is **$25**. With a 4th club it jumps to **$87**. So in that spot the 4th club is worth $10 + $62 = **$72**. A 7th club is worth only about $10, since you've already won.

That's why buying and selling values differ. Gaining a card near the majority line is worth a lot, but losing one when you're far from it costs little.

## 2. Reading other players

Your own 10 cards are a weak clue (top pick right 38%). Other players' prices are a second clue. MyAgent remembers each opponent's highest bid and lowest offer per suit. From 20,000 practice games we measured how those look when a suit is the goal versus not, separately for informed players, casual noise traders and random traders. Since we don't know who's who, the model averages over all three (a *mixture*). A player whose prices look random ends up counting for very little.

**Result:** against 3 CountingAgents, MyAgent's top pick goes from **43.4% at its first look to 55.0% by the end** of the round (`results/m5/beliefs.json`, 2,000 games). Against Noise or Random it barely moves (40.0% → 40.5%, 39.8% → 39.6%): there is nothing to learn, so it learns nothing. (The first look can come after others have already quoted at tick 0, which is why it starts above the pure own-hand 38%.)

My first try failed: a hand-made rule actually made beliefs *worse*. The second try used only trades, and it barely helped. Measuring beat guessing.

## 3. Market making, inventory and adverse selection

- **Spread**: bid = value − h, offer = value + h. MyAgent widens h when it's unsure.
- **Inventory skew (Avellaneda–Stoikov)**: real market makers shade prices down when they hold too much, because inventory is *risk*. **Our test: it cost $0.59 a game** [−0.97, −0.21]. Figgie pays on average profit only, with no penalty for risk, so shading prices away from fair value just gives up edge.
- **Adverse selection**: if someone eagerly takes your price, they may know more than you. MyAgent widens its quotes in that suit for a while. **Worth +$0.32 a game** [+0.09, +0.54].

## The scoreboard (10,000 games each, vs 3 CountingAgents)

| Step | Profit per game | Gain vs previous step |
|---|---|---|
| CountingAgent | −$0.04 | |
| + market making | −$0.34 | −$0.30 |
| + public info | +$4.18 | **+$4.52** |
| + inventory skew | +$3.59 | −$0.59 |
| + adverse selection | **+$3.91** [+2.97, +4.85] | +$0.32 |

## Interview questions you could be asked

1. **Why might a card be worth more than $10 even though it pays $10?** If it's likely the goal and it helps you win the majority, it also carries part of the $100–$120 bonus.
2. **What is adverse selection?** Your trades happen most often with people who know more than you. Each fill is a hint that your price was wrong.
3. **When does an inventory penalty make sense?** When you care about risk, not just average profit, as real firms with capital limits do. In a game scored on average profit it costs money, and we measured how much.
