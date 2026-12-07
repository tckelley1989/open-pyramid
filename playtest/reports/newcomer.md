# Playtest: The Casual Newcomer (seed 105)

## 1. Run summary

Club: Gateway FC (Omaha, Tier 2 West). I picked it because it's my hometown. Played 4 full seasons (2030 to 2033).

| Season | Budget ("ambition") | Squad budget | Finish | Owner money |
|---|---|---|---|---|
| 2030 | 0.14 (never asked) | $5.2M | 16/18 | $0 |
| 2031 | 0.5: scared of the drop | $8.1M | 16/18 | $3.6M |
| 2032 | 0.8 + charter/premium travel: push for the top | $10.5M | 7/18 | $8.4M |
| 2033 | 0.3: cost-cutting | $6.7M | 7/18 | $3.8M |

The best result came after I spent $8.4M of my own money. Then the exact same finish came at less than half the cost.

## 2. Bugs or crashes

- `forecast budget auto` crashes:
  `File "pyramid/decisions.py", line 102, in budget_forecast ... KeyError: 'ambition'`. `decide budget auto` works.
- Before the first season, `forecast budget 0.8` said `squad budget $11,662,580, owner money likely needed $11,662,580`. Every value showed "owner money needed" equal to the whole budget, as if the club earned no revenue. The club actually earned $10M that season.
- The first `advance decision` (from 1 July 2030) ran the whole season to 2 June 2031 without stopping. My first real choice came after season one was already over.
- The help text says the log goes to `<game>.log.txt`. It was actually written to `playtest/newcomer/game.log.txt`, not `game.pkl.log.txt`.
- The season-to-season cash doesn't add up. 2032 ended at -$280,639. 2033 then showed owner money $3,755,394, profit -$3,755,394, end cash $3,201,724. That's a $3.6M jump the finances screen doesn't explain. In 2032 and 2033 the "profit" figure is exactly minus the owner money, which looks wrong.

## 3. Confusing or missing information (in order)

1. `clubs` lists an "ambition" for every club. Is that the owner's, the fans', or mine?
2. The status line `attack 89.4 defense 78.9 edge -4.3 morale +0.00` has no scale. Is 89 good? What is "edge"?
3. My squad budget ($5.2M) was bigger than my cash ($2.7M). Who covers the gap?
4. The squad screen: players are IDs like `p009406` with no names. I don't know what "HG" means. It wasn't clear whether "To 2030" means a contract ends this summer or next.
5. The help shows `decide budget 0.8` and never says the number is "owner ambition".
6. The travel arguments `300 charter premium 200` aren't explained until you get them wrong. I didn't know if a "fatigue penalty of 1.01 ability points" matters when abilities run from 27 to 153.
7. The league table doesn't mark promotion or relegation spots. At 16th I only found out afterwards that 17th and 18th go down, by looking up `club c052`. Promotion and relegation never show up in `events`.
8. My best player (141, contract to 2033) "left" with no reason. "transfer +$1,522,353" then showed up in finances. Was he sold? By whom?
9. "Owner money" went in automatically and cash sat at exactly $0 for months. I never agreed to put money in, and nothing told me where it comes from or whether there is a limit.
10. Headers like "season 2030" dated June 2031 confused me. So did "To 2031" contracts still on the roster in 2032.
11. 12 "joined" and 12 "left" lines appear each 30 June with no ability, position or fee.

What would have helped: a one-screen "how to win" goal, a table with zone markers, a note on what a good attack rating is, and short reasons on events.

## 4. Balance and realism

- Spending wasn't linked to strength. At 0.8 ($10.5M), attack went *down* 74 to 77 compared with earlier. Then cutting to 0.3 jumped it to 106.6. The budget seems to go mostly to one star ($6.1M of a $10.5M bill). Every other player got the same flat wage, $113k, then $246k, then $159k.
- The 0.8 season bought 7th place for $8.4M of owner money. The 0.3 season also got 7th for $3.8M, so spending felt pointless.
- Birmingham, AL, Nashville and Houston (Bayou FC) played in "Tier 2 West".
- Orange County shows the same metro population as Los Angeles (12.8M) and "8 other pro teams".
- Negative cash at season end (-$389k) had no consequences.

## 5. What I wanted to do but couldn't

- Choose my opening budget before season one.
- Pick, keep or sell a player, or at least protect my star.
- Set an owner-money cap ("don't put in more than $2M").
- See a mid-season "you're in danger" warning.
- See where promoted and relegated clubs went, and what it takes to go up (top 1? top 2?).
- Get a plain-language season review ("you finished 7th because...").

## 6. Scores

- Fun: 4. Climbing from 16th to 7th felt good, but I watched more than I played.
- Clarity: 3. Most numbers have no scale, and the table has no zones.
- Sense of control: 2. I made two kinds of choice a year, and the results didn't track them.
- Realism: 5. The scores and tables look like soccer, but the wages, the geography and the money flows don't.
