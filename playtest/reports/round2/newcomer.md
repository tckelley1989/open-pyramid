# Round 2 playtest: The Casual Newcomer

## 1. Run summary

Seed 205, Westport SC (Kansas City, Tier 3 Central). Six seasons, 2030 to 2035: 12th, 13th, 11th, 4th, 1st (promoted), then 16th of 18 in Tier 2 West. Budget ambition: auto, 0.5, 1.0, 0.7, 1.0, 0.3. About $8.0M of owner money went in.

## 2. Bugs or crashes

No crashes.

- **`forecast budget` takes values outside 0 to 1.** `forecast budget 1.5` gave $1,553,480 and `forecast budget -1` gave "squad budget $0, owner money likely needed $0". `decide budget 1.5` then gave "refused: ambition must be between 0.0 and 1.0".
- **The table had the wrong title after promotion.** On 2 June 2035, `table` was headed "Tier 2 West" but listed my Tier 3 Central opponents. `status` already showed Tier 2 West before the season ended. `club c102` did the same for Union Red Earth in June 2033.
- **The decided budget is not the budget I got.** On 2 June 2032 I decided 1.0 and saw "Squad budget $1,325,908". On 1 July both the squad budget and the wage bill were $1,520,831.
- **Cash goes negative.** `status` showed "Cash $-35,032" on 1 July 2032 (the only ledger line was "transfer $-35,032") and "Cash $-210,193" in July 2034. Other years were topped up to zero.
- **The history line looks off.** The 2030 history line shows end cash $614,313, the same as the 2031 "transfer $614,313". The star's sale seems to count in both seasons. Every history line also has profit equal to minus owner money ("owner money $295,185, profit $-295,185").

## 3. Confusing or missing information, in order

1. `clubs`: "ambition" isn't explained. Portsmouth, NH shows Boston's population, and "Washington, VA" looks wrong.
2. `status`: "edge" and "morale" aren't explained. I couldn't tell if attack 73.6 was good for Tier 3.
3. The squad budget ($1.16M) was bigger than my cash ($627k). I couldn't tell if I was already broke.
4. `squad`: players are IDs with no names. "HG" and "To" aren't explained.
5. The help doesn't say what the `forecast budget` number means. I learned "0.0-1.0" only at the first decision.
6. I worked out the travel arguments only from an error message.
7. On day one, nothing said what to do. `decide budget` said "no season_budget decision is waiting".
8. One `advance decision` played the whole season as 30 bare scorelines.
9. Nothing explained promotion or relegation, and the table has no zone markers. I learned "1st goes up" only by checking clubs afterwards. At 16th of 18 in Tier 2 I still don't know if I'm safe.
10. My 112-rated star left with no warning. So did a 111, then a 19-year-old 115 on a contract to 2035. Each June brought 10 to 15 joined/left lines with no reasons.
11. The day-one forecast said $1,155,806 of owner money would be needed. The actual figure was $256k by June. I couldn't tell which to trust.
12. My own wealth as owner is never shown, so I can't judge if $9.4M a year in Tier 2 is affordable.
13. Ledger lines (owner_equity, other, ops) aren't explained. There is no season-end recap of place, earnings and owner money.

## 4. Balance and realism

- Every non-star player earns the same wage ($36,999).
- Tier 3 clubs sign 19-year-olds rated 115 and sell them a year later.
- The jump to Tier 2 is huge: minimum owner money went from about $500k to $2.2M, and the max budget to over $10M. Union Red Earth showed a squad budget of $11.8M against a wage bill of $1.9M.
- At budget 0.5 my attack still fell from 73.6 to 54.5 because the star was sold. The lever doesn't drive results predictably.

## 5. What I wanted to do but couldn't

- Keep my star, or veto sales.
- See the promotion and relegation lines during the season.
- Get a season recap.
- Set ticket prices.
- Know my own spending limit.
- Get a hint of the next step after each command.

## 6. Scores

- Fun: 4. I hardly caused the promotion.
- Clarity: 3
- Control: 2. One number a year, and the squad turns over on its own.
- Realism: 5
