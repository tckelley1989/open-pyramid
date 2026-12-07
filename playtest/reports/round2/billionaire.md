# Playtest round 2: The Billionaire Spender

## 1. Run summary
Seed 203, Pacific FC (c001, Los Angeles, metro 12.8M, cash $27.2M, 14th of 20 in Tier 1 by cash). Six seasons, 2030 to 2035.

- **Travel, July 2030:** `decide travel 0 charter premium 0`: always charter, premium hotel, always the night before. Forecast $2.09M and 0.63 fatigue, against $2.02M and 0.65 for auto.
- **2030:** no budget decision possible. Finished 11th, 52 pts.
- **2031, ambition 1.0** (max: $115.8M squad, "owner money likely" $41.9M): the AI let three 185+ MFs and a 179 FW walk. It signed **two 194 goalkeepers at $35.3M each**, which is 61% of the wage bill,. Attack fell from 158.5 to 79.6. Finished 20th with 16 pts (4W 4D 30L) and was relegated. Owner money in: $66.2M, against the $41.9M forecast.
- **2032 to 2035, ambition 1.0 each year** (max was only $12.4M to $14.9M): 16th, 13th, 12th, then 3rd of 18 in Tier 2 West. No promotion.
- Real Gotham (ambition 0.95) won 4 of 6 titles.

## 2. Bugs
- **Duplicate star goalkeeper signing.** `advance month` on 2031-06-30 left `squad` showing p009462 GK 194 at $35,329,090 and p010022 GK 194 at $35,329,090. After relegation the club kept both keepers (wages cut to $7.6M and $5.7M) and sold its 181/174 DFs and its 182 MF.
- **Cash went negative.** `status` on 2031-07-01 showed `Cash $-9,862,002`, and `history` shows `2030 ... end cash $-9,862,002`. 
- **Wrong table header.** On 2032-06-02, `table` printed "Tier 2 West table" over the Tier 1 standings for the season that had just ended.
- **History does not reconcile.** `finances`: `2032: profit $19,942,385, end cash $19,133,096`, but 2031 end cash was $29,164,555. A profit of $19.9M with cash down $10.0M cannot both be true. The $26.06M transfer income seems to count in 2031 cash and in 2032 profit.
- **Suspicious "transfer" line.** The 2035 ledger shows `transfer $2,256,492`, which is exactly the 2034 end cash to the cent.
- **Budget forecast is wrong in July.** On 2030-07-01, `forecast budget 1.0` said "owner money likely needed $116,827,364", the whole budget.

## 3. Confusing or missing information
- `-h` does not explain the four travel arguments. I worked them out by testing: bus radius, mode, hotel, night-before radius.
- "Owner money likely needed" does not match what happens. In 2033 the forecast was $9.7M and the actual was $0, because club cash was drained first. In 2031 the forecast was $41.9M and the actual was $66.2M.
- Nothing explains promotion places. I finished 3rd and stayed in Tier 2. No event or message says who went up or why.
- `events` does not log relegation or promotion.
- Players are IDs only, with no fees or reasons for moves.

## 4. Balance and realism
- **Max spend was a disaster.** Squad cost went from $70.6M to $106.9M (+$36M), plus $29.9M in transfer fees and $66.2M of owner money. Result: relegation, 36 pts worse. Money bought no power because the AI spent it badly.
- **The relegation cliff is extreme.** For an LA club, commercial income went from $53.1M to $3.5M (-93%) and matchday from $16.5M to $3.3M. The parachute was $4.5M for one year only.
- **The Tier 2 cap blocks owner spending.** At ambition 1.0 the max squad budget equaled the current one ($12.4M to $14.9M). In 2032 I had $24.6M in the bank and could not spend it to bounce back.
- **Premium hotel does nothing for fatigue.** Premium vs standard: +$62k, 0.65 fatigue both ways. Budget hotel: 0.65 too. Charter vs commercial: +$1.4M for -0.49 ability points.
- **Scorelines run high:** 4-6, 6-3, 4-4, 6-0 in one season.

## 5. What I wanted but could not do
- Spend club cash or owner money above the tier cap after relegation.
- Tell the AI to fill attacking gaps, or veto a second $35M keeper.
- Set a budget in year one.
- See what a premium hotel buys me.

## 6. Scores
- **Fun 3:** spending produced a visible result, but the wrong one, and I had no lever to fix it.
- **Clarity 4**
- **Control 2**
- **Realism 3**
