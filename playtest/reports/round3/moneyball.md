# Round 3 playtest: The Moneyball GM

Bottom line: owner money does not buy results, and the forecast is not honest. Over seven seasons I chose $3M of owner money in total. The owner actually paid in $22.3M and ended with wealth of -$1.8M.

## 1. Run summary

Seed 301, Crossroads County (c025, Indianapolis), owner wealth $20.7M. Poor coach and GM at the start. Travel from 2031 on: `300 commercial standard 0`, which cut T3 fatigue from 1.74 to 0.71 points for $86k.

- 2030, T2: the game starts after the June decisions, so I chose nothing. 17th, 33 pts, relegated.
- 2031, T3: $0 as a baseline, title objective. 2nd, 55 pts, not promoted. Owner paid in $2.75M.
- 2032, T3: +$3M to test spending, title objective. 1st on goal difference, promoted. Owner paid in $3.60M.
- 2033, T2: $0 as a baseline, top_half objective. 13th, 44 pts. Owner paid in $2.44M.
- 2034, T2: +$6M, title objective. Fired the GM on 1 March when the game suggested it. 11th, 43 pts. Owner paid in $6.71M.
- 2035, T2: dividend refused, so $0, survival objective. 11th, 44 pts. Owner paid in $5.92M.
- 2036, T2: -$788k dividend, fired the coach, survival objective. 12th, 43 pts.

## 2. Bugs

- **The owner's wealth goes negative.** It was -$739,317 on 1 July 2036 and -$1,796,954 by July 2037. Nothing happens: no bankruptcy and no event.
- **Dividends never pay out.** After `decide budget -788000` and `decide budget -637000`, status still showed `figure $0` and no dividend reached the ledger.
- **The minimum shown is outside the allowed range.** `decide budget -587966` (the minimum the game printed) returned `refused: owner_figure_usd must be between -587965.74 and 5841160.17`.
- **The prompt goes stale.** By 15 June 2035 cash was $0, but the prompt still offered min -$587,966. `decide budget -587965` returned `must be between 0.0 and 5806131.69`.
- **History adds owner money to revenue.** For 2034, `history` shows revenue $18.18M and `finances` shows $11.48M. "Profit" always equals minus the owner money.

## 3. Confusing or missing information

- **"Owner money likely needed $0" was wrong in every season.** It leaves out severance and net transfer fees. In 2035, figure $0 brought $4.6M in severance and $5.9M of owner money.
- **The table does not mark promotion places.**
- **Firing has no stated cost.** Staff costs reached $1.37M in 2035 against about $0.55M in a normal year.
- **Status shows the old figure after a tier change.** It added last year's $3M to the new squad budget.

## 4. Balance and realism

- **Money does not buy points in T2.** I had 44 pts at $0, 43 at +$6M and 44 at $0 the next year. The $6M raised the wage bill from $7.8M to $13.1M, but attack fell from 77.7 to 73.6 and defense from 88.6 to 85.3. The GM sold his best two players (ability 106 and 102) and signed backup goalkeepers on $1.7M.
- **Spending has a delayed cost.** In 2035 the club released the 2034 signings for $4.6M severance, one of them a 22-year-old with ability 108. The real cost of the $6M season was about $10.6M.
- **Relegation forces a fire sale.** The club released its best player (ability 146) and a 20-year-old with ability 90.
- **The GM ignores positions.** The club often had 3 to 5 goalkeepers.
- **Any firing resets owner confidence to 0.60.** Before the GM firing it was 0.30, so this is an easy exploit. A better coach or GM made no measurable difference.
- **The T3 spend is the only result money may have bought.** +$3M took the club from 55 to 60 pts, which is within noise.
- **The $0 stance runs at a loss.** It loses $1M to $5M a year.

## 5. What I wanted to do but couldn't

- Cap the GM's wages, or protect key players from sale.
- See severance and transfer fees in the forecast.
- Make the June 2030 decision.
- Stop mid-season. `advance decision` runs the whole season.
- See firing costs or the replacement candidates before I fire.

## 6. Scores

- Fun 4
- Clarity 3
- Control 2
- Realism 3
