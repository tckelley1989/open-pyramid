# Playtest round 2: The Long-Haul Steward

Seed 207, Pittsburgh Rovers (c026, T2 East). Ambition 0.5 every June, travel Auto. 16 seasons (2030 to 2045).

## 1. Run summary

13 years mid-table in T2E, then promotion in 2043, one survival in Tier 1, then relegation. Owner = money I put in.

| Yr | Tier | Fin | T1 champ | Owner | End cash |
|---|---|---|---|---|---|
| 30 | T2E | 8 | Portland | 0.6M | 3.1M |
| 31 | T2E | 9 | Lone Star W. | 1.9M | 0.4M |
| 32 | T2E | 7 | Anacostia | 4.5M | 1.3M |
| 33 | T2E | 10 | Chattahoochee | 3.3M | -0.3M |
| 34 | T2E | 16 | Portland | 5.4M | -0.9M |
| 35 | T2E | 7 | Chattahoochee | 5.8M | 1.8M |
| 36 | T2E | 5 | Chattahoochee | 2.7M | -0.5M |
| 37 | T2E | 14 | Chattahoochee | 5.3M | 0.5M |
| 38 | T2E | 8 | Chattahoochee | 4.2M | -0.1M |
| 39 | T2E | 15 | Chattahoochee | 5.1M | 3.8M |
| 40 | T2E | 2 | Bayside | 0.6M | 6.6M |
| 41 | T2E | 3 | Pacific W. | 0 | 4.3M |
| 42 | T2E | 6 | Bayside | 0.3M | 0.1M |
| 43 | T2E | 1 (up) | Bayside | 5.6M | -12.0M |
| 44 | T1 | 15/20 | Bayside | 40.0M | 68.0M |
| 45 | T1 | 20/20 (down) | ? | 0 | 46.5M before settlement |

## 2. Bugs

No crashes.
- **Cash goes negative with no warning**, down to -12.0M at the start of Tier 1.
- **Cash does not reconcile.** 2044: -12.0M + 40.0M owner - 34.6M loss = -6.6M, but end cash was 68.0M. The next ledger opens with "transfer +62.6M" counted as revenue. Each season's opening "transfer" line equals the prior end cash.
- **Stale tier label** between promotion or relegation (June 1) and settlement (June 30). `table` showed the T2E table under the heading "Tier 1 National", and the reverse after relegation.
- **The 2044 history champion is Bayside**, but the table had Portland 1st on 86 points to Bayside's 84.
- **Forecast differs from the actual budget.** `forecast budget 0.41` (my current ambition) gave $7.70M; `status` showed $7.74M.
- **Absurd squad shape.** The 2045 Tier 1 side carried a GK and defenders on 12M to 16M wages but had attack 71.5, and won 2 of 38.
- **Generated name** "Vehicle City City".

## 3. Confusing or missing information

- Year one: `decide budget` was refused, and nothing says the first decision comes in June 2031.
- `advance decision` silently ran a full year.
- The budget decision comes before settlement, so I set it without seeing the year's profit.
- `table` shows only my league. Nothing shows other leagues or how many clubs go up. I finished 2nd in 2040 and wasn't promoted, with no reason given.
- `club ID` has no position, finances or history. Tier 1 and pool club IDs are never listed.
- Events show player IDs only, with no fees.
- "Owner money likely needed" was 57.3M for Tier 1; the actual was 40.0M.

## 4. Long-run balance

- **Dynasties form and break.** Chattahoochee won 6 titles in 7 years (2033, then five straight from 2035 to 2039), then finished 17/20 in 2045. Bayside went from T2 West to 4 titles in 5 years.
- **Tier 2 churns well.** 11 different T2E winners in 14 years. Pool newcomer Holston Rovers joined in 2031 and won in 2033.
- **The tier gap is extreme.** T2 revenue ex-transfers is about 11M, so a 0.5 budget costs the owner 3M to 6M a year: 45.3M over 14 seasons. In Tier 1 the 0.5 budget jumped from 9.4M to 63.2M, so one year cost 40.0M.
- **Wages are absurd.** Lake Eola (Tier 2) had a $106M wage bill against a 17.5M budget, with one defender on $47.7M. Bayside reached $170M.
- **No drift.** Fixed costs were identical to the cent for 14 years (ops = admin = 2,013,385; media 2.5M).
- **Flat pay.** Every non-star at a club earns the same wage.

## 5. Couldn't do

- See other tables, the promotion rules, or a champions list.
- Set a budget in year one.
- Cap wages, keep a cash reserve, or see transfer fees.

## 6. Scores

Fun 5, clarity 4, control 3, realism 4.
