# Playtest: The Moneyball GM (seed 101, Platte AFC c055)

## 1. Run summary

Platte AFC (Omaha, Tier 2 West, ambition 0.41, cash $3.41M). Four seasons, 2030 to 2033, changing one lever per season.

| Season | Tier | Ambition | Travel | Finish | Pts | Owner money | Profit |
|---|---|---|---|---|---|---|---|
| 2030 | 2 | 0.41 (drawn) | fly all, standard hotel | 17/18, relegated | 29 | $1.42M | -$4.82M |
| 2031 | 3 | 1.00 (forecast: free) | fly all, budget hotel | 9/16 | 45 | $817K | -$817K |
| 2032 | 3 | 0.00 (control) | bus everything | 11/16 | 34 | $0 | +$332K |
| 2033 | 3 | 0.50 | auto | 11/16 | 39 | $780K | -$1.11M |

Season 1 used all $3.41M of starting cash. Cash is now -$10,444. In Tier 3, ambition 1.0 against 0.0 gave about 11 points for about $1M of owner money. No setting came close to promotion (leaders had 61 to 68 points).

## 2. Bugs or crashes

- **Table label is wrong after relegation.** On 2 June 2031, `table` printed "Tier 3 Central table" above the Tier 2 West standings.
- **The pre-season forecast is wrong.** On 1 July 2030, `forecast budget 0.41` returned "owner money likely needed $7,836,818", the whole budget.
- **The relegation forecast is wrong.** On 2 June 2031 the forecast gave "$0" at every ambition, including 1.0 ($2.29M budget). Actual 2031 owner money was $817K. It seems to use our Tier 2 revenue ($9.9M).
- **Cash stays negative.** After the 2034 rollover, `status` shows "Cash $-10,444", from one `transfer` entry, with no owner cover.
- **History does not reconcile.** For 2032, start cash $672,412 + profit $331,779 + owner $0 = $1,004,191, but the reported end cash is $81,302. The 2031 ledger opens with "transfer $487,360", exactly the 2030 end cash, so it appears to count in both seasons.

## 3. Confusing or missing information

- Each window replaced about 15 players and listed only IDs ("p008830 left"), with no fees or buyers. I lost my DF 108 and MF 105 without seeing it.
- Attack and defense stayed frozen all season (66.6/89.2 through all of 2030)
- The travel forecast shows cost and fatigue but not comfort or morale.
- The budget forecast ignores cash on hand. In 2033 it said ambition 0 needed $162,900 when we held $551,791.
- Nothing explains "edge" or how ability converts into expected points.

## 4. Balance and realism

- **Contracts do nothing.** The wage bill always equals the squad budget exactly. p007817 earned $257,842 on a contract to 2031, then $74,169 after relegation.
- **The squad AI wastes money.** Platte spent $7.83M for attack 66.6; Lake Merritt spent $5.25M for attack 80.2.
- **Relegation is a cliff.** Budget $7.83M to $1.62M (-79%); the whole XI turned over.
- **The hotel and mode choices barely matter.** In Tier 2, charter with premium hotel cost $786K for 0.70 fatigue points. Commercial with budget hotel cost $390K for 0.78. That is $396K for 0.08 ability points. Only bussing everything has a real effect (2.78 to 3.16 points), and it saves only $93K to $155K.
- **Ambition 0 is dominant.** Owner money buys a few places but no promotion, club value or fan growth, so a rational owner picks 0. It was my only profit.
- **Morale is inert.** It stayed at +0.00 through all of 2030 while we were last. Its low was -0.08.

## 5. What I wanted to do but couldn't

- Block sales, or set a sell price for key players.
- Spread the budget across positions.
- Commit to a multi-year plan, such as two seasons at 1.0 for a promotion push.
- See points against ambition before deciding.
- Set ticket prices, and see player names, potential and fees.

## 6. Scores

- **Fun: 3.** One slider per year; results are mostly squad-AI noise.
- **Clarity: 4.** Good ledger, misleading forecasts, opaque windows.
- **Sense of control: 2.** My decisions moved about 10 points; the transfer AI moved more.
- **Realism: 5.** Tier money gaps feel right; elastic contracts and inert morale do not.
