# Round 3 playtest: The Small-Market Romantic

## 1. Run summary
Seed 302, Union Illinois River (Peoria, metro 363k, Tier 3 Central). Six seasons, 2030 to 2035.

| Season | Figure | Owner money actually drawn | Objective | Result |
|---|---|---|---|---|
| 2030 | none (game starts 1 July, no June decision) | $0 | survival (my top_half refused) | 13/16 T3 |
| 2031 | +$350k | $681,567 | top_half | 1/16, promoted |
| 2032 | +$310k | $1,301,743 | survival | 7/18 T2 |
| 2033 | $0 | $145,592 | survival | 15/18, survived |
| 2034 | +$1.0M | $2,257,314 | survival | 13/18 (fired coach in January) |
| 2035 | -$200k dividend | $0, no dividend paid | survival | 2/18, not promoted |

Why: I kept budgets near the survival or top-half target to climb without overspending. Travel was set to 300 commercial budget 200 (fatigue 1.79 to 0.79 for $63k a year).

## 2. Bugs
- **Owner money overshoots the figure.** See the table: +$310k drew $1.30M, $0 drew $146k. The forecast's "owner money likely needed" was off by 4x, so I have no real spending control.
- **The dividend disappeared.** `decide budget -200000` returned "done", but status then showed `figure $0` and the ledger shows no dividend. June cash was $409k, but history records 2034 end cash as $0.
- **Negative cash.** On 1 July 2032 the transfer fees posted before owner money and cash read `$-1,271,792`.
- **End cash does not reconcile.** History says 2031 end cash $0, but status on 2 June 2032 showed $103,462. History says 2032 end cash $146,960, but status on 2 June 2033 showed $681,932.
- **Firing the coach was silent.** `decide fire_coach yes` printed only "fire_coach: done." Status still read "coach good". The next day cash fell $154k, confidence fell from 1.00 to 0.60 and edge fell from +7.4 to +4.3. No event was logged and no replacement was named. The new coach costs $400k against the old $120k.

## 3. Confusing or missing information
- `window --mine` labels my purchases "sale" (From Willamette To Union Illinois River). Signing and selling read the same.
- The travel policy quietly comes out of the squad budget (it fell $1,147,699 to $1,084,571, exactly the travel difference). The forecast does not say so.
- Nothing states how many clubs go up or down. I went up as T3 champion. Second in T2 in 2035 did not go up, and no event explained why.
- Region flips every year: T2 East, East, West, East, West. The `table` header shows the old region while status shows the new one.
- Owner confidence stayed 0.96 to 1.00 while I sat 15th, in the drop zone, on a survival objective.
- Morale drifts to between -0.10 and -0.15 every season and nothing explains it.
- `advance decision` ran the whole 2031 season, window included, with no stop.

## 4. Balance and realism
- **One veteran free agent decides a season.** Laurent (117, $193k) took us from 13th to 1st in T3. Moretti (131, age 31, $434k) lifted attack from 64 to 89.5 and took us from 13th to 2nd in T2. Squad averages are about 50 to 65.
- **Wages run inverted.** Butler (65) earned $767,774 while Mancini (113) earned $204,148. Jesse Garcia, 17 and rated 58, signed for $576,840.
- **Too much churn for a romantic.** Squad turnover ran 11 to 12 players every summer. Every player I got attached to left: Wright (21, 66) at contract end, Murphy (98) to rival Knoxville, Vargas (97) and Kelly (88). Not one starter from 2030 was left by 2033.
- Squad budget jumped from $1.1M to $5.5M on promotion. Revenue went from $2.8M to $9.7M.
- Granite State AFC (Portsmouth, NH) shows Boston's population of 5,034,221.

## 5. What I wanted but couldn't do
- Extend contracts or mark untouchable players to keep a core.
- Cap spending at my figure.
- Set GM priorities such as youth, homegrown or local players. No player is from Peoria.
- See who replaces a fired coach before deciding, and what it costs.
- Set a budget in the opening season.

## 6. Scores
Fun 6, clarity 4, control 3, realism 4.
