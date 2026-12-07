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
