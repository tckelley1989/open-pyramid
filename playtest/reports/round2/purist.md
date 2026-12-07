# Round 2 playtest: The Soccer Purist (seed 204, Mound City United, St. Louis)

## 1. Run summary
Five full seasons, 2030 to the June 2036 decision.
- 2030: 7th at ambition 0.46.
- 2031: 15th at 0.70, with travel set to bus under 250 mi, otherwise commercial.
- 2032: 20th at 0.40, relegated.
- 2033: 2nd in Tier 2 West, not promoted.
- 2034: won Tier 2 West on goal difference, promoted.
- 2035: 12th at ambition 0.

Owner money put in: $54.6M, $37.1M, $0, $0, $19.8M.

## 2. Bugs or crashes
- `table` at the 2033-06-02 decision prints "Tier 2 West table" over the finished Tier 1 table. At the 2035 decision it prints "Tier 1 National table" over the Tier 2 table.
- `history` champion does not match the table. 2030 says Union Dallas (4th) but Philadelphia was 1st on 78. 2031 says Columbia (3rd) but Passaic had 90. 2032 says Atlanta (3rd) but Racing Biscayne was 1st. No playoff is shown.
- `forecast travel 300 charter luxury 200` gives `error: KeyError: 'luxury'`. `... 300 bus premium 200` is accepted although the usage string only lists commercial|charter. Negative miles are accepted silently.
- `clubs --seed 204 --tier N` shows the seed-day world: Empire FC was still in Tier 1 after relegation.
- The budget forecast after promotion said min ambition needs $51.8M of owner money. The actual figure was $19.8M. The pre-2030 forecast had the same problem ($58M at ambition 0).

## 3. Confusing or missing information
- No attendance, ticket price or capacity anywhere.
- The table has GD but no GF/GA and no promotion or relegation marks. Nothing says only the conference winner goes up.
- Travel args are missing from `-h`. "Fatigue penalty 0.43 ability points" has no scale.
- Cash goes negative (-$15.8M, -$17.8M) before owner money lands. Union Dallas reached -$69M with no consequence.
- Minimum wage varies by club ($144k to $426k in Tier 1). Mine jumped 2.4x in one year.

## 4. Balance and realism
- **Tier 1 revenue $110-143M** vs MLS average about $70-80M. Plausible for a richer open top tier.
- **Media plus broadcast $16.9M a club** (14% of revenue) vs MLS-Apple about $9M and the EPL's 50%+. It is low for a league this rich.
- **Top wages: $43.9M (MF), $27.6M (DF), $18.8M (GK)** vs Messi about $20M and EPL top about £20-25M. Too high. Auto-signing put $9.8M of a $19.8M Tier 2 budget on one keeper.
- **Squad shape:** 4-5 stars plus about 20 players on the minimum, with ability-57 kids starting. This is a 2010 MLS DP roster and far too top-heavy.
- **Tier 2 budgets $10-21M** vs USLC payroll $1.5-4M and Championship about £35M. Defensible. The Tier 2 minimum about $200k vs USLC about $50k is too high.
- **Tier 3 budget $1.4M** vs USL1 about $0.7-1.5M. Good.
- **Relegation:** revenue fell 74% ($118M to $31M), with a $4.5M parachute (27% of media). EPL relegation is about -50-60%, with a parachute about 55% of media. The fall is too steep and the parachute too thin.
- **Promotion:** revenue rose 3x in one year and commercial went from $5M to $43M. Commercial should lag by years. At minimum budget I finished 12th. Of 4 promoted sides I watched, only 1 went straight down, vs most recent EPL promoted sides. Survival is too easy.
- **Promotion slots:** 2 of 36 Tier 2 clubs (5.6%) vs the Championship's 3 of 24 (12.5%). Too closed.
- **Points:** champions 78-90, bottom 17-30, draws 22.6% vs real 23-25%. Realistic.
- **Goals and home wins:** about 3.6 goals a game and 61% home wins in my 41 logged matches, vs MLS about 3.0 and 50%. Both look high. Small sample, unsure.
- **Charter cost:** about $73k a trip vs real MLS $80-150k. Close. Commercial travel cost $0.41M a season vs $1.39M for charter.

## 5. What I wanted to do but couldn't
- Cap any single wage, or the share of budget on one player.
- See attendance.
- See the other conference and the whole pyramid.
- Know the owner money needed before it hits.

## 6. Scores
Fun 5. Clarity 4. Control 3. Realism 5.
