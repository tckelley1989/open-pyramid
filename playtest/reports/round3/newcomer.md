# Round 3 playtest: The Casual Newcomer

## 1. Run summary

Seed 305, Platte Albion (Omaha, Tier 2 West). I played 2030 to 2033, four full seasons. 2030: 17th of 18, relegated. 2031: 3rd in Tier 3 Central. I put in $1M but the owner paid $3.39M. 2032: 3rd again. 2033: top of the table after 21 and 25 games, finished 4th. Cash sat at $0 for most of two seasons. Owner confidence was 0.00 at the end of every season, even when I finished in the top four.

## 2. Bugs or crashes

No crashes. Things that look like bugs:
- `advance decision` from a new game, 01 July 2030, ran the whole first season to 02 June 2031 without asking me anything. I was relegated before I had made a single choice.
- `decide budget 1000000` (forecast: "owner money likely needed $1,000,000"). The 2031 finances later showed `owner_equity $3,227,963`, and history showed `owner money $3,392,625`. That is more than 3x the forecast.
- After `decide budget`, `decide objective` and `decide fire_coach yes`, `status` still showed the old values: `figure $-871,969 | objective profit | Squad budget $500,000`. Nothing showed the change until the new season.
- The fire_coach prompt came back every single month for two seasons ("DECISION NEEDED: fire_coach ... the clock is waiting for you"), even with a "good" coach in 1st to 4th place.
- In 2033 at 1st of 16, 43 pts from 25 games, the next status showed 4th, 46 pts from 29 games. That could be real, but no results were shown for that stretch.

## 3. Confusing or missing information (in order)

1. In the `clubs` list every club shows "owner private_equity/fan_owned". I thought I was the owner. Who is this?
2. In status, "figure $-871,969", "edge -4.1" and "owner confidence 0.70" have no explanation. Whose confidence? Mine?
3. Nothing tells me what to do first. `status` lists no decisions and no next step.
4. The first season played itself (see bugs). I had no warning that relegation was close.
5. Relegated, and my squad budget fell from $6.5M to $500k while the wage bill was $6.37M. How does that work?
6. "figure stance / min / max" in the budget prompt. I learned "+ invests, - takes a dividend" only from the last line.
7. I fired the coach. One week later cash fell $952k with no event. I had to guess it was severance (staff line up $806k).
8. Cash went to -$2.1M after the July 2031 window. The GM spent $2.18M on transfers with $48k in the bank. Then cash sat at exactly $0 and owner wealth fell each month. Is the owner bailing me out? That needs a message.
9. Owner confidence fell to 0.09 while we were 3rd, and to 0.00 at the end of the season. No reason was given and no consequence followed. I can't tell whether 0 is game over or nothing.
10. Finished 3rd: no message saying "not promoted". I had to inspect another club to work out that only the champion goes up. The help never says how many teams go up or down.
11. My GM released my best young striker (age 21, ability 93) and paid $262k to do it. The window list gives no reason for releases.
12. `decide ... auto` replies only "done." It never says what it picked. I found out later it set the objective to "profit".
13. Confidence went from 0.29 to 0.00 overnight on 02 June 2033.

What would help: a one-screen "what to do now" in status, plain-English labels, a promotion/relegation zone marked on `table`, an end-of-season summary that says why confidence changed, and an event for every big cash move.

## 4. Balance and realism

- Two relegation-level squads in a row. Then a budget above the "title" target ($2.5M against $1.48M) still gave only 3rd. I don't know what the targets mean.
- When only 1 of 16 teams goes up, a "title_or_promotion" objective at 3rd is a fail every year. That is harsh for a newcomer.
- Paying severance to release a 93-ability 21-year-old while signing teenagers rated in the 40s looks wrong.
- A real owner would not let the GM spend 45x the cash on hand.

## 5. What I wanted to do but couldn't

- Stop the GM from releasing or selling a player, or cap transfer spending.
- See the promotion and relegation lines.
- Ask "how am I doing?" and get a sentence back.
- Pause before the season starts. The first command should stop at the first decision, not at the end of the season.

## 6. Scores

- Fun: 4
- Clarity: 2
- Control: 3
- Realism: 5
