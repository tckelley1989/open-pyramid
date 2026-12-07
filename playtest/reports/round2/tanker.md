# Round 2 playtest: The Asset Stripper (tanker)

Seed 209, Los Angeles City (c002, Tier 1, $116M squad budget, $37.0M cash). Six seasons, 2030 to 2035, in each game. Season 2030 ran at the club's preset ambition 0.98 in both games because the first budget decision comes in June 2031.

- **Strip:** ambition 0 from 2031. Travel `99999 commercial budget 99999` (bus everywhere, budget hotel, no night-before trips). Forecast bill: $505,604 vs $2,022,946 for auto.
- **Control:** ambition 0.5, travel auto.

## 1. Run summary

Revenue, owner money, profit and end cash are copied from `finances`/`history` ($M).

| Season | Strip tier/finish | Strip rev | Strip owner $ | Strip profit | Strip end cash | Control tier/finish | Control rev | Control owner $ | Control profit | Control end cash |
|---|---|---|---|---|---|---|---|---|---|---|
| 2030 | T1, 3rd | 118.6 | 9.8 | -39.4 | 96.4 | T1, 3rd | 118.6 | 11.3 | -40.9 | 19.3 |
| 2031 | T1, 1st (champion) | 284.5 | 0 | 124.6 | 102.2 | T1, 1st (not champion) | 200.7 | 0 | 9.4 | -17.7 |
| 2032 | T1, 6th | 199.1 | 0 | 12.8 | 113.0 | T1, 7th | 233.7 | 30.2 | -36.3 | -5.9 |
| 2033 | T1, 3rd | 201.1 | 0 | 15.4 | 114.3 | T1, 7th | 215.5 | 22.3 | -22.7 | -56.5 |
| 2034 | T1, 12th | 182.4 | 0 | -7.9 | 206.4 | T1, 3rd | 176.5 | 72.2 | -70.4 | -46.5 |
| 2035 | T1, 17th | 217.5 | 0 | 66.9 | 242.3 | T1, 10th | 191.4 | 62.7 | -69.4 | -55.8 |
| **Total** | | | **9.8** | **+172.4** | | | | **198.8** | **-230.3** | |

## 2. Bugs or crashes

No crashes. All commands ran in about 3 seconds.

1. **Profit does not reconcile with end cash.** Transfers settled on 30 June are booked to the next season's ledger but already count in that day's end cash.
   - Strip 2030: profit -39.4 plus owner money 9.8 should move cash from 37.0 to 7.4. History shows 96.4, because the +$88.9M of player sales sits in the 2031 ledger.
   - The same sales inflate 2031 revenue to 284.5.
   - The same thing happens in control 2034: -58.6M of transfer spending.
2. **Cash goes negative with no consequence.** Control ended 2033 at -$56.5M and opened 1 July 2036 at -$55.8M. There was no event, warning or insolvency rule.
3. **The owner-money forecast is wrong.** For control, the June decision showed "owner money likely needed $0" for 2032, 2033 and 2035. Actual owner money was $30.2M, $22.3M and $62.7M.
   - In July 2030, `forecast budget 0` said owner money of $61.2M (the full squad budget). In June 2031 it said $0.
4. **Travel has no legal floor and no visible effect.** Bus up to 99,999 miles was accepted, including Los Angeles to Boston by bus.
   - The forecast fatigue penalty was 3.62 points vs 0.65, but all 42 matches in 2030 had identical scores in both games.
   - Cash on 2 June 2031 was identical ($21,701,105) because the owner put in $1.5M less, which exactly absorbed the $1.5M travel saving.
   - The only visible effect was morale (-0.28 vs -0.03).

## 3. Confusing or missing information

- Control finished 1st on 95 points in 2031, but history names Prairie SC as champion. Strip finished 1st on 88 points and was champion. Nothing says playoffs decide the title, and there is no playoff bracket view.
- Player sales are visible only as "pXXXX left/joined" lines and one lump `transfer` line. There are no fees and no names.
- `finances` keeps only 5 seasons, so 2030 dropped off.
- There is no relegation line in `table`.

## 4. Does stripping pay?

Yes, by a wide margin. Strip: +$172M profit, $9.8M owner money (all in 2030, before my first decision), cash $37M to $242M. Control: -$230M profit, $199M owner money, cash $37M to -$56M. The money comes from two sources.

- **Lower wages.** Strip squad cost was $75M to $93M a season against control's $139M in 2035.
- **Net player sales of about +$59M.** These were +88.9 (June 2031), -29.8, -31.8, -45.9, +54.1 and +23.2.

Revenue barely fell: commercial grew from $54M to $110M through 2034 and only dropped to $74M in the 17th-place year.

The floor is generous. The "ambition min" squad budget was still $61M to $106M, enough to win the 2031 title and finish 3rd in 2033. The decline only started in year 5, and I never got relegated, so I could not test falling down the pyramid or the Tier 4 pool. Cheap travel saved $1.5M a year and cost nothing on the pitch.

## 5. What I wanted to do but couldn't

- Sell a named player, or veto a purchase. At ambition 0 the club still spent $30M to $46M a year on transfers.
- Pay cash out to myself as a dividend. Profit stays in the club.
- See how far the club is from the drop.

## 6. Scores

- **Fun: 5.** The strip run had a real arc, but there is only one lever.
- **Clarity: 4.** Ledger timing and the owner forecasts mislead.
- **Control: 3.**
- **Realism: 3.** A zero-ambition club wins the title, and a club with negative cash keeps trading.
