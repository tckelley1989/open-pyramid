# Round 2: The Chaos Tester (seed 206)

## 1. What I tried

- Main game: c044 in Tier 2, 11 seasons at ambition 0. Up to Tier 1 and back.
- Branches:
  - NaN ambition (`nan.pkl`).
  - Ambition 1 paid from hoarded cash (`hoard.pkl`).
  - c101 relegated into the Tier 4 pool (`pool*.pkl`).
- NaN/inf/negative inputs, corrupt saves, repeated decisions, blocked advances, mid-season travel changes.
- Money: rebuilt from ledger and history in all three games. Conserved to the cent; league account ends at 0.

## 2. Bugs (most severe first)

**B1. NaN is accepted and ruins the save (pyramid/decisions.py `_number`).**
- After `decide budget nan`, `status` gives `error: ValueError: cannot convert float NaN to integer`. `advance` crashes in the transfer window.
- No decision is pending any more, so the save cannot be fixed.
- `decide travel nan charter budget nan` is also accepted, and status shows "nan mi".

**B2. The budget forecast is wrong after a tier change (pyramid/decisions.py `budget_forecast`).**
It uses this season's revenue (old tier) against next season's budget, and it ignores cash on hand.

| Season | Forecast owner money | Actual owner money |
|---|---|---|
| 2034, promoted | $50.4M | $19.2M |
| 2035 | $0 | $9.9M |
| Hoard branch, each year | about $13M | $0 |

After the pool year, the forecast max squad budget was $459,375. The actual figure was $1,642,530.

**B3. History end cash includes next season's July 1 transfers (pyramid/game.py `summarize`, taken after `roll_over`).**
- Start + profit + owner money does not equal end cash for any season.
- 2033: profit +$579,909, yet end cash is **-$8,679,284**.
- `status` on July 1 also shows that negative cash.

**B4. `finances` and `history` count revenue differently (tools/playtest.py `show_finances`).**
- `finances` adds category totals above zero. History adds entries above zero, as the spec says.
- 2036: $90.8M against $109.0M.

**B5. Forecasts do not validate input (tools/playtest.py `cmd_forecast`).**
- `forecast budget -3` gives "squad budget $-36,507,307".
- `forecast travel 300 bus budget 200` works even though `decide` refuses the same policy.
- `... palace 200` gives `error: KeyError: 'palace'`.

**B6. An empty save gives a raw `EOFError` traceback, and nothing is logged (tools/playtest.py `load`).**
`--game <directory>` writes a stray `<dir>.log.txt`.

**B7. `squad` is wrong after promotion from the pool (tools/playtest.py).**
The club is in Tier 3 with 0 players, but `squad` says "the club is in the Tier 4 pool".

**B8. Grassroots money goes to the pool after the season's moves (pyramid/season.py `settle_media`).**
- c101 got $2.25M for 2036, a season it played in Tier 3.
- It got $0 for 2037, the year it spent in the pool.
- Needs a spec ruling.

## 3. Confusing or missing information

- When the clock is blocked, `advance` prints only status, with no reason.
- `new` silently overwrites a save. `clubs --seed -1` gives "expected non-negative integer". `--tier 9` prints nothing.
- At the rollover, events list 15 or more bare `p007905 left` lines.
- The travel forecast leaves out morale/comfort and playoff trips.
- Pool clubs keep the ratings of squads they no longer have, and the lottery weights by them.

## 4. Exploits and degenerate strategies

- **Relegation windfall:** At ambition 0 the owner paid $39.3M over three Tier 1 seasons. Relegation then sold the squad for **+$70.9M**, leaving $80.7M of idle cash.
- **Hoarded cash pays for ambition 1:** It covered three seasons at about -$18M a year with $0 owner money.
- **Bus everywhere** (`inf commercial budget inf`): $243,560 against $349,195 on Auto. The fatigue penalty is capped at 4.0 (3.15 here), and 1,695-mile bus trips happen on match day.
- **The pool is a revolving door:** 4 of 8 pool clubs go up each year. c101 was back after one year, carrying $2.7M.

## 5. What I wanted to do but couldn't

Undo or re-decide the budget before the due date; cap bus trip length; see transfer fees and player names in events; use idle cash.

## 6. Scores

- Robustness: **5/10**. Money is exact over 11 seasons, but NaN ruins a save.
- Error messages: **5/10**. `decide` refusals are clear. Forecast errors, tracebacks and the silent block are not.
