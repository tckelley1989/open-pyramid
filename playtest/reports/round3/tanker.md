# Round 3: The Asset Stripper (tanker)

Seed 308, Meadowlands United (c004, Tier 1). 6 seasons each. Strip: max dividend, profit, cheapest travel. Control: figure 0, auto objective, default travel. Season 2030's budget was locked at +$9.74M in both.

## 1. Side by side ($M; owner money: + = owner put in, - = dividend; wealth and cash at end of season)

| Season | Strip tier/finish | Strip rev | Strip owner $ | Strip wealth | Strip cash | Control finish | Control rev | Control owner $ | Control wealth | Control cash |
|---|---|---|---|---|---|---|---|---|---|---|
| 2030 | T1, 1st (lost final) | 128.7 | +9.7 | 1,699.8 | 17.9 | 1st, champ | 129.3 | +9.7 | 1,699.8 | 17.1 |
| 2031 | T1, 3rd | 225.5 | +25.5 | 1,674.3 | 11.8 | 1st, champ | 268.4 | +4.7 | 1,695.2 | 12.5 |
| 2032 | T1, 1st, champ | 220.8 | +57.0 | 1,617.3 | 12.8 | 1st, champ | 296.6 | +21.0 | 1,674.1 | 11.5 |
| 2033 | T1, 1st, champ | 277.9* | -12.8 | 1,630.1 | 94.5 | 1st, champ | 305.5 | 0 | 1,674.1 | 88.0 |
| 2034 | T1, 11th | 193.2 | -88.8 | 1,718.9 | 87.5 | 2nd, champ | 289.9 | 0 | 1,674.1 | 73.8 |
| 2035 | T1, 16th (3 pts clear) | 162.1* | -87.5 | 1,806.4 | 110.2** | 1st (102 pts), won final | 220.6 | +8.7 | 1,665.5 | 29.6** |

\* includes transfer sales ($77.6M in 2033, $26.1M in 2035). ** at 2 June 2036, before June costs.

## 2. Bugs or crashes

No crashes.
- **The minimum figure shown is refused.** The prompt shows `figure min $-31,606,762`. Entering that gives "must be between -31606761.84...". Every year I had to subtract $1.
- **The dividend turned into a cash call.** In 2031 and 2032 my max dividend was capped at end-of-season cash ($17.9M, then $11.8M). The GM then spent $24.6M and $45.7M on transfers on 1 July. Cash went negative, and the owner covered it automatically: $25.5M and $57.0M of `owner_equity`, with no dividend paid. The forecast said "owner money likely needed $0" both years.
- **The GM ignored the squad budget under a profit objective.** The 2032 wage bill was $158.6M against a squad budget of $134.4M. He bought back a player for $26.4M a year after selling him for $13.5M.
- **`fire_gm` asks every month and stops the clock.**

## 3. Confusing or missing information

- History says "finished 1/20; Tier 1 champion Real Bronx River". The title goes to the playoff winner, and nothing explains that.
- Owner confidence was 0.20 after finishing 1st (lost the final) and 1.00 while finishing 11th and 16th on "profit".
- `revenue` counts transfer sales, which inflates the strip years.
- The travel arguments are undocumented, and `window` labels purchases as `sale`.
- Nothing says a dividend is capped at June-30 cash.

## 4. Does stripping pay?

**Yes, but only after three years of losses.** Through 2032 the stripper was $56.8M poorer than the control, covering cash calls instead of getting dividends. Gains start only once the GM sells. Final result: wealth $1,806.4M vs $1,665.5M (+$140.9M), plus $110.2M in club cash vs $29.6M. Over six years: $189.1M of dividends against $92.3M put in.

Where the money comes from (strip 2035 vs control 2035):
- Squad cost $9.6M vs $164.3M, which saves about $155M.
- Transfer sales: +$26.1M (and +$77.6M in 2033, mostly Malik Kim for $49.2M), against -$58.8M for the control.
- Revenue falls only about $85M (commercial $84.3M vs $141.4M), roughly half the cost savings.

Effect on the club: champions to 16th, ratings 154/174 to 111/116, and a squad of $90k fillers. A $10M wage bill still stayed up in Tier 1, which is unrealistic, and 2036 offers $110M more with a $2.25M squad budget.

## 5. What I wanted to do but couldn't

- Set the first season's budget.
- Cap GM transfer spending, or see a monthly cash forecast.
- Sell the club to cash out the $110M.

## 6. Scores

Fun 5, clarity 4, control 4, realism 3.
