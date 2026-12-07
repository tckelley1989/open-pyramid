# US Soccer Pyramid Game: Design Doc

Dec 6, 2026 · @Tyler

## Concept

You are the owner and general manager of one club in an alternate United States where soccer runs as an open, 120-club pyramid with promotion and relegation. The goal is to build a club that climbs and survives without going broke. Realism is the design rule: every rate traces to a real benchmark, and the economy, not scripted events, decides outcomes.

**Your role.** You control budgets, the stadium, transfers, contracts, staff, academy, ticket prices and debt. The head coach you hire picks the team and sets tactics, so your lever on the pitch is who that coach is. Coach mode, where you play as the coach, is year-two work.

**Starting point.** Pick any of the 120 clubs and any start year. Money figures scale to the chosen year, so a 1996 start and a 2040 start feel different. A Tier 3 start is the classic climb. A Tier 1 start is a test of staying solvent at the top.

**How you win.** The game is open-ended. Each season the owner sets objectives (promotion, survival, profit, academy output), and a career score tracks trophies, promotions, solvency and players developed.

**How you lose.**

- **Fired:** the owner's confidence falls below a threshold after missed objectives or losses.
- **Insolvent:** cash runs out and the club enters administration, with a points deduction and forced player sales.
- **Delicensed:** the club fails the stadium, debt or spending rules and is moved down a tier.

**Realism rules for the build.**

1. Your club gets no hidden bonuses. AI clubs follow the same rules and the same formulas.
2. Every probability, rate and price has a stated real-world target in the calibration section.
3. If a mechanic can't be calibrated, it stays simple until it can.

## Reference games

Football Manager is the reference for the football layer, Football Chairman is the reference for the owner's role, and neither models money as deeply as this game will. Borrow mechanics and conventions only: no database, text, interface or code.

| Game | Borrow | Leave out |
| --- | --- | --- |
| [Football Manager 26](https://www.g2a.com/news/features/football-manager-26-release-time-platforms-file-size-beta-and-new-features/) | 1-20 attributes with hidden current and potential ability; scouting ranges that narrow with viewing; staff attributes; owner objectives and confidence; match output (stats, ratings, match feed) as a realism benchmark; its pre-game editor to mock the pyramid before coding | The worldwide club database, the manager-centric tactics screens, its simplified finances |
| [Football Chairman Pro](https://apps.apple.com/us/app/id992140496) | The owner's loop: climb from the bottom divisions, hire and fire coaches, set prices, upgrade facilities, live under spending rules | Its light match model and shallow finances |
| [Football Boardroom](https://store.steampowered.com/app/4881970) | A chairman-style sim in Early Access: watch how it paces a week and presents board decisions | Anything not yet proven in release |

**Scope compared with Football Manager.** One country, 120 professional clubs plus an abstracted Tier 4, about 3,600 players in squads, and a generated international market priced by region instead of foreign club databases.

## Version one scope

Version one is an owner game with a statistical match model, sized for one person using AI coding tools at 6 to 8 hours a week. Anything that doesn't serve the owner's role waits for year two or is cut.

| In version one | Year two or later |
| --- | --- |
| Owner mode | Coach mode |
| Statistical match model with key moments | Possession-based match engine |
| 120 clubs in Tiers 1-3, Tier 4 abstracted | Tier 4 as individual clubs |
| Streamlit interface | A dedicated game interface |
| Concacaf as a qualification flag | Concacaf matches |

Graphics, animation and multiplayer are cut.

**Biggest design risk.** The owner's decisions reach results slowly and through the coach, so the role can feel passive. Version one answers this with weekly decisions that pay off soon (prices, sponsor offers, negotiations, coach and player disputes) and reports that explain every result. The Phase A slice is the test: if one season isn't fun to follow, more systems won't fix it.

## The world

The game world is the four-tier pyramid from the [Theoretical US Soccer Pyramid](https://claude.ai/artifact/LT1wJhxgaFMmVgKTnxQKF7) Sheet: 120 professional U.S. clubs, every tier on a July-to-May calendar. That Sheet holds the market list, revenue split, club finances and stadium financing that seed the game. Its real club names only mark markets: every club in the game is fictional, and the world is an alternate history, not a forecast. Canadian clubs and women's leagues are out of scope.

| Tier | Clubs | Structure | League games | Moves between tiers |
| --- | --- | --- | --- | --- |
| 1. National | 20 | One table, playoffs for the title | 38 | Bottom 2 down, 18th plays the Tier 2 playoff winner |
| 2. Conference | 36 | East and West, 18 each | 34 | Conference winners up, playoff winner up, bottom 2 each down |
| 3. Regional | 64 | Four divisions of 16 | 30 | Four division winners up, four down |
| 4. State and local | Open | Semi-pro and amateur | Varies | Winners up if licensed |

**Calendar.** All tiers play mid-July to May with a winter break from mid-December to early February. Tier 3 takes a longer break, and its December and February games go to warm-weather or domed venues. One shared calendar fixes the promotion gap a split calendar would create.

**Money rules.**

- **Media pool:** $600M a year to start, split 75/15/7/3 by tier. Tier 1 money splits 50% equal, 25% by finish, 25% by TV picks.
- **Parachute:** one season at 40% of the Tier 1 equal share. A two-year 55/45 option is a game setting.
- **Squad-cost cap:** 55% of revenue in Tier 1, 35% in Tiers 2 and 3, on a three-year average. Squad cost means wages plus transfer amortization.
- **Debt rule:** stadium debt service can't exceed operating profit on a three-year average.
- **Infrastructure fund:** 2% of the media pool, paid as grants covering 20-30% of a Tier 2 or Tier 3 stadium.
- **Training compensation:** youth clubs are paid when players they developed sign or transfer.

**Licensing.** Minimum stadium capacity is 18,000 in Tier 1, 8,000 in Tier 2 and 3,000 in Tier 3. Promoted clubs get three seasons to comply, with temporary seating allowed. Reserve teams can't enter the pyramid, and one owner can't hold two clubs in the same tier.

**Cups.** The U.S. Open Cup includes every tier, and its winner earns a Concacaf Champions Cup place. Tier 1 sends its top three as well.

**Club identities.** A generator builds each fictional club from its market: a name drawn from local places, landmarks and naming conventions (FC, SC, United, Athletic, City), plus a nickname, colors, a founding year and a home ground name. Pre-start history then fills in records and rivalries.

## Core loop and time model

The simulation runs on a daily tick, with matchdays, weekly payroll, monthly reviews and an end-of-season pass layered on top. This is the same tick structure as a Paradox-style economy sim, so the finance engine and the football engine share one clock.

| Cadence | What the engine does | What you decide |
| --- | --- | --- |
| Daily | Training, fitness and injury recovery, morale drift, scouting progress | Scouting assignments; approve or question the coach's training plan |
| Matchday | Statistical match model for every fixture, gate receipts, injuries, cards | Nothing on the pitch: the coach picks lineup and tactics |
| Weekly | Wages paid, attendance trend updated, transfer offers resolved | Bids, contract offers, loans in and out |
| Monthly | Sponsor billing, owner confidence review, cash and debt check | Ticket prices, marketing spend, owner requests |
| Season end | Media distribution, promotion and relegation, licensing review, aging, retirements, academy intake | Next season's budget split, stadium projects, financing |

&#91;embedded content: season calendar · 6 phases, 2 transfer windows\]

The two transfer windows are where you reshape the squad; the season-end pass is where tiers, licenses and money are reset.

## Club management systems

Every club runs the same profit-and-loss model as the Sheet's Club P&L tab, recalculated on the tick. Revenue has four lines and costs have six, and the spending cap and debt rule bind on three-year averages.

### Revenue

- **Matchday:** attendance × (ticket yield + concessions and parking per fan), for each home date.
- **Central media:** the tier's share of the media pool, paid monthly, with Tier 1 merit money settled at season end.
- **Commercial:** sponsor contracts with a term, a value and performance clauses. New deals price off market size, tier, recent success and star players.
- **Other:** non-soccer stadium events (only if the club controls its venue), player sales, cup prize money.

### Attendance

Attendance per home game is demand capped by capacity:

```latex
A = \min\left(C,\; D_{market} \cdot M_{tier} \cdot \left(1 + \beta_f F + \beta_s S + \beta_x X\right) \cdot \left(\frac{P}{P_{ref}}\right)^{\varepsilon} \cdot W\right)
```

C is capacity, D the market's base demand, M a tier multiplier, F recent form, S what's at stake (title, promotion, relegation), X star players, P the ticket price and W a weather and kickoff-time factor. The price elasticity ε starts at −0.3, since sports ticket demand is generally inelastic, and is a calibration target. Fan base size and loyalty move slowly, so a relegated club keeps most of its crowd for a season.

### Costs

- **Squad cost:** wages plus transfer amortization, capped at 55% (Tier 1) or 35% (Tiers 2 and 3) of revenue.
- **Football operations and travel:** coaching, medical, analytics, scouting. Travel cost comes from actual distances, so a national Tier 1 costs more to travel than a regional Tier 3.
- **Academy:** set by you, it drives youth intake quality.
- **Stadium:** fixed costs plus 25% of matchday revenue as variable cost, or lease payments if the venue is public.
- **Admin, marketing and staff.**

### Stadium and capital

- **Options:** lease a public or college venue, expand with permanent or temporary seats, or build new.
- **Cost per seat:** about $30,000 in Tier 1 and $12,000 in Tier 2, from recent builds.
- **Financing:** club debt (limited by the debt rule), a public partner's share, infrastructure fund grants and owner equity. Projects take 2-3 seasons and can overrun.

### Cash, debt and ownership

The club holds a cash balance that every tick draws on. Each owner has wealth, patience and risk appetite, and decides whether to inject cash when the club runs short. With no owner cash and no credit, the club enters administration: a 12-point deduction, a transfer embargo and forced sales.

### Staff

You hire a head coach, assistants, a goalkeeping coach, physios, scouts and an academy director. Because the coach sets tactics, choosing the coach is your main lever on results, as hiring and firing managers is in Football Chairman. Each has attributes (coaching, tactics, playing style, man-management, youth development, judging ability) and a salary that counts toward operations, not the squad cap.

## Business decisions

Business decisions are the owner's fast levers, and they fill most of the week. They all act on one fan base model, so every price, deal and campaign has a short-term payoff and a long-term cost or benefit.

### The fan base model

Each club carries four stocks that move week to week:

- **Casual fans:** gained and lost quickly with results, marketing and star players.
- **Core fans:** slow to build and slow to lose; loyalty and community work grow them.
- **Season ticket holders:** a share of core fans who renew yearly, depending on price and last season.
- **Sponsor appeal:** commercial value, driven by fan base size, success and visibility.

Results and decisions move the stocks, and the stocks drive revenue. A price rise earns money this week and drains core fans over seasons, while marketing turns money into casual fans now and some core fans later.

### Market size and culture

Under the fan base sits each club's market: its metro population, its share of that metro and its soccer culture. Crowds and income grow with population at a decreasing rate (a metro ten times bigger supports about 2.2 times the crowd), clubs in the same metro split it, and culture explains what population can't.

Culture has two layers that move slowly with results and decisions:

- **Market culture** belongs to the city and is shared by every club in it, so one club's success lifts its local rivals too.
- **Club loyalty** belongs to one club and keeps fans coming after a relegation. It feeds the core fans stock.

Once a season each layer moves 15% of the way toward a target set by what happened, so a lasting change takes about five seasons to show in full. Both stay between 0.5 and 2.0, with smaller gains near the top, and loyalty falls more slowly than it rises.

| Raises the target | Lowers the target |
| --- | --- |
| Promotions, titles, cup runs | Repeated relegation, long losing spells |
| Community programs and youth clinics | Cutting community work |
| Affordable tickets and a supporters' section | Prices well above what fans will pay |
| Playing homegrown players | Insolvency, points deductions, owner turmoil |
| A downtown soccer-specific stadium | A half-empty stadium shared with other tenants |

Culture is fixed at its seed in Phase A, moves with results and your decisions in Phase B, and moves with AI clubs' decisions in Phase C.

### Market data layer

Every place the plan uses one flat number for all clubs gets a public data source and a formula, so markets differ for real reasons. Each factor ships in the phase where the system it touches is built.

| Factor | Data source | How it enters the game | Phase |
| --- | --- | --- | --- |
| Metro population | Census 2025 metro estimates | Base demand grows with population to the 0.35 power | A |
| Travel | Club coordinates (great-circle distance) | A cost for every away trip, by bus or charter flight | A |
| Local economy | BEA GDP by metro | Commercial income scales with metro GDP to the 0.5 power; clubs in one metro share the sponsor pool | B |
| Price level | BEA Regional Price Parities | Wage demands scale with the square root of the local price level; ticket ceilings scale with it in full | B |
| Other sports | Count of NFL, NBA, MLB and NHL teams per metro | Demand × (1 + teams)^−0.1, so four teams cost about 15% | B |
| Weather | NOAA monthly climate normals | Attendance factor: 1 − 0.012 × degrees below 50°F − 0.15 × share of wet days; a dome scores 1 | B |
| Local TV market | Nielsen market rankings | Value of local media rights offers | B |
| Talent supply | High school soccer participation by state (NFHS) | Academy intake quality between 0.8 and 1.2 | B |
| Population by year | Census historical estimates and projections | Metro population matches the chosen start year | C |
| Stadium cost | Regional construction cost index | Cost per seat varies by metro | C |

The exponents and weights are starting values to calibrate. The data are public and get pulled into the club files one source at a time.

### Travel

Every away trip is a choice of how to go, when to leave and where to stay. Cheaper travel tires the team and lowers morale, and both cost rating points on the pitch, so travel trades money against results.

| Choice | Options |
| --- | --- |
| Mode | Bus (50 mph door to door), commercial flight (3.5 hours of airport time plus 450 mph), charter (1 hour plus 480 mph) |
| Departure | Match day, the day before (one hotel night) or two days before (two nights) |
| Hotel | Budget, standard or premium |

**Fatigue.** A trip's fatigue is F = mode factor × travel hours × rest factor + time zones crossed × zone factor, plus 2 for a match-day trip over four hours. Mode factors are 1.0 for bus, 0.7 for commercial and 0.4 for charter. Leaving a day early halves both the travel and time-zone terms; two days early cuts travel to a quarter and removes the time-zone term. The away team loses 0.08 × F rating points for that match, up to 1 point.

**Morale.** Each trip scores comfort: mode (bus 0, commercial 1, charter 2) plus hotel (budget 0, standard 1, premium 2). Players expect more in higher tiers: 3 in Tier 1, 2 in Tier 2, 1 in Tier 3. Morale moves by 0.03 × (comfort − expectation) per trip, stays between −1 and +1, drifts back toward 0 by 10% a week, and adds 0.5 × morale to the team's rating. Results move it too.

**Example: a Tier 1 trip from Seattle to Miami (2,730 miles, three time zones).**

| Plan | Cost | Fatigue | Rating penalty | Morale change |
| --- | --- | --- | --- | --- |
| Charter, day before, standard hotel | $154,000 | 2.8 | −0.23 | +0 |
| Commercial, day before, standard hotel | $46,600 | 4.9 | −0.39 | −0.03 |
| Commercial, match day, no hotel | $41,800 | 11.7 | −0.94 | −0.06 |

The charter costs $107,000 more than the commercial flight for 0.16 rating points, about 0.6% more expected goals for and 0.6% fewer against. Worth it for a title decider, hard to justify for a dead rubber.

**Standing policy.** You set a default by distance band (for example bus under 300 miles, commercial to 1,200, charter beyond) and override it for big matches. AI clubs pick plans from their budgets and the match's stakes. In Phase A every club uses its tier's default; your choices arrive in Phase B, and fatigue moves to individual players' fitness once players exist.

### Operations decisions

Thirteen more decisions follow the travel pattern: money buys a traceable effect on the pitch. All ship in Phase B, since most act on individual players. The numbers are starting values to calibrate.

**Medical and performance spending**

| Decision | Trade-off | Mechanic |
| --- | --- | --- |
| Medical staff budget | Salaries vs days lost to injury | Injury risk × (1 − 0.3 × medical quality); recovery time shortened by up to 25% |
| Recovery and sports science | Staff and equipment vs fatigue | Daily fatigue recovery rises by up to 30%, worth most in congested weeks and after long trips |
| Return-to-play policy | A key player back sooner vs reinjury | Returning a week early doubles reinjury risk for 30 days |
| Analytics department | Salaries vs transfer mistakes | Scouting ranges narrow by up to 40% and valuation error shrinks |

**Pitch and stadium operations**

| Decision | Trade-off | Mechanic |
| --- | --- | --- |
| Pitch surface | Grass (costly, fewer injuries), artificial turf (cheap, more event dates, disliked by players) or hybrid | Turf adds 15% to injury risk and cuts signing appeal; grass loses event dates in winter |
| Pitch size | Within league limits | Narrow pitches add up to 0.3 rating points for direct, defensive styles; wide ones the same for possession styles, matched to the coach |
| Kickoff times | Evening (cooler, TV slots), afternoon (families) or weekday (smaller crowds) | Shifts attendance and the weather factor; some slots pay a broadcast bonus |
| Away fan allocation | Ticket revenue vs home atmosphere | Each 5% of seats given to away fans trims home advantage by 0.01 |

**Squad economics**

| Decision | Trade-off | Mechanic |
| --- | --- | --- |
| Bonus structure | Lower wages with win and promotion bonuses, or higher fixed wages | Bonuses add up to 0.1 morale after wins and keep costs flexible, but a great season can breach the spending cap |
| Injury insurance | Premiums vs paying injured players' wages | Premiums priced from squad age and injury history; claims cover wages after 30 days out |
| Relocation and family support | Cost vs settling-in time | New signings reach full form in half the time and avoid early morale dips |

**Player time**

| Decision | Trade-off | Mechanic |
| --- | --- | --- |
| Community appearances | Small fatigue cost vs culture and sponsor appeal | Raises the club loyalty and market culture targets |
| Preseason plan | Overseas tour (revenue, fatigue) or home camp (fitness) | Sets fitness and form for the first month of the season |

### Levers

| Lever | Your decision | Cadence | Trade-off | Phase |
| --- | --- | --- | --- | --- |
| Ticket prices | Price by section and match; youth and family discounts | Each match, plus a season plan | Revenue now vs fan base later; elasticity starts at −0.3 | B |
| Season tickets | Price, perks, renewal deadline | Yearly, with mid-year pushes | Cash up front and stable crowds vs lower yield per seat | B |
| Sponsorship | Accept, counter or reject shirt, sleeve, training kit, naming rights and local partner offers | Offers arrive any week with deadlines | Long deals lock value; short deals reprice after success | B |
| Sponsor fit | Reject a high bidder fans dislike | With offers | Money vs fan sentiment | B |
| Marketing | Split budget across brand, local ads and digital | Monthly | Diminishing returns; part pays off next season | B |
| Merchandise | Kit design, stock order, pricing | Preseason order, mid-season restock | Unsold stock is written off; a star signing can sell out the run | B |
| Community programs | Youth clinics, school visits, charity matches | Seasonal | Slow, cheap core-fan growth; helps public stadium deals | B |
| Premium seating | Build suites and club seats; price hospitality | Capital project, then yearly prices | High margin, high build cost, demand tied to the local economy | B |
| Stadium events | Book concerts, college games and other events | Monthly calendar | Extra revenue vs pitch wear and fixture clashes | B |
| City relations | Lobbying, public commitments, election timing | Ongoing | Goodwill unlocks public stadium money | B |
| Ownership capital | Minority investors or loans | When needed | Cash now vs control and profit demands | B |
| Concessions | In-house or outsourced; item prices | Yearly contract, monthly prices | Margin and risk vs a guaranteed cut | B |
| Local media | Sell local radio, streaming or content rights | Every 2-3 years | Revenue vs reach | B |
| Supporters' section | Size, price, safe standing | Yearly | Atmosphere lifts the matchday vs yield per seat | B |
| Travel | Mode, departure day and hotel for each away trip, or a standing policy | Each away match | Cost vs fatigue and team morale | B |

### The owner's week

A typical week offers a sponsor counteroffer with a Friday deadline, a price call for a rivalry match, a marketing report showing which campaign moved renewals, and a merchandise restock decision after a star's hat trick. Signings and stadium projects run on the longer clock, so every week holds decisions with a visible payoff within days.

## Players

Each player is a set of visible attributes the match engine reads directly, plus hidden traits that drive development, consistency and injuries. The scales follow Football Manager's convention: visible attributes on 1-20, and a hidden current and potential ability on 1-200 that cap how high the attributes can go. Every player is generated, so no real names or likenesses are used.

| Group | Attributes (1-20 scale) |
| --- | --- |
| Technical | Passing, first touch, dribbling, finishing, long shots, crossing, tackling, heading, set pieces |
| Physical | Pace, acceleration, stamina, strength, agility, jumping |
| Mental | Decisions, positioning, anticipation, composure, vision, work rate, off-the-ball movement |
| Goalkeeping | Shot stopping, handling, command of area, distribution, one-on-ones |
| Hidden | Current ability and potential ability (1-200 each), consistency, injury proneness, professionalism, ambition, loyalty, leadership, big-game temperament |

**Development and aging.** Each attribute grows toward the player's potential at a rate set by age, training quality, coaching staff, minutes played and professionalism. Physical attributes start declining around 29 and mental ones later, while goalkeepers peak later than outfield players. Growth stops being guaranteed after 23.

**Condition.** Fitness falls with minutes and recovers daily, so fixture congestion matters. Form is a rolling average of match ratings that nudges confidence. Morale responds to playing time, results, contract status and promises you make.

**Injuries.** Injury risk per minute is higher in matches than in training and rises with fatigue, age and injury proneness. Each injury has a type, a recovery time and a reinjury window.

**Contracts.** A contract has a length, base wage, signing bonus, appearance and goal bonuses, and an optional release clause. Two clauses come from the pyramid: a relegation wage cut (commonly 25-50%) and a promotion raise.

**Transfers.** A player's market value comes from current ability, potential, age, contract years left and tier. AI clubs bid based on squad needs and cap room. Fees can be paid in installments, which spreads the amortization. Selling clubs pay training compensation to the clubs that developed the player.

**Player supply.** Players come from club academies, a college draft-free pool, Tier 4 clubs and an international market priced by region. The 120 squads hold about 3,600 players, about 30 each, and every other player is generated on demand instead of stored in a worldwide database. Each Tier 1 club has a set number of international roster slots, and visa rules limit signings from abroad.

**Scouting.** You see a scouted range, not the true number, for both attributes and potential. Better scouts and more viewing time narrow the range, so a cheap signing is a real gamble.

## Match model

Version one settles matches with a statistical model, not a play-by-play engine. Each team's expected goals come from its attack rating against the opponent's defense plus home advantage, and each score is drawn from a Poisson distribution with that mean:

```latex
\lambda_{home} = \exp(\mu + h + a_{home} - d_{away}) \qquad \lambda_{away} = \exp(\mu + a_{away} - d_{home})
```

**Team ratings.** Attack and defense ratings come from the attributes of the eleven the coach picks, adjusted for fitness, morale and the coach's tactical skill. Every owner decision reaches results through that one traceable chain: wages buy players, players set ratings, ratings set expected goals.

**Scale.** Ratings enter the formula as a = k × (attack − 10) and d = k × (defense − 10), with k starting at 0.04, so one rating point moves expected goals by about 4%. Starting values are μ = 0.20 and h = 0.26, which give about 2.8 goals a match with home teams scoring 1.3 times as many as away teams. k is tuned so that wage rank explains most of finishing rank over long runs.

**Key moments.** After the score is set, the model assigns scorers, assists, cards and injuries by player attributes and minutes played, so each match still produces a box score and a short story.

**Calibration.** The constants μ and h are tuned to the match targets in the calibration section. The model plays about 2,000 league matches a season in well under a second.

**Later.** A possession-based engine is year-two stretch work. Football Manager's match output stays the benchmark for what realistic results look like.

### Team strength

A team is more than the sum of its players: attack and defense ratings are built from the eleven with four mechanics that reward stars, punish weak links, and value players who know each other and fit the coach's system.

**Units combine with a constant-elasticity aggregator.** Each unit (defense, midfield, attack) rolls up its players' role ratings x with weights w:

```latex
R = \left( \sum_i w_i \, x_i^{\rho} \right)^{1/\rho}
```

| Unit | Starting ρ | Effect | Example |
| --- | --- | --- | --- |
| Attack | 4 (strong link) | One excellent player lifts the unit more than his average share | Forwards rated 16, 10, 10 average 12 but combine to 13.0 |
| Defense | −2 (weak link) | The worst player drags the unit down more than his share | A back four of 15, 15, 15, 8 averages 13.25 but combines to 11.75 |
| Midfield | 1 (plain average) | Players add up evenly | A midfield of 14, 12, 10 combines to 12 |

The ρ values are calibration targets. The design tension they create is real: a star forward or a fix for the weakest defender.

**Goalkeeper.** The defense rating blends the back four with the keeper: defense = 0.65 × back-four rating + 0.35 × goalkeeper rating. The keeper carries the largest single weight on the team, and the 0.35 is a calibration target.

**Familiarity.** The engine tracks minutes played together for center-back pairs, the back four, the midfield and the strikers. Each unit gains up to +5% after about 2,000 shared minutes, so selling several starters in one window costs more than their attributes.

**System fit.** Each coach's playing style asks for specific attributes in each role: stamina and work rate up front in a pressing system, passing and composure in midfield in a possession system. A player's contribution is multiplied by his fit with his role, which ties coach hiring and signings together.

**Leadership.** A hidden leadership trait raises the consistency and morale of teammates. A veteran captain on a modest wage can lift a young squad, and losing him costs more than his ratings show.

Every mechanic runs through owner decisions (whom you keep together, which coach you hire, where the wage money goes), and match reports name the cause, such as "defense rated 11.8, held down by the left back."

## World simulation

The other 119 clubs are run by AI owners and AI general managers that follow your rules and face your constraints. The league itself also changes over time through media deals, the economy and new clubs entering at the bottom.

| Owner type | Wealth | Patience | Behavior |
| --- | --- | --- | --- |
| Billionaire | Very high | Low | Spends to the cap, fires coaches fast, funds stadiums |
| Local consortium | Medium | Medium | Balanced budgets, steady stadium plans |
| Fan-owned | Low | High | Never borrows heavily, strong attendance, slow growth |
| Private equity | High | Medium | Targets profit and resale value, sells players at peaks |
| Multi-club group | High | Medium | Uses the club as a player pipeline, barred from two clubs per tier |

**AI general managers.** Each AI club scores its squad by position against its tier and budget, then bids for the best value within cap room. AI coaches pick tactics that suit their squads. AI owners sell clubs, change hands and sometimes go broke, which opens takeover events.

**Media cycle.** The media pool renews every four seasons. The next deal's value moves with ratings, which depend on big-market clubs being in Tier 1, title races and the national economy. A season with the Los Angeles and New York clubs relegated lowers the next deal.

**Regulator.** An independent regulator runs the offseason licensing review. It enforces the squad-cost cap, the debt rule and the stadium standards. Penalties run from fines to transfer embargoes, points deductions and forced relegation.

**Economy.** A national economic index moves sponsorship prices, ticket demand and borrowing costs. Recessions arrive at random intervals, which tests every club's cash cushion at once.

**Competitions.** The U.S. Open Cup runs through the season with every tier entered. Concacaf Champions Cup matches add fixtures and prize money for qualifiers. International windows pull national team players out of squads.

**Growth.** Tier 4 clubs win promotion into Tier 3 if they pass licensing, so new markets enter over time. Clubs that fold leave a gap filled by the next-best Tier 4 applicant.

## Data model

The save file is a SQLite database with one table per entity below, loaded into Python dataclasses at runtime. Ledger entries are append-only, so every dollar a club earns or spends can be traced to a tick and a reason.

| Entity | Key fields | Changes on |
| --- | --- | --- |
| Club | id, name, metro, tier, division, owner\_id, stadium\_id, cash, fan\_base, loyalty | Daily |
| Owner | id, type, wealth, patience, risk\_appetite, confidence | Monthly |
| Stadium | id, capacity, owner (club or public), cost\_basis, debt\_id, lease\_terms, build\_status | Season end, projects |
| Player | id, name, birthdate, nationality, position(s), attributes, current\_ability, potential\_ability, hidden traits, fitness, form, morale, value | Daily |
| Contract | player\_id, club\_id, start, end, wage, bonuses, release\_clause, relegation\_cut, promotion\_raise | Signings |
| Staff | id, role, attributes, club\_id, wage, contract\_end | Hires |
| Competition | id, type (league, playoff, cup, Concacaf), tier, season\_id, rules | Season start |
| Fixture | id, competition\_id, date, home\_id, away\_id, result, attendance | Matchday |
| MatchEvent | fixture\_id, minute, type, player\_id, outcome | Matchday |
| LedgerEntry | club\_id, date, category, amount, memo | Every money event |
| Sponsorship | club\_id, sponsor, start, end, annual\_value, clauses | Deals |
| Loan | club\_id, principal, rate, term, payment, relegation\_clause | Borrowing |
| License | club\_id, season\_id, status, failures, sanctions | Season end |
| Transfer | player\_id, from\_id, to\_id, fee, installments, training\_comp | Windows |
| Partnership | club\_id, unit, player\_ids, minutes\_together, familiarity | Matchday |
| Explanation | subject (club, fixture or ledger line), driver, value, share of change | Every report |

## Realism and calibration

The game is realistic when long simulated runs reproduce real distributions, not when single numbers look right. Each system ships with targets, and a test harness runs 50 simulated seasons and checks every target before a balance change is accepted.

### Economic targets

| Metric | Target | Basis |
| --- | --- | --- |
| Tier 1 average attendance | \~25,000 | MLS averaged 22,063 in 2026; Tier 1 drops the weakest draws |
| Tier 2 average attendance | \~7,500 | USL Championship near 4,800 in 2026, plus former MLS clubs and stakes |
| Tier 1 revenue, all clubs | \~$2.0B | MLS clubs about $2.4B combined, top 20 plus media uplift |
| Tier 1 squad cost | \~$1.0-1.4B | MLS total player pay $724.5M in 2026, at about 30% of revenue |
| Ticket share of Tier 2 revenue | 35-40% | USL clubs with public disclosures near 40% |
| Share of clubs losing money | over half in Tier 1 | More than half of MLS clubs operate at a loss |

### Match targets (approximate, to verify against league data)

| Metric | Target range |
| --- | --- |
| Goals per match | 2.7-3.0 |
| Home win / draw / away win | about 47% / 25% / 28% |
| Red cards per match | 0.1-0.2 |
| Long-run link between squad cost and league finish | strong, wage rank explains most of finishing rank |

### Validation tests

1. **Stability:** across 50 seasons, no tier runs out of clubs, and insolvencies happen but stay rare.
2. **Mobility:** promoted clubs are relegated straight back a meaningful share of the time, and some climb two tiers in a decade.
3. **Concentration:** title wins spread across several clubs per decade, with richer clubs winning more often.
4. **Fairness:** your club and AI clubs, given the same squad and finances, get the same results distribution.
5. **Sensitivity:** cutting the media pool from $600M to $400M pushes Tier 2 clubs toward losses, as the Sheet predicts.

## Build roadmap

Version one is an owner game built in three phases, about a year of work at 6 to 8 hours a week with AI coding tools. Each phase ends with something playable, and a fourth phase holds the stretch work for year two.

**Stack.** Python with dataclasses for the simulation, NumPy for the match engine's probability draws, pandas for analysis, SQLite for saves, and Streamlit for the first interface. The tick loop can reuse the structure of the economy simulator.

**Before Phase A.** Mock the four tiers in Football Manager's pre-game editor and simulate a few seasons. It's a free check on league sizes, promotion and relegation flow, and the calendar before any code exists.

**Phase A ratings.** Players don't exist until Phase B, so Phase A rates each club from its squad spending: rating = 10 + 4 × ln(squad cost ÷ tier median), capped between 5 and 15, used for both attack and defense. A club spending twice its tier's median rates 12.8; half the median rates 7.2. Phase B replaces this with team strength.

&#91;embedded content: version one roadmap · 3 phases + year-two stretch\]

Each phase ends at a gate: the build moves on only when the phase's test passes.

**Phase A specification:** Phase A spec

**Business levers first.** Every business lever ships in Phase B. To make that possible, Phase B builds a simple stadium project model and an owner model for your club, and Phase C extends both to the 119 AI clubs.

**Working with AI tools.** AI speeds up writing code two to five times but not design, balance tuning or judging fun, so the habits below protect the build.

1. **One module, one written spec.** Each section of this doc becomes a prompt for one module, never "build the game."
2. **Invariant tests.** Every ledger dollar matches the change in cash, league points add up, and exactly the right number of clubs move between tiers.
3. **Commit after every working step,** so a bad change rolls back in one command.
4. **Read every line before accepting it,** because tuning needs code you understand.

## Decisions and open questions

| Question | Decision |
| --- | --- |
| Club names and brands | Fictional clubs only, placed in real U.S. markets |
| Canada | Out of scope |
| Women's game | Out of scope |
| Tactics control | The coach sets tactics |
| Coach mode | Year two |
| Match model | Statistical Poisson model in version one; possession engine in year two |
| Start state | Any start year, with money scaled to that year |
| Realism | An alternate history calibrated to real benchmarks, not a prediction |
| Owner's week | Business levers on a fan base model fill the week; all 15 business levers and 13 operations decisions ship in Phase B, with a simple stadium and owner model for your club; AI clubs gain them in Phase C |

- [ ] **Difficulty settings:** which rules players can loosen (parachute, caps, owner patience) without breaking realism.

## Sources

- [MLS 2026 regular season attendance](https://www.mlssoccer.com/news/historic-attendance-surging-viewership-and-record-digital-engagement-highlight-2026-regular-season)
- [USL Championship attendance trend, 2026](https://www.backheeled.com/usl-attendance-tickets-falling-problem-how-clubs-reverse-trend-pro-rel/)
- [MLS 2026 player compensation](https://www.tsn.ca/soccer/mls/article/mls-newcomers-lewandowski-griezmann-embolo-join-messi-son-among-top-paid-players/)
- [Sportico MLS club valuations, 2026](https://www.mlssoccer.com/news/sportico-mls-team-values-continue-to-climb)
- [Garber on MLS club losses](https://frontofficesports.com/?p=170421)
- [Deloitte Annual Review of Football Finance 2026](https://www.deloitte.com/uk/en/about/press-room/european-football-revenues-surpass-40bn-for-the-first-time.html)
- [MLS-Apple revised media deal](https://jang.com.pk/en/52596-mls-apple-announce-major-changes-to-streaming-agreement-news)
- [Etihad Park cost](https://www.cbsnews.com/newyork/news/etihad-park-nycfc-queens-stadium-name)
- [Centreville Bank Stadium cost](https://www.nbcboston.com/news/local/new-england-revolution-rifc-stadiums/3845829/?amp=1)
