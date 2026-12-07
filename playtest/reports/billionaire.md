# Playtest: The Billionaire Spender

## 1. Run summary

Club c032 Bronx River FC (New York, pop 20.1M), Tier 2 East, seed 103. Played four full seasons (2030 to 2033), into July 2034.

- Travel, set once on day one: charter for every trip, premium hotel, night before every trip (`decide travel 0 charter premium 0`). Forecast cost $801k a season vs $292k for auto, fatigue 0.15 vs 0.68 ability points.
- Budget: ambition 1.0 every June, since maximum spend was the whole plan.

| Season | Finish | Squad budget | Owner money | Revenue | End cash |
|---|---|---|---|---|---|
| 2030 | 13/18 | $10.80M | $4.87M | $8.88M | -$0.73M |
| 2031 | 7/18 | $10.82M | $9.60M | $9.60M | -$3.10M |
| 2032 | 8/18 | $11.51M | $12.17M | $10.54M | $2.56M |
| 2033 | 6/18 | $11.65M | $6.57M | $13.43M | $7.75M |

I put in $33.2M and never got promoted. My best finish was 14 points off first place.

## 2. Bugs or crashes

There were no crashes.

- `forecast budget 1.5` returns `squad budget $17,549,469` and `forecast budget -1` returns `squad budget $-5,677,769`. Out-of-range ambition is accepted, not refused.
- `forecast travel 0 bus budget 0` returns a result, although `bus` is not a valid far mode.
- The two budget forecasts disagree. On 1 July 2030, `forecast budget 0` said `owner money likely needed $3,168,452`, which equals the whole budget, and so did every other value. The June decision table said ambition min needs only $403,712. The July forecast seems to ignore revenue.
- `history` profit looks wrong. For 2031 to 2033, profit is exactly minus owner money (`owner money $12,172,736, profit $-12,172,736`). Only 2030 differs (-$8.89M vs $4.87M).
- On 2 June 2032 (season 2031 still running), `club c075` showed Smoky Mountain AFC as `Tier 1 National` with a `squad budget $66,285,270` while its wage bill was $11.3M. Nashville showed `Tier 2 West` although it was in the East table. Next season's tier and budget appear before the season ends.
- Cash went negative and stayed there with no message: -$3,102,205 on 1 July 2032 after summer transfers.
- `new` prints the status block twice.

## 3. Confusing or missing information

- "Edge" (-2.7, -6.5, -3.8) is never explained. I can't tell what drives it or whether my travel spend moves it.
- Attack and defense are fixed for a whole season. Nothing I watched during the season changed them.
- Every summer the squad churns 10 to 15 players, shown only as `p010422 left`. I bought a 155-ability DF (wage $4.85M, contract to 2035), then lost him a year later along with a 152 DF and a 19-year-old GK rated 104. The only clue was `transfer $7,751,695` on 1 July 2034. Fees, buyers, and the reason for the sales are not shown.
- Players have IDs, not names, so I could not get attached to my stars.
- Nothing shows the promotion places or the Tier 1 budget I am chasing. I only learned Tier 1 budgets run $66M to $109M by looking up promoted clubs.

## 4. Balance and realism

- In Tier 2, money barely buys wins. Suncoast (ambition 0.03, $4.9M wage bill) finished 8th while I finished 13th on $10.8M. Smoky Mountain (Knoxville, pop 968k) was promoted from Tier 3 and won Tier 2 with 79 points on an $11.3M wage bill, about the same as mine. I had 53.
- The ambition cap is low for a 20M metro. Max ambition gave $11.5M and min gave $3.2M. A club in New York with 9 rivals out-earns Knoxville by little: revenue was $8.9M to $13.4M.
- Promotion makes budgets jump about 10x (Belle Isle: $108.9M budget, $97.8M wages, $17.5M cash after promotion). The Tier 2 grind is a lottery, then the floodgates open.
- Charter plus premium costs about $500k a season to recover 0.5 ability points on players rated 60 to 150. That looks pointless, though I can't measure its effect.
- Squad turnover erases any build. Attack went 99 → 90 → 115 → 96 → 102 regardless of spend.

## 5. What I wanted to do but couldn't

- Put in more than "ambition 1.0" allows: a one-off war chest, or a marquee signing.
- Keep my stars: block the sale of the 155 DF, or extend his contract.
- Spend on the stadium, academy, or commercial side to raise revenue in a 20M metro.
- Hire or fire a manager after a 13th-place finish.
- See a "cost per point" or "promotion odds by budget" readout before spending $9M.

## 6. Scores

- Fun 3/10: four seasons of $9M cheques produced 13th, 7th, 8th and 6th, with no moment that felt bought.
- Clarity 4/10: the finances breakdown is good, but edge, transfers and the conflicting forecasts are not.
- Sense of control 2/10: one slider that caps out, and its effect is hidden by random churn.
- Realism 4/10: Tier 1 money and travel costs are plausible, but a New York club earning like Knoxville and squads that churn every year are not.
