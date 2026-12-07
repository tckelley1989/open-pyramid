# Playtest report: The Soccer Purist (seed 104)

## 1. Run summary
Club: Gateway City (Omaha), Tier 2 West. Played seasons 2030, 2031 and 2032 in full.
- 2030: ambition 0.54 (default). Travel: bus up to 300 mi, otherwise commercial, always the night before (forecast $407k). Finished 18/18 with 24 pts and was relegated. Revenue $10.15M, owner money $2.20M, loss $5.92M.
- 2031 (Tier 3): ambition 1.0 to bounce back. Finished 5th, profit $656k, owner money $0.
- 2032: ambition 0.8. Finished 8th, loss $1.11M, cash ended at $485,627. Chose 0.5 for 2033 to stop the losses.

## 2. Bugs or crashes
No crashes.
- **The budget forecast is wrong.** In July 2030, `forecast budget 0.54` showed "owner money likely needed $9,112,072", the whole squad budget, as if revenue were zero. The actual amount was $2.20M. In June 2031 it showed $0 at every ambition, while a similar budget in June 2032 showed $1.2M.
- **A Tier 1 club has negative cash.** `club c013` shows "cash $-69,888,092". My own cash stops at $0.
- **Cash jumps on June 2 with no ledger line:** $0 to $556,509, $820,016 to $967,539, and $0 to $150,462.
- **Contract end dates are ignored.** Players contracted "To 2032-2034" left after one season. In each of two summers, 15 and then 14 of 25 players left.
- The log file is `game.log.txt`. The help text says `<game>.log.txt`.

## 3. Confusing or missing information
- No attendance figures or ticket prices.
- The table has no goals for or against.
- Players show only as IDs. The ability scale is unexplained, so "fatigue penalty 0.81 ability points" means nothing to me.
- Promotion rules are not stated. 5th in Tier 3 gave no playoff.
- Transfers show as one lump of $1.95M, with no fee per player.
- The forecast shows no revenue estimate.

## 4. Balance and realism
References are from memory.

| Item | Game | Real-world reference | Off by |
|---|---|---|---|
| Tier 2 squad budget | $9.1M (mine), $14.3M (Lakes AFC) | USLC payroll about $1.5-3.5M | 3-5x high |
| Top Tier 2 wage | $4.91M (Lakes MF) | USLC best-paid about $250-500k | about 10x |
| Tier 2 depth wage | $265,287, flat for about 20 players | $30-70k | about 5x |
| Tier 3 GK wage | $790,698 | USL1 top about $100k | about 7x |
| Tier 3 depth wage | $57,865 | $25-50k | close |
| Tier 1 squad budget | $171M, $110M | MLS top about $20-45M | 4-8x |
| Tier 2 media income | $2.29M | USLC close to nothing | about 10x |
| Tier 3 media income | $602k | close to zero | very high |
| Tier 2 matchday income | $204k a game (about 8-10k crowd) | USLC average 5-6k | about 1.5x |
| Tier 3 matchday income | about $100k a game | USL1 2-4k crowds | 1.5-2x |
| Relegation drop | squad budget -81%, squad sold | English parachute drop 50-70%, most of the squad stays | too steep |
| Calendar | July to June, Feb games in Omaha and Minneapolis | USL plays March to November | design choice? |

Some numbers are about right:
- 2.6 goals a game over 94 of my matches. Home win 47%, draw 31%, away 22%. Tier 2 draws about 26%.
- Travel: $24k a trip commercial and $55k a trip by charter.
- 0.71 points a game for the relegated side.

## 5. What I wanted to do but couldn't
- Set ticket prices.
- Keep key players after relegation, or use relegation wage clauses.
- Cap wages as a share of revenue.
- Enter playoffs or the US Open Cup.
- Hire the head coach.
- See my own net worth.

## 6. Scores (1-10)
- Fun: 4. Relegation drama, then mostly watching months pass.
- Clarity: 4. The ledger is good, but the forecast misleads.
- Sense of control: 3. One slider, swamped by full squad turnover.
- Realism: 4. Results and travel are believable. Wages, media money and Tier 1 budgets are several times too high.
