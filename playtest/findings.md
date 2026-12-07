# Playtest round 1: findings (December 7, 2026, build after PR #12)

Six AI persona testers played through `tools/playtest.py` (reports in `reports/`); scripted bots ran six owner strategies on 18 clubs x 8 seasons over seeds 3, 11 and 29 (`bots.md`). Each finding below was checked against the code before it was listed.

## Confirmed game bugs

| # | Bug | Where | Effect | Changes results? |
|---|---|---|---|---|
| 1 | NaN and inf pass decision validation (`v < lo` and `v > hi` are both false for NaN) | `decisions._number` | `decide budget nan` clears the decision, then every later step crashes; the game can't be recovered | No |
| 2 | Grassroots fund is paid after movement, so it goes to clubs relegated that day, not the clubs that spent the season in the pool | `game.step_day` calls `move_clubs` before `settle_media` | About $2.25M to each newly relegated club, more than a small Tier 3 club's season revenue; relegation can be profitable | Yes: recalibrate |
| 3 | Budget forecast uses this season's ledger: on July 1 revenue is zero, so "owner money needed" equals the whole squad budget; after a move it uses the old tier's revenue | `decisions.budget_forecast` / `_season_money` | Players see forecasts that are off by millions in both directions | No (display only) |
| 4 | Season summary's end cash includes the July 1 window, which belongs to the next season | `game.summarize` uses `result.end_cash` taken after `roll_over` | History rows don't reconcile with profit | No (display only) |
| 5 | Forecasts don't validate input (negative ambition gives a negative budget; far_mode `bus` accepted) | `decisions.budget_forecast`, `travel_forecast` | Misleading previews | No |

## Not confirmed

- **"Cash moves with no ledger entry."** Day-by-day check over two seasons, every club: cash change equals that day's ledger entries on every day. The jumps testers saw are June 1 settlement and owner cover.
- **"Money barely buys results."** True for single clubs over four seasons, false across the bot sample: max budget beat Auto in every tier (Tier 3: 9 promotions vs 4; Tier 1: 4 titles vs 0, at about $64M a year of owner money per club).

## Design issues (decide before B1)

- **Tanking pays.** Ambition 0 at Tier 1 ended 8 seasons with $193M average cash vs $58M on Auto, mostly from player sales, while relegating 8 times. Bug 2 makes it worse.
- **Squads turn over 10 to 22 players every summer** and wages reset to the budget, so contracts don't matter and nobody can follow players. Players have ids, not names.
- **Owner money is automatic.** The game covers negative cash without asking; testers wanted to choose.
- **Pool seasons are invisible.** A pool club raises no decision, so `advance decision` runs through whole seasons.
- **Numbers have no scale.** Attack, defense, edge and ambition need context (tier average, what +1 means).
- **Realism (purist, unverified):** wages, media and Tier 1 budgets look 3 to 10 times USL and MLS levels. Phase A calibration targeted relative spreads and assumed a bigger open pyramid; worth a deliberate check against real figures.

## What testers reached for (B1 and later)

Ticket prices, season tickets and marketing (in B1); sponsor deals; choosing who to sign or keep; a coach and tactics; loans and debt instead of automatic owner money; a stadium; seeing the promotion and relegation lines in the table.

## Scores (fun / clarity / control / realism, out of 10)

| Tester | Fun | Clarity | Control | Realism |
|---|---|---|---|---|
| Moneyball GM | 3 | 4 | 2 | 5 |
| Small-market romantic | 3 | 3 | 2 | 3 |
| Billionaire | 3 | 4 | 2 | 4 |
| Soccer purist | 4 | 4 | 3 | 4 |
| Newcomer | 4 | 3 | 2 | 5 |
| Chaos tester | robustness 4, error messages 6 | | | |

Control is lowest everywhere: two decisions aren't enough to feel like an owner yet, which is what Phase B is for.

---

# Round 2: replication (same day, nine testers, new seeds)

Six personas replayed on new seeds and clubs without seeing round 1 (seeds 201 to 206), plus three new ones: a 16-season steward, a travel optimizer and an asset stripper with a control game. Bots reran on seeds 5, 17 and 41 (`bots_r2.md`).

## What held up

| Finding | Round 1 | Round 2 | Verdict |
|---|---|---|---|
| NaN bricks the save | chaos | chaos | Bug, confirmed in code |
| Budget forecast wrong (July 1 = whole budget; wrong after a tier change; ignores cash) | 5 of 6 testers | 7 of 9 | Bug, confirmed in code |
| History end cash includes next July's window, so seasons don't reconcile | 4 of 6 | 7 of 9 | Bug, confirmed in code |
| Grassroots fund goes to the newly relegated | 2 | 1 | Bug, confirmed in code |
| Forecasts don't validate input | 3 | 5 | Bug |
| Money is conserved to the cent | my day-by-day check | chaos, 11 seasons, 3 games | Holds |
| Max budget buys results | bots | bots: best finish in every tier again (Tier 3: 7 promotions vs 5; Tier 1: no relegations vs 7) | Holds; single-club runs are too noisy to see it |
| Tanking pays | bots: $193M end cash at ambition 0 vs $58M Auto | bots $209M vs $74M; stripper +$172M profit vs control's -$230M, and won a Tier 1 title while stripping | Holds, and stronger than thought |
| Squad churn, contracts that don't hold, no player names | most testers | most testers | Design, Phase A by intent; players leave under contract by sale or drain |
| No scale on numbers, no promotion or relegation zones, owner money automatic and unlimited | most | most | Design |
| Control scores 2 to 3 | 6 of 6 | 9 of 9 (2 to 5) | Holds |

## New in round 2

- **Auto-signings are lopsided.** Four testers saw one player take a huge share of the budget (two $35.3M goalkeepers at one Tier 1 club; 55% of a budget on a 33-year-old keeper). Checked on a live world: 29 of 120 league clubs have one player over 30% of the wage bill. Cause: wages settle in proportion to asking wage, and world wage doubles every 12 ability points, so one star absorbs the budget. The billionaire's max-budget season ended in relegation because of it.
- **Hotel class doesn't change fatigue.** Three testers. By design the hotel affects morale, not fatigue, and morale barely moves, so premium hotels look like pure cost. Bus-everywhere is cheapest because the fatigue penalty is capped.
- **Travel matters in aggregate, not visibly.** The travel forecast matched the ledger to the cent in all 5 seasons tested. Bots: bus-everywhere finished worse than Auto in every tier in both rounds, but one club's season can't show it, and nothing shows per-match fatigue.
- **Revenue cliffs.** Relegation from Tier 1 cut revenue 74% in one case; commercial income jumped about 8x after promotion; the Tier 2 cap stopped a cash-rich owner spending.
- **The title playoff is invisible.** Three testers saw a champion who didn't top the table, with no explanation.
- **Relegation fire sale.** Relegation from Tier 1 sold the squad for +$70.9M, which then paid for ambition 1 with no owner money.
- **Pool is a one-year revolving door** (4 of 8 clubs go up each year).
- **Long run looks healthy.** Over 16 seasons dynasties formed and broke (6 titles in 7 years, then a club rose from Tier 2 to win 4 in 5).
- **Interface (`tools/playtest.py`, fixed):** the table header showed next season's tier between June 1 and 30.

## Round 2 scores (fun / clarity / control / realism)

| Tester | Fun | Clarity | Control | Realism |
|---|---|---|---|---|
| Moneyball GM | 4 | 4 | 3 | 4 |
| Small-market romantic | 4 | 4 | 3 | 4 |
| Billionaire | 3 | 4 | 2 | 3 |
| Soccer purist | 5 | 4 | 3 | 5 |
| Newcomer | 4 | 3 | 2 | 5 |
| Steward | 5 | 4 | 3 | 4 |
| Travel optimizer | 4 | 5 | 5 | 6 |
| Asset stripper | 5 | 4 | 3 | 3 |
| Chaos tester | robustness 5, error messages 5 | | | |
