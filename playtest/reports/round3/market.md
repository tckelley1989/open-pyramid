# Round 3: The Market Watcher

## 1. Run summary
Seed 309, River City SC (Omaha, Tier 2 West). Six seasons, 2030 to 2035; six July windows of about 1,100 to 1,360 moves each, all parsed.
- 2030: relegated, 17th.
- 2031: Tier 3, 11th, +$1.5M. In September, `decide fire_gm auto` replaced my **good** GM with an **elite** one.
- 2032: +$5M, won Tier 3. Fired the elite GM (`fire_gm yes`); the replacement was rated **good**.
- 2033: Tier 2, 5th, +$4M. Fired again; the replacement was **good** again.
- 2034: $3M dividend, capped at $2.22M. Finished 16th.
- 2035: +$3M, fired the GM in June. Finished 6th.

## 2. Bugs
- `decide fire_gm auto` fired my GM and logged no event. Only `club c055` changed: "good, $200,000 to 2031" became "elite, $75,000 to 2032".
- `decide fire_gm yes` says "done", but the club page doesn't change for weeks and no event is logged. GMs have no names, so a good-for-good swap is invisible.
- Clubs keep spending while insolvent. Garden State Athletic (c036) is fan-owned with owner wealth **-$18,812,706** and cash -$37.9M. Its squad budget is still $109.7M, and it paid Eric Owens a $53.9M fee and $13.5M a year. Lake Merritt (c051) has cash -$41.0M.
- My cash was -$1,281,959 on 1 Jul 2031 and -$2,452,100 on 1 Jul 2032, even though the owner figure was positive.
- `window` columns break for fees of $10M or more.

## 3. Confusing or missing
- In release rows, the payout sits under "Fee" (it is 50% of the remaining contract), the old wage sits under "Wage", and "Reason" is empty. None of this is labeled.
- Sold players show in events as "left" on 30 June. Retirements aren't labeled: Patel and Carvalho, aged 34 and 35, "left" with contracts running to 2032.
- After `decide budget`, `status` shows the old squad budget until July.
- With $10.4M in cash, `forecast budget 3000000` still says "owner money likely needed $3,000,000".
- `fire_coach` and `fire_gm` prompts stop the clock every month.
- I can't see bids, losing offers or the free-agent pool, so I can't check whether "home" really beat more money.

## 4. Is the market believable?
**Partly.**
**Large scale: yes.** In 2030, Tier 1 signings averaged ability 102 at a median wage of $1.16M. Tier 2 averaged 67 at $202K, Tier 3 averaged 48 at $20K. The correlation between ability and log wage is 0.78.

**Close up, it breaks:**
- **Every fee is exactly 4x the buyer's new wage** (385 of 385 sales in 2030, 452 of 452 in 2031, 456 of 456 in 2032). Age, contract length and the seller's leverage don't count, so Carl Phillips (20, ability 95) sold for $808K.
- **GMs release their best players instead of selling them.** Mine released Laurent (138) for a $450K payout and Martinez (96), but kept a 57-rated backup GK on $296K. No club signed Laurent, while a 45-rated player got $2.78M at Tier 1. In 2034 we released Bianchi (GK, 109) at a cost of $2.64M.
- **Released players get huge raises.** Liam Rivera went from $283K to $9.6M.
- **Poor GMs overpay. This works.** Falls City City (poor GM) paid a $14.8M fee plus $3.7M a year for Hernandez (32, GK, 108) on a one-year deal. He is their **third** keeper, behind GKs rated 133 and 132 on half his wage.
- **Squads come out lopsided.** Lake Merritt (Tier 1) left $30M of its budget unspent but starts a GK rated 55 and an MF rated 36. In 2033 my GM signed **two** 109-rated GKs, sold our 18-year-old GK rated 100, and benched a 52-rated FW on $1.50M. Our starting GK was 57 in four of six seasons.
- **Changing GMs did change the window.** The elite GM's window won the league on $6.2M. The next spent $10.5M and the attack got worse. The last one fixed the midfield (102, 98, 75, 75).

## 5. Wanted but couldn't
See the GM's targets and bids. Block a sale or release. Set a position priority ("sign a GK"). See GM names and history. Filter `window` by club or tier.

## 6. Scores
Fun 6, clarity 4, control 3, realism 5.
