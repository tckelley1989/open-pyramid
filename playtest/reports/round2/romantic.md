# Round 2 playtest: The Small-Market Romantic

## 1. Run summary
Seed 202, Lookout SC (Chattanooga, TN, metro 594,530, 0 other pro teams), Tier 2 East. Six seasons played (2030 to 2035), stopped at the June 2036 budget decision. Never promoted, never relegated.

| Season | Ambition | Why | Finish | Owner money |
|---|---|---|---|---|
| 2030 | 0.50 (start) | inherited | 4th, lost playoff final 1-5 | $1.66M |
| 2031 | 0.30 | 4th place cost $4.86M; cut back | 13th, safe by 1 pt | $1.94M |
| 2032 | 0.20 | stop the bleeding | 8th | $1.36M |
| 2033 | 0.30 | modest push | 4th, lost playoff semi 1-2 | $2.07M |
| 2034 | 0.40 | "this is our year" | 16th | $0 (sales funded it) |
| 2035 | 0.25 | retreat | 16th | $2.79M so far |

Travel: Auto, then from 2033 `400 commercial standard 250` (forecast $302,979 vs $286,497 Auto, fatigue 0.77 vs 0.87). Total owner money about $9.8M over six seasons for zero promotions.

## 2. Bugs or crashes
- `forecast travel 0 bus economy 0` prints `error: KeyError: 'economy'`. Raw exception, no list of valid values.
- `forecast budget <x>` before the first season: "owner money likely needed" equals the squad budget at every level (0.5: $7,445,146 / $7,445,146). Revenue is ignored.
- Contracts are ignored. Players under contract leave every June: 2031 lost p009298 (MF, 18, ability 123, to 2032) and p008468 (to 2032); 2032 lost both 144-rated DFs (one to 2034); 2033 lost GK 116 (to 2034) and FW 105 (to 2035). 16 joined and 16 left in the first window.
- `history` "end cash" includes the next season's July transfer. 2034: profit $370,559, then a July 2035 transfer of -$188,330, so end cash shows $182,228. 2034 revenue of $15.0M includes the $4.56M sale, so profit looks positive when operations lost about $4.2M.

## 3. Confusing or missing information
- No owner net worth is shown. "Careful with money" cannot be judged against anything.
- The travel arguments are not documented (`-h` only shows `args`). `9999 charter premium 9999` turned out to mean bus everywhere. I learned the format only from `decide` output.
- Promotion and relegation rules, playoff places, and which matches are playoffs are never shown. I had to work out that May 14/18 were playoff games.
- `events` shows only a short recent window, so I read the log to find results.
- There is no player name, nationality, or history. "p010429" does not build identity.

## 4. Balance and realism
- Losses are structural. Fixed ops plus admin is $3.75M a year at any ambition. Revenue was $9.4M to $11.5M before transfers, so even ambition 0.2 needed $1.36M of owner money. At min ambition in 2035 the forecast still needs $788k.
- Ambition does not translate into strength. 0.30 in 2033 gave attack 102.0 and 4th. 0.40 in 2034 gave attack 89.5 and 16th, because the budget went to a $2.53M goalkeeper.
- The wage structure is odd. Every year, 20 to 23 players sit on one identical floor wage ($160,732, then $86,883, then $168,342) while one or two stars take 30% to 45% of the bill. In 2033 there were two 143-rated MFs on identical $1,903,118 wages.
- Forest City United went 30-2-2 (92 pts) in 2034. That looks like an outlier worth checking.
- Travel choices barely matter: about 0.1 to 0.5 ability points against about $20k to $300k.

## 5. What I wanted to do but couldn't
- Keep a core: protect the 18-year-old 123-rated homegrown midfielder from being sold.
- Set a budget split, for example "spread wages, no superstar".
- Invest in the academy, community, or stadium. Those are the romantic's levers, and academy and stadium are fixed lines.
- See the promotion stakes before choosing ambition.
- Bank a reserve in a good year.

## 6. Scores
- Fun: 4. The two playoff runs felt earned, but the squad reset each summer killed attachment.
- Clarity: 4
- Control: 3. One slider, and its link to results is noisy and sometimes inverted.
- Realism: 4
