# Round 3 playtest: The Soccer Purist

## 1. Run summary
Seed 304, Missouri Valley Athletic (Omaha, Tier 2 West, fan-owned, $17.5M owner wealth). Five full seasons (2030-2034), into July 2035. Finishes: 11th, 5th, 11th, 16th, 15th. Owner figures chosen: 0, +3.3M, +3.0M, 0, +1.0M, then -0.5M. I fired the GM and coach in June 2033. Owner wealth fell from $17.5M to $0.8M.

## 2. Bugs or crashes
No crashes.
- **Owner money is about 2.3x what I chose.** I chose $7.3M in total and $16.4M was drawn. 2032: figure $3,000,000, `finances` shows owner money $8,506,375. 2033: figure $0, drawn $836,152. 2034: figure $1,000,000, drawn $3,768,131. The forecast's "owner money likely needed" equals the figure every time, so it never warns you.
- **Dividend ignored.** `decide budget -500000` printed "done", but after the 1 July window status shows `figure $0` and wealth fell by $285k.
- **Cash goes negative on 1 July** (-$3,476,600 in 2032, -$2,917,407 in 2035). Transfer fees are posted before any money comes in, and nothing stops it or warns you.
- **Firing does nothing visible.** After `decide fire_gm yes` and `fire_coach yes`, status still says "general manager average / coach average". No event, no name, no contract shown. Only `staff` rises $1.2M.

## 3. Confusing or missing information
- `advance decision` skipped the whole 2031 window and season in one call. The window happens on 30 June, so you cannot watch it.
- `window` has no contract length or transfer type (loan, buyout), and `events` has no league news (sackings, promotions, record deals).
- `history` does not show who went up or down.
- Do transfer fees come out of the "squad budget" or on top of it? It looks like on top.

## 4. Balance and realism
- **Every fee is exactly 4.0x annual wage** (393/393 sales in 2030, 469/469 in 2031). Real fees depend on contract time left, age and buyer. An expiring 30-year-old goes for near zero, and a 21-year-old on a cheap deal goes for 20-50x wage. This is the biggest realism break in the market.
- **Free agents are 60% of moves** (696 free signings vs 393 sales in 2030). In the EPL and Championship it is about 30-40%. Defensible for lower tiers.
- **No contract renewals.** My best players left free every summer (Ortiz 85, Soto 74, Girard 137, Chen 103). Real clubs extend core players early.
- **Releasing stars.** Federal City United paid $19.2M to release Andrew Long (18, ability 131). He re-signed elsewhere at $12.1M. No real club does that.
- **The GM ignores positions.** It bought a goalkeeper in 4 of 5 windows and carried 3 senior keepers on $2.4-2.5M (about 33% of my wage bill), while midfield starters were 50-65.
- **Tier 1 vs Tier 2 money cliff.** Sonoran United went from a $3M-cash Tier 2 club to Tier 1 champion in two seasons: $118M squad budget, $111M wage bill, $138M cash. The gap to a $7M Tier 2 budget is about 16x. EPL vs Championship is about 4-5x even with parachutes. Promoted clubs won Tier 1 in 2032 and 2033. Real rate: once a generation (Forest 1978).
- **Turnover**: about 8 arrivals per club per summer. Fine for USL, slightly high for the EPL (5-7).
- **Wages** track ability overall (log correlation 0.86). Outliers still break it: a 34-year-old (131) on $13.3M, a 35-year-old (55) on $3.06M, a 17-year-old free agent on $9.6M. The wage floor of $20-40k for ability 60-70 players is USL League One level.
- **Owners.** Rich owners with no ambition: Meadowlands (NY, $348M wealth) is on a "survival" objective, and Atlantic (Miami, $172M) is in Tier 3 with $104k cash.
- **Coach sackings.** Only one GM suggestion in 5 seasons, and none for the coach, while I finished 16th on a promotion objective. Real Championship and USL clubs replace coaches roughly every 1.5-2 seasons.

## 5. What I wanted to do but couldn't
- Offer contract extensions, or tell the GM "extend X" or "don't sell X".
- Set a transfer-fee budget separate from wages, or veto a deal.
- Choose who replaces a sacked coach or GM.
- Watch the window happen.

## 6. Scores
Fun 4, clarity 4, control 3, realism 4.
