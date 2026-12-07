# Playtest: The Small-Market Romantic (seed 102)

## 1. Run summary

Ogeechee SC (c081), Statesboro GA, metro 85,000 (smallest Tier 3 market). Start cash $506,374. Travel on Auto throughout: $105,505 / 1.74 fatigue beat every manual policy (500/400 mi: $119,288 / 1.73).

| Season | Ambition (why) | Finish | Owner money | Profit |
|---|---|---|---|---|
| 2030 | 0.40 (inherited) | 15/16 | $335,162 | -$841,536 |
| 2031 | 0.30 (retrench after losing $647k) | 11/16 | $0 | +$420,462 |
| 2032 | 0.50 (mid-table, try to push) | 15/16 | $0 | -$131,486 |
| 2033 | 1.00 (one all-in year on the transfer windfall) | 13/16 | $880,032 | -$1,169,008 |
| 2034 | 0.00 (stop the bleeding) | 16/16, relegated | $0 | +$3,182,604 |
| 2035-37 | no decision offered | Tier 4 pool, "None/0" | $0 | +$2,250,000/yr |
| 2038 | 0.50 (promoted back) | 13/16 | $0 | -$986,866 to June 2 |

Ended in Tier 3 with $6.63M cash, nearly all from Tier 4 pool payouts.

## 2. Bugs or crashes

No crashes. Bugs:

- **`advance decision` ran for three seasons.** After "2035-06-01 Relegated to Tier 4 Pool" the clock went on to "2038-06-02 Decision needed". No matches, decisions or squad in between. `squad` said "No players: the club is in the Tier 4 pool" while `status` said "Tier 3 Southeast". `history` shows "finished None/0" and has no 2037 row.
- **The Tier 4 pool pays $2.25M a year with zero costs.** More than Tier 3 revenue (about $1.45M).
- **My budget decision was overridden.** `decide budget 0.5` on 2038-06-02 showed $344,531; on 07-01 it was $807,214.
- **The squad budget drifts during the season with no decision:** $773,035 to $733,307 (2030) and $1,032,070 to $1,037,575 (2033).
- **Season boundaries in the ledger don't match.** 2030 "profit -$841,536, end cash $1,127,782", yet 506k + 335k - 841k is about $0. The gap is the 2031 "transfer" line. 2034 end cash equals 2034 profit ($3,182,604), dropping the $1,429,127 carried in. 2032 revenue was restated from $2,129,856 to $2,429,856.

## 3. Confusing or missing information

- **"Owner money likely needed" ignores cash on hand.** With $7.68M in the bank, the minimum budget still said $229,688 needed.
- **Nothing links the budget to strength or finish.** I needed expected attack/defense or finish range.
- **The table has no promotion or relegation zones.** I had to infer from churn that only 16th goes down.
- **No transfer list.** About 22 players joined and 22 left every 30 June,, with no fees shown.
- **The fatigue penalty is in "ability points"** with no scale. I couldn't tell whether 0.78 vs 1.74 was worth $66k.

## 4. Balance and realism

- **The fixed costs make a small market hopeless.** Admin $396k, ops $429k, stadium $198k, academy $132k and matchday costs of about $120k are the same every season. With travel (about $95k) that is about $1.38M against about $1.45M revenue, so even ambition 0 ($525k squad) loses about $450k a year.
- **Ambition barely moves results:** 0.3 finished 11th, 0.5 15th, 1.0 13th, 0.0 16th. 1.0 cost $880k of owner money for +2 places; it bought one 113-ability player on $236k while everyone else earned $20-28k.
- **Getting relegated is the best financial move.** Three pool years earned $6.75M with no risk, then automatic promotion. Dominant, and it kills the underdog story.
- **Automatic summer sales fund the club:** +$1.13M (2031), +$727k (2032).
- **The whole squad turns over yearly:** attack went 71.2, 41.8, 43.6, 65.1, 45.5.

## 5. What I wanted to do but couldn't

- Keep players: block the sale of the 108 FW and the 92 GK, and re-sign homegrown youngsters (the 17-19 year-olds left after a year).
- Set ticket prices, academy level and stadium upkeep: the cost lines that dominate.
- Cap owner money in dollars.
- Spread wages across the squad instead of one star.
- Top up the budget in January to fight relegation.

## 6. Scores

- **Fun 3/10:** results felt random; relegation was my best outcome.
- **Clarity 3/10:** forecasts ignore cash, ledger years don't reconcile.
- **Sense of control 2/10:** one weak slider, once overridden, skipped three years.
- **Realism 3/10:** zero-cost pool income, total squad churn and flat costs across tiers.
