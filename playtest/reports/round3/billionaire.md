# Round 3 playtest: The Billionaire Spender

## 1. Run summary
Commonwealth County (c012, Boston, 5.0M metro, Tier 1), seed 303, ranked 10th of 20 by starting cash. Six seasons, 2030 to 2035. Travel: `decide travel 0 charter premium 0` all run (bill $1.90M vs $1.68M auto; fatigue 0.40 vs 0.56).

| Season | Owner figure | Squad budget | Owner money actually paid | Finish | Staff moves |
|---|---|---|---|---|---|
| 2030 | $28.7M (preset) | $82M | $28.7M | 10th, 54 pts | fired GM and coach in June |
| 2031 | $100M | $155M | $150.6M | 7th, 66 pts | fired coach Nov |
| 2032 | $200M | $272M | $233.4M | 1st, 92 pts | fired GM June; kept coach |
| 2033 | $250M | $349M | $405.1M | 1st, 90 pts | fired coach July |
| 2034 | $150M | $260M | $223.7M | 3rd, 85 pts | fired GM, then coach |
| 2035 | $0 (test) | $107M | $20.0M | 7th, 61 pts | fired GM Aug |

Title objective every year. I put in about $1.06B for two titles. Money did buy power, after a one-year lag.

## 2. Bugs
- **The `history` champion column is wrong.** `history` shows `2031: finished 7/20 (CHAMPIONS); Tier 1 champion Commonwealth County` (Forest Park won 2031), then `2032: finished 1/20; Tier 1 champion Sporting Peachtree` and `2033: finished 1/20; Tier 1 champion Desert Rovers`. I won 2032 and 2033. The CHAMPIONS flag and the champion name are attached to the wrong seasons.
- **Owner money is higher than the figure I chose, and the game does not say so.** I chose $100M and paid $150.6M. I chose $250M and paid $405.1M. With `decide budget 0`, owner wealth still fell $20M and cash sat at exactly $0 for months.
- **Cash goes deeply negative.** On 1 July 2033, `status` showed `Cash $-156,594,945`, the result of window fees booked before any owner money came in. Nothing happened as a result.
- **Owner confidence ignores results.** I won the league with 92 pts and confidence was 0.00. A fire_coach suggestion came while I was 1st (63 pts from 27 games).
- **The coach rating lags after a firing.** Right after `decide fire_coach yes`, `club c012` showed `head coach average ... to 2035`. A month later it showed `coach poor`.
- **A GM firing does nothing visible until July.** After `decide fire_gm yes` the GM was still "good, to 2031". The replacement appeared months later, and it was "poor".

## 3. Confusing or missing information
- **The first season starts on 1 July with the budget already set**, so the first window runs before the owner decides anything (`refused: no season_budget decision is waiting`).
- **The travel arguments are not documented.** I had to work out by trial what the 4 values mean (bus mile limit, flight, hotel, night-before mile limit). `decide -h` lists only `args`.
- **Premium hotels cost about $68k more and change nothing.** Fatigue was 0.40 in both the premium and standard forecasts.
- **`window` labels my purchases as "sale".** For example, `sale Matías Diop Sunset Rovers -> Commonwealth County $69.6M`. "sale" seems to mean "transfer with a fee", but it reads as the opposite.
- **The squad budget is not a cap.** Wage bills ran $185M against a $155M budget, and $345M against $349M.
- **Owner confidence has no breakdown**, so I could not tell why it moved.
- **Nothing explains "edge".** It stayed negative (-1 to -6) all run, while rivals with "good" coaches were at +3 to +6.
- **Fan-owned Salish City shows owner wealth of -$18.3M.**

## 4. Balance and realism
- **Money buys titles, but at poor value.** Peachtree won 2034 (94 pts) on $172M; I was 3rd (85 pts) on $257M. San Diego was 3rd in 2031 (79 pts) on $80M; I was 7th on $155M.
- **The title target is far below what it took to win.** It said $115M to $148M, and my titles took $272M to $349M.
- **Firing only ever replaced staff with "average" or "poor" ones.** Six firings never produced a "good" coach or GM. That is the main reason my edge stayed negative, and a billionaire cannot buy coaching quality.
- **The first big window was badly unbalanced.** The GM signed four DFs rated 184 to 196 and started FWs rated 116 and 101 (attack 126 vs defense 174). A poor GM signed an 18-year-old rated 102 on a $17M wage.
- **Cutting the budget to $0 dropped defense from 164 to 112 in one window**, and the team fell from 3rd to 7th. That is plausible.
- **Firing suggestions nag.** The game suggested firing the GM every month from August 2035 to June 2036.
- **The max owner figure is the whole $3.4B fortune.** That is fine, but nothing pushes back: no FFP and no board limit.

## 5. What I wanted to do but couldn't
- Hire a specific coach or GM, or pay more for a better one.
- Set the budget before the first window.
- Tell the GM which positions to prioritize, or cap transfer fees.
- See a forecast of the real owner cost, including the top-ups.
- Spend on stadium, academy or facilities.

## 6. Scores
Fun 6, Clarity 4, Control 4, Realism 5.
