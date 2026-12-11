# Playtest round 3: the BM market (December 11, 2026, build after PR #30)

Nine AI persona testers on seeds 301 to 309 (reports in `reports/round3/`), plus bots on seeds 2, 23 and 37 (`bots_r3.md`). Claims marked "verified" were checked against the code or a saved game.

## Bugs

| # | Bug | Testers | Status |
|---|---|---|---|
| 1 | A chosen dividend usually pays $0: it is checked against June 30 cash, the July window then spends that cash, and on July 1 `post_owner_figures` caps it at what is left | 3 | Verified (`owners.capped`, order in `season.roll_over` then `game` season start) |
| 2 | Owner money paid runs about 2x the chosen figure (+$310k drew $1.30M; $250M chosen, $405M paid) and the forecast says "$0 likely needed": fees, release buyouts and the overspend tolerance are paid in the window before any revenue, and automatic cover makes up the gap | 6 | Verified in mechanism; forecast omits window costs |
| 3 | Firing suggestions repeat monthly, even daily, and stop the clock (20 suggestions in 14 seasons for one tester; suggested while 1st) | 4 | To fix |
| 4 | Firing the coach and the general manager on the same day replaces only one (one `fire_target`); `fire_gm no` cancels a pending coach suggestion | 1 | Located in `decisions._fire_type` |
| 5 | The figure range printed in the prompt is refused at its ends (rounding: shown -31,606,762, allowed -31,606,761.84) and goes stale between June 2 and 15 | 3 | To fix |
| 6 | A new game starts July 1, after the June decisions, so season 1 is played with no owner choices | 5 | To fix |
| 7 | `window --mine` labels your purchases as "sale"; `decide ... auto` doesn't say what it chose; `status` shows the old figure until July | 4 | Interface |
| 8 | `history` shows another club as champion in seasons the tester won, and marks "CHAMPIONS" in a season finished 7th | 1 | To check (may be the title playoff, which nothing explains) |

## Design problems the market exposed

- **No insolvency.** Cover is automatic and unlimited (December 7 ruling), so owners go below zero and keep paying: 14 owners negative after 14 seasons in one world (a fan-owned owner at -$186M), a club with -$37.9M cash and owner wealth -$18.8M still carrying a $109.7M squad budget. Verified: 25 to 30% of clubs show negative cash on July 1.
- **Your own figure has no cap.** AI billionaires are capped (Ruling 4); you can put $2.48B into a Tier 2 club in one season (attack 130.6, promoted on 94 points).
- **Fees are always exactly 4x the new wage** (1,293 of 1,293 sales; 862 of 862 in another world). Age, contract length and ability play no part.
- **No contract renewals.** Clubs can't extend a player before expiry, so the core walks every summer: no 2030 starter left by 2033 at one club; 11 to 12 changes a summer.
- **Releases instead of sales.** Clubs release stars to fit budgets and pay huge buyouts ($19.2M for an 18-year-old rated 131); the player then signs elsewhere at a large raise ($283K to $9.6M; $20.6M a year at a club whose owner had negative wealth).
- **Squad building.** Not confirmed: "3 to 5 goalkeepers" (every squad has exactly 3). Confirmed: expensive third keepers ($14.8M for a 32-year-old third choice) and weak starters left at one position for years (a starting keeper rated 57 in four of six seasons).
- **Firing is a confidence reset.** Firing resets owner confidence to 0.6; firing daily redraws staff for about $1M each, without limit. Confidence reads oddly (0.00 after winning the league on points but losing the playoff; 1.00 while 16th under a profit objective).
- **The Tier 4 pool still pays** (about $2.2M a season against a $0.8M loss in Tier 3).
- **Steep tier gaps.** Squad budgets around $100M, $10M and $1.5M by tier (Tier 1 about 16x Tier 2, against 4 to 5x for the Premier League and Championship).
- **Stripping pays slowly.** Maximum dividends and profit objective at a Tier 1 club: owner +$141M over the control after six seasons, but $57M worse after three, and the club fell from champions to 16th while staying in Tier 1 on a $10M wage bill.

## Money and results (bots, finish = position / league size, lower is better)

| Start tier | auto | max_budget | min_budget |
|---|---|---|---|
| 1 | 0.39 | 0.39 | 0.66 |
| 2 | 0.52 | 0.44 | 0.66 |
| 3 | 0.44 | 0.25 | 0.63 |

Same as round BM.6b: spending pays in Tiers 2 and 3, not in Tier 1 (depth waits for B3).

## What testers reached for

Contract extensions; blocking a sale or release; telling the general manager which position to sign; seeing bids and the free-agent pool; staff names and events when they change; promotion and relegation lines in the table and rules in the help; an explanation of the title playoff.

## Scores (fun / clarity / control / realism)

| Tester | Fun | Clarity | Control | Realism |
|---|---|---|---|---|
| Moneyball GM | 4 | 3 | 2 | 3 |
| Small-market romantic | 6 | 4 | 3 | 4 |
| Billionaire | 6 | 4 | 4 | 5 |
| Soccer purist | 4 | 4 | 3 | 4 |
| Newcomer | 4 | 2 | 3 | 5 |
| Steward | 5 | 5 | 3 | 4 |
| Asset stripper | 5 | 4 | 4 | 3 |
| Market watcher | 6 | 4 | 3 | 5 |
| Chaos tester | robustness 6, error messages 6 | | | |
| **Average (8)** | **5.0** | **3.8** | **3.1** | **4.1** |
| Round 2 average (8) | 4.3 | 4.0 | 3.0 | 4.3 |
