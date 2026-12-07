# Chaos Tester report (seed 106)

## 1. Run summary
Main game `playtest/chaos/game.pkl`: Bulloch AFC (c081, Tier 3 SE), seasons 2030 to 2033. The club was 15th, then relegated to the Tier 4 pool, promoted straight back, then 15th. I tried ambition auto, 0 and 1, changed travel mid-season (NaN, bus everywhere, charter with premium hotels on every trip, auto), sent invalid input to every command, decided twice, decided with nothing pending, and advanced while blocked. Side games: `long.pkl` (Tier 1 c015, 12 seasons at ambition 0), `nan.pkl` (bricked), `alt_*.pkl` (ambition A/B tests).

## 2. Bugs or crashes (most severe first)
1. **NaN passes validation and bricks the save (pyramid/decisions.py `_number`).** With the budget pending, `decide budget nan` clears the decision, stores the pickle, then crashes: `ValueError: cannot convert float NaN to integer`. After that `status` and `advance` crash, and `decide budget 0.5` gives "no season_budget decision is waiting". The save can't be recovered. `decide travel nan charter premium nan` is also accepted: charter on every trip, no hotel, and status shows "bus up to nan mi". `inf` is accepted too. Expected: reject values that are not finite.
2. **The grassroots fund pays clubs relegated that same day (pyramid/season.py `settle_media`).** Bulloch was relegated on 2032-06-01 and got $2,250,000 that day (3.4x its Tier 3 media money), so 2031 profit came to +$2,518,352. The club that spent the year in the pool and was promoted got nothing. Expected: pay the clubs that played the season in the pool.
3. **History shows the wrong end cash (pyramid/game.py `summarize`).** The c015 2030 entry says profit -$1.03M but end cash $89.8M (start was $22.6M). End cash includes July 1 sales, which the next season counts.
4. **Forecasts are not validated (pyramid/decisions.py).** `forecast budget -5` returns "squad budget $-2,214,051". `forecast budget nan/inf` prints a traceback. `forecast travel 300 bus standard 200` returns a number even though `decide` refuses it. `forecast travel ... luxury ...` gives `KeyError: 'luxury'`.
5. **The test interface prints raw tracebacks (tools/playtest.py)** for `new --club zzz`, `new --seed -1`, `decide budget abc`, a corrupted pickle, and `--game <directory>`. `decide budget -inf` is read as an option flag.
6. **History shows the pool year as "finished None/0" (tools/playtest.py).**
7. **Cash shows -$242,606 on July 1** after transfer purchases. Owner cover appears a day later with no explanation.
8. **`squad` says "club is in the Tier 4 pool"** between promotion and rollover, while `status` says Tier 3 (tools/playtest.py).

Owner cover always brought cash back to exactly $0. No money vanished.

## 3. Confusing or missing information
- `advance` while blocked prints nothing new. Only the status marker tells you why.
- "Owner money likely needed" leaves out transfer sales. The 2031 forecast was $453,616, and the actual was $0 thanks to $780,000 in sales.
- After promotion out of the pool, the forecast uses the pool year's $0 revenue.
- "edge" is never explained. Players are bare IDs, and 13 to 17 change every summer with no reason shown.

## 4. Balance and realism
- **Fire sale:** ambition 0 at Tier 1 brought $68M, $49M, $44M and $54M of transfer income in 2031 to 2034. Cash went from $22.6M to $243M while the club fell to Tier 3. At Tier 3, ambition 0 sold 13 players for $60,000 each and the club still stayed up.
- **Relegation pays** (bug 2). Being relegated is worth about 1.5 years of Tier 3 revenue.
- **Ambition 1 at Tier 3 barely helps:** still 15th, profit -$1.73M.
- **Travel:** charter for 1 mile is allowed. Charter plus premium hotel costs about $420k a year for morale +0.24. A 5,000-mile bus trip gets one hotel night.

## 5. What I wanted to do but couldn't
- Undo or re-open a budget decision.
- See a "blocked" reason or a ledger line for owner cover.
- Get feedback that travel decisions in the pool do nothing.

## 6. Scores
- Robustness: 4/10. NaN destroys a save permanently, and several inputs give raw tracebacks.
- Clarity of error messages: 6/10. The `refused:` lines are clear. Blocking is silent and the forecasts are unexplained.
