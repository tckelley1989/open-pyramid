# Playtest round 2: The Moneyball GM

## 1. Run summary

Seed 201, Riverside United (c118, T3 West, metro 4.77M, top T3 cash $1.39M). Seven seasons.

| Season | Tier | Ambition | Budget | Att+Def | Finish | Pts | Owner $ |
|---|---|---|---|---|---|---|---|
| 2030 | 3 | 0.95 | $3.35M | 157 | 3/16 | 53 | 0 |
| 2031 | 3 | 1.0 | $3.76M | 155 | 1st, up | 60 | $0.86M |
| 2032 | 2 | 1.0 | $21.26M | 191 | 5/18 | 58 | $16.98M |
| 2033 | 2 | 0.0 | $6.44M | 187 | 7/18 | 48 | 0 |
| 2034 | 2 | 0.0 | $6.46M | 167 | 15/18 | 35 | 0 |
| 2035 | 2 | 0.5 | $13.22M | 199 | 1st, up | 68 | $2.0M |
| 2036 | 1 | 0.0 | $69.30M | 245 | 14/20 | 38 | $18.4M |

I went to max in 2031 to chase promotion. In Tier 2 I alternated max, min and mid to test whether ambition buys strength. Travel was auto except 2034 (all charter, budget hotels).

## 2. Bugs

- **Tier label flips before the season ends.** On 2032-06-02 the table header read "Tier 2 West" while listing the Tier 3 West clubs. On 2036-06-02 it read "Tier 1 National" while listing the Tier 2 clubs.
- **History "end cash" includes the next season's transfer window.** "2031: end cash $-3,843,743" equals the 2032 ledger's `transfer -$3,843,743`. The same happened in 2032 and 2035. Profit and end cash do not reconcile.
- **The promotion forecast is wrong.** On 2036-06-02 it said "ambition min: owner money likely needed $60,737,035". The actual figure was $18.4M, mostly transfer debt. The forecast uses Tier 2 revenue ($18M), but Tier 1 revenue was $118.9M.
- On 2030-07-01, `forecast budget 0.5` gave owner money equal to the whole budget, as if revenue were zero.
- `forecast travel -5 charter premium -5` is accepted with no error.
- Players with "To 2032" contracts (p009026, p009144) left on 2031-06-30. 12 left and 12 joined each summer.
- `finances` reprints the status block.

## 3. Confusing or missing information

- The owner's wealth is not shown, and money in has no limit. Cash fell to -$16.8M and `owner_equity` topped it back up each month.
- The table does not mark promotion or relegation places.
- Players are IDs only. Departures show no fee or buyer.
- "Edge" and "morale" are never explained. Morale stayed between -0.07 and 0.
- The travel arguments appear only in an error message.

## 4. Balance and realism

- **Hotel tier changes cost and nothing else.** Fatigue at each hotel level:
  - commercial standard 0.91 ($457k), commercial premium 0.91 ($518k)
  - charter budget 0.45, charter standard 0.45
  - bus budget 2.98, bus premium 2.98

  A budget hotel always wins. Auto ($421k, 0.91) beats every manual policy I tried. The 2034 forecast matched the actual bill to the dollar ($925,616).
- **Ambition barely buys strength.** The wage bill equals the budget exactly. The floor wage scales with it: a player with ability 18 earned $121k at ambition 1.0 and $91k at ambition 0. In Tier 2:
  - $21.3M gave Att+Def 191
  - $6.4M gave 187, then 167
  - $13.2M gave 199 and the title

  Variance from the automatic market swamps the decision.
- **Owner money has no limit, so maxing ambition has no real cost.** Nothing trades off against it.
- **Automatic signings are lopsided.** In 2032, $11.77M (55% of the budget) went to a 33-year-old goalkeeper while the best forward was rated 73. In 2036, $49.4M went to three defenders.
- **Ratings never move during a season.**
- **Revenue jumps steeply by tier.** Tier 3 brought in $5-7M, Tier 2 $18-24M, Tier 1 $119M.
- **Data.** Seacoast City (Portsmouth, NH) has Boston's metro population of 5,034,221.

## 5. What I couldn't do

- Spend $12.8M of idle cash without raising ambition.
- Set position priorities or a cap on any one wage.
- See how many clubs go up or down.
- Withdraw profit.

## 6. Scores

- Fun 4
- Clarity 4
- Control 3
- Realism 4
