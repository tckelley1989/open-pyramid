# Playtest round 2: The Travel Optimizer

Seed 208, Duwamish Albion (Seattle, c007), budget held at ambition 0.20 throughout. Game file `playtest/r2/travel/game.pkl`.

## 1. Run summary

Seattle is far from nearly every rival. The club fell from Tier 1 to Tier 3 West, so I tested three travel maps.

| Season | Tier | Policy (bus mi, mode, hotel, overnight mi) | Forecast | Actual ledger | Fatigue (forecast) | Finish | Home / away pts per game |
|---|---|---|---|---|---|---|---|
| 2030 | 1 | 3000 commercial budget 9999 (all bus) | $556,865 | $556,865 | 3.84 | 16/20 | 1.53 / 0.68 |
| 2031 | 1 | same (see bug 1) | not taken | $542,842 | ~3.8 | 20/20, relegated | 0.95 / 0.26 |
| 2032 | 2 W | 0 charter premium 0 | $1,054,927 | $1,054,927 | 0.40 | 18/18, relegated | 0.94 / 0.59 |
| 2033 | 3 W | 0 commercial budget 0 | $301,714 | $301,714 | 0.67 | 9/16 | 1.40 / 1.13 |
| 2034 | 3 W | 3000 commercial budget 9999 (all bus) | $154,770 | $154,770 | 3.17 | 8/16 | 1.53 / 1.47 |
| 2035 | 3 W | 0 charter premium 0 | $505,091 | $505,091 | 0.21 | 3/16 | 1.93 / 1.13 |

The forecast matched the ledger to the cent every season I checked.

## 2. Bugs or crashes

1. Cash does not match reported profit. The history says 2031 profit was -$1.2M, yet end cash went from $27.5M to $79.0M. The history says 2032 profit was +$66.8M, yet cash rose only $3.3M.. The ledger does not reconcile, or transfer money stays out of profit.
2. After relegation, `table` puts the new tier's name ("Tier 3 West table") over the standings of the old league (Tier 2 West clubs).
3. `forecast budget 0.2` on day one said "owner money likely needed $71,288,727", the full squad budget. In June the same command said $351,184.

## 3. Confusing or missing information

- `advance decision` played a full season (2031) without stopping, because travel is never a scheduled decision. I lost a season of the experiment.
- "Auto (tier default)" never says what the default is.
- Fatigue appears only in the forecast. No match report, squad screen or event shows it, so I could not see it working.
- The forecast gives one total. It has no per-trip list, no distances and no breakdown by mode.
- "Ability points" has no scale. Is 3 points a lot when the attack rating is 68?

## 4. Is travel a real trade-off?

Partly. Money: yes. Football: not visibly.

- **Cost is real at the bottom of the pyramid, trivial at the top.** In Tier 3 the gap from all-bus to charter-premium was $350k, about 7% of a $5M revenue, and it pushed the "owner money likely needed" figure up. In Tier 1 the gap was $1.6M on $100M, about 1.6%.
- **Several options are strictly dominated.** Hotel class never changed fatigue: in Tier 1, budget, standard and premium all gave 1.18, at $651k, $680k and $748k. "Charter, no overnight" (1.80, $2.15M) loses to "commercial, overnight" (1.18, $0.68M). Long bus trips save about $30k for about 2.5 extra fatigue points. In practice the choice comes down to two settings: commercial with an overnight stay, or charter with an overnight stay. The bus radius matters only where rivals are within about 500 miles (Tier 3 West).
- **The fatigue effect does not show in results.** Home ppg minus away ppg: all-bus seasons 0.85, 0.69 and 0.06; charter seasons 0.35 and 0.80; commercial 0.27. In Tier 3 the best away record came in the all-bus season (3.17 fatigue), and the worst came in charter-premium (0.21 fatigue). Noise swamps the travel signal.

## 5. What I wanted to do but couldn't

- See per-match fatigue, or a "travel cost us X points" figure.
- Override the policy for one trip, for example charter only for a title six-pointer.
- See the trip list with distance, mode and cost.
- Have the game ask me about travel each June next to the budget.

## 6. Scores

- Fun: 4. The space is interesting to map once, then it collapses to two settings.
- Clarity: 5. The forecast is exact, but it is a black box with unitless fatigue.
- Control: 5. Many knobs, but the hotel knob does nothing for fatigue.
- Realism: 6. Costs scale sensibly with tier and geography; a sports scientist would argue for the free hotel upgrade.
