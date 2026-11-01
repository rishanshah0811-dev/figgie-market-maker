# 06 · Ablations and honest evaluation

**In one sentence:** Switch parts off one at a time to see what each is worth, then test the final version once, on data you've never touched.

**Why it matters for trading:** Every quant has a backtest that looked brilliant and lost money live. Interviewers want to know you can tell a real edge from a lucky or overfitted one.

## The analogy

A cake tastes great. Was it the vanilla? Bake it again without vanilla, using the same oven and the same eggs. The difference is what the vanilla is worth. That's an **ablation**. "Same oven, same eggs" is the **paired** part: every version of MyAgent plays the *same* 10,000 deals, so card luck mostly cancels.

## The formula

Value of a part = mean over games of (**profit with it − profit without it**)

95% CI = mean ± 1.96 × s_d / √n

- **s_d**: the standard deviation of the *differences*, not of the profits.
- Profits swing about ±$48 per game, but the differences swing far less, because both versions got the same cards. So the paired CI is much tighter.

**Worked example** (`results/m5/steps.json`): MyAgent's profit against 3 Counting has CI ±$0.94. The paired "MyAgent minus Counting" CI is only ±$0.65. Same data, sharper answer.

## What we found

| Part | vs 3 Counting | vs mixed table |
|---|---|---|
| Reading opponents | **+$5.19** | **−$5.02** |
| Inventory skew | −$0.62 | +$2.14 |
| Adverse selection | +$0.32 | +$3.44 |

The same part can help against one crowd and hurt against another. A good trader asks "worth how much, *against whom*?"

## The held-out test: why "only once" matters

We tried 8 agent versions and 29 belief settings on the development games. Pick the best of many tries and some of its edge is luck. That's **overfitting**, the same trap as **p-hacking**: try enough things and something looks significant by chance.

The fix: lock away fresh seeds (1,000,000,000 and up), pick the final agent *first*, then run once. The script records the git commit and refuses to run a second time.

**Result:** development said +$3.91 a game. Held-out said **+$3.65 [+2.70, +4.60]**. A little lower, as you'd expect after selection, but clearly real.

## Interview questions you could be asked

1. **Your backtest made 20% a year. What would you check first?** How many variants were tried, whether the parameters were picked on the same data, and how it does on data held out from the start.
2. **Why use paired comparisons?** Both versions face the same randomness, so the noise cancels and small differences show up with far fewer games.
3. **A feature helps in one test and hurts in another. Keep it?** It depends on which environment you expect. Report both and say why. Don't hide the bad one.
