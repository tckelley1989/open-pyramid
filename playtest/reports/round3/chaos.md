# Round 3: The Chaos Tester

Main game: seed 306, Platte United (c055, Tier 2, billionaire), 12 seasons. Side game `pool.pkl`: Winooski SC (c065, Tier 3) taken down to the Tier 4 pool and back up to Tier 2.

## 1. What I tried

- Bad input: NaN, inf, 1e400, words, figures out of range, `-1e9`, travel at 1e308 or negative, a bad pickle, unknown clubs.
- Firing: 13 coach firings in 13 days; coach and GM on the same day; firing on budget day; firing in the pool.
- Money: max investment ($2.48B) then max dividend, 7 seasons of max dividends, a consortium investing all its wealth. Every season balances (start cash + profit + owner money = end cash). Wealth moves by exactly the owner money.

## 2. Bugs, by severity

1. **The second firing on a day cancels the first** (pyramid/decisions.py `_fire_type.apply`; `Owner` has one `fire_target`). `decide fire_coach yes`, then `decide fire_gm yes`: both print "done". The next day only the GM is replaced and only his buyout is charged. Expected: both fired, or the second refused.
2. **Owner wealth goes negative, and cover goes on without limit** (pyramid/owners.py `post_owner_figures`, finance.py `cover_negative_cash`). I invested all $2,479,307,652 on June 2 and fired the coach the same day. The buyout cover came out of wealth, then the full figure posted July 1: wealth showed `$-1,600,005`. In the pool game the consortium invested its whole $112.4M. The next July, releases put cash at -$22.4M, and wealth went to `$-22,564,297`. Expected: the investment is capped at wealth when it posts, and cover has a defined limit at zero wealth.
3. **`decide fire_gm no` with nothing waiting wipes a pending coach suggestion** (decisions.py `apply` clears `owner.suggest` whatever the kind). With a fire_coach suggestion due: `fire_gm no`, then `fire_coach auto`, keeps the coach. `fire_coach auto` alone fires him.
4. **The range shown rounds outside the valid range** (tools/playtest.py `{hi:.0f}`). Status: `decide budget <dollars, -3667211 to 112427103>`. Typing 112427103 got `refused: ... between ... and 112427102.77`.
5. **The budget range goes stale** (decisions.py stores the context on June 2). On June 15 it offered `figure min $-1,695,903,207`. The game refused it, because cash was then $1,677,506,962.
6. `forecast budget -1e9` fails with argparse's "the following arguments are required: args" (tools/playtest.py).
7. Travel 1e308 is accepted. The status then prints a 309-digit mileage.

## 3. Confusing or missing information

- The status `figure` shows the figure chosen in June (-$1,659,110,717), not what posted after the cash cap (-$1,164,202,300).
- Firing shows no buyout cost beforehand. The CLI has no `forecast fire_coach`.
- A June decision can't be revised before its due date.
- Release buyouts appear in the window's "Fee" column.
- Pool staff draw no wages, yet firing them charges a buyout.
- `finances` lists only the last 5 seasons.
- At confidence 0.00, the clock stops every month for a fire_coach decision.
- The travel forecast does not show comfort, so a premium hotel looks strictly worse.

## 4. Exploits and degenerate strategies

- **One-season buyout of promotion.** The owner's figure has no revenue cap (AI billionaires have one). $2.48B bought a $452M wage bill and attack 69.9 to 130.6. The club won Tier 2 with 94 points from 34 games.
- **Investment whiplash.** The next June's max dividend cut the squad budget to $2.25M. The GM released the whole squad for $494.9M in buyouts.
- **The pool is a profit machine.** Winooski earned $2.18M and $2.21M in its two pool seasons, against -$0.81M in Tier 3. Its only cost was a $75K buyout.
- **Rerolling staff.** Daily firing re-draws the coach for $0.8M to $1.2M each time, with no limit and no lasting penalty for your owner.

## 5. What I wanted to do but couldn't

- See the firing cost before deciding.
- Revise a June decision.
- Fire both staff on one day.

## 6. Scores

- Robustness: 6/10. Nothing crashed in 17 seasons and the ledger always balances. The firing and wealth bugs give silently wrong results.
- Error messages: 6/10. Validation messages are clear, but the range shown can be stale or rounded out of bounds, and the argparse error for `-1e9` is misleading.
