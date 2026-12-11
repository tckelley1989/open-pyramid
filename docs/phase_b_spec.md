# Phase B specification: the owner's game

Phase B turns the Phase A world into a game. You own one club; the clock stops for your decisions; you save and come back. Phase B builds in waves B0, BM and B1 to B4, each ending with something you can play. This file details B0 and BM and outlines B1 to B4; each wave gets its full section before it is built.

Phase A stays the foundation. Its invariants still hold. BM replaces Phase A's budget formula and transfer window for all 120 clubs, after playtesting showed the Phase A money chain ran backwards; otherwise the other 119 clubs keep their Phase A behavior until Phase C gives them the levers too.

## Waves

| Wave | What you get | Hours |
|---|---|---|
| B0 | Decision points in the clock, saves, the Streamlit interface, two first decisions (season budget, travel policy) | 25-35 |
| BM | The market rebuilt: owners with types, wealth and goals; budget = revenue − costs − owner take; clubs compete and players choose; locked wages; a head coach owners can fire | |
| B1 | Fan base and changing culture; ticket prices, season tickets, marketing, per-trip travel | 40-50 |
| B2 | Sponsor offers and sponsor fit, merchandise, concessions, premium seating, stadium events, community programs, supporters' section | 45-55 |
| B3 | The 13 operations decisions, with the player detail they act on: injuries, fitness, coach and system fit, familiarity | 55-70 |
| B4 | Stadium projects, city relations, ownership capital, local media rights | 25-35 |
| | **Total** | **190-245** |

**The B gate** (after B4): a full season played through the interface with every lever in use, the decisions visibly moving the fan base, the books and the table, all Phase A invariants and the Phase B invariants passing, and a written note on which decisions felt like real choices and which felt like chores.

## B0: decision points, saves and the interface

B0 adds no new economics. It makes the Phase A simulation pausable, savable and playable, and proves the plumbing with two decisions the model already supports.

### The game object

```python
@dataclass
class Game:
    world: World
    ledger: list[Entry]          # this season's entries; earlier seasons kept as summaries
    rng: Generator
    club_id: str                 # your club
    day: date                    # the next day to run
    season: SeasonState          # fixtures left, gate table, tables so far, results
    decisions: dict[str, Any]    # your standing choices, by decision id
    pending: list[DecisionPoint] # decisions waiting for you
    history: list[SeasonSummary]

def new_game(data_dir: Path, seed: int, start_year: int, club_id: str) -> Game: ...
def advance(game: Game, until: str = "decision") -> list[Event]: ...   # "decision", "day", "week", "month", "season"
def decide(game: Game, decision_id: str, choice: dict) -> None: ...    # validates, stores, clears the point
def save_game(game: Game, path: Path, label: str) -> int: ...
def load_game(path: Path, save_id: int) -> Game: ...
```

`advance` runs whole days until it reaches its target or a new decision point, then returns the events in between (results, signings, sponsor news later) for the interface to show. It never stops partway through a day.

### Refactoring the clock

`sim.run_season` becomes a thin loop over a new `step_day(game)`, which runs exactly the Phase A day: monthly income, weekly costs, matches, gates, trips, owner cover, playoffs, settlement. On the last day of the season `step_day` runs the rollover and starts the next season's state. The day's events run in the same order as Phase A.

**Equivalence rule.** With every decision left at its default, a `Game` must produce exactly the seasons `run_season` produces for the same seed: the same result hashes (invariant 14). This is the regression net for all of Phase B: any change that moves a default-decision season must be deliberate and documented.

**Implementation decisions (step B0.1).**
- **Game now, levers later.** `game.py` defines `Game` with every field above; `club_id` is `str | None` so `run_season` can drive a world with no owned club. `decisions`, `pending` and `history` start empty and are typed in B0.2 and B0.3. `season_game(world, ledger, rng, club_id=None)` makes a `Game` at the first day of the world's season; `new_game` comes in B0.2.
- **step_day.** `step_day(game) -> SeasonResult | None` runs one day and moves `game.day` on. It returns the finished season's result on the last day, after the rollover, and `None` otherwise.
- **Starting a season.** The last day runs the rollover and leaves a `SeasonState` for the new year that is not yet started. The first `step_day` of a season builds the schedule, the gate table and the media deposit before July 1's events, so the rng sequence is exactly Phase A's and `run_season` stays a thin loop.
- **SeasonState.** Holds the fixtures left by date, the gate table, the `SeasonResult` being filled (tables, playoffs, movement, fixtures played), where the season's entries start in the ledger, and its last, playoff and settlement days.
- **Invariant 14.** `tests/data/phase_a_hashes.json` holds the Phase A hashes for seeds 1, 2 and 3 over five seasons from 2030, recorded before the clock moved. `tests/make_golden_hashes.py` rewrites it, only after a deliberate, documented change to default-decision seasons. Rewritten once so far: the grassroots fund timing fix (phase_a_spec, Module 7 settlement).

### Decision points

```python
@dataclass(frozen=True)
class DecisionPoint:
    decision_id: str        # "season_budget", "travel_policy", ...
    due: date               # the clock will not pass this day until you decide
    context: dict           # what the interface shows: options, current values, forecasts

@dataclass(frozen=True)
class DecisionType:
    decision_id: str
    cadence: str            # "season_start", "window", "monthly", "weekly", "per_match", "event"
    default: Callable[[Game], dict]          # what an AI owner (and a skipped decision) does
    validate: Callable[[Game, dict], None]   # raises ValueError with a plain message
    apply: Callable[[Game, dict], None]      # changes state only through world fields and post()
```

Decisions live in a registry, `pyramid/decisions.py`, so each later wave adds entries without touching the clock. A decision can be **standing**: you set it once ("bus under 400 miles"), it applies every time until you change it, and it raises no point. The interface offers an "Auto" choice for every decision, which uses the default.

### The two B0 decisions

| Decision | Cadence | Choice | Mechanic (already in Phase A) |
|---|---|---|---|
| Season budget | June 15, before the window | Owner ambition, 0 to 1, shown as the squad budget it buys and the owner money it is likely to need | Replaces your club's drawn `ambition`; squad budget and wages follow at the July 1 window |
| Travel policy | Standing; editable any time | Bus up to N miles, else commercial or charter; hotel class; night before beyond M miles | Replaces your club's tier default plan in `away_trip` and `away_penalty`; costs, fatigue and morale follow |

The interface shows each choice's forecast before you confirm: the squad budget, owner money needed at last season's revenue, and the travel bill and average fatigue penalty over this season's away schedule.

**Implementation decisions (step B0.2).**
*Superseded in BM.1: the season budget now takes the owner figure in dollars and `Club.ambition` is gone (see BM implementation decisions).*
- **Where choices live.** Your travel policy is `Club.travel_policy` (`finance.TravelPolicy`: bus_max_miles, far_mode, hotel, day_before_miles), `None` meaning the tier default. `finance.plan_for(miles, club, world)` gives the plan, and both `away_trip` and `match.away_penalty` use it. The season budget sets `Club.ambition`.
- **Auto.** `decide(game, id, {"auto": true})` applies the decision's default. Season budget on Auto keeps the club's current ambition (the drawn one, unless you changed it). Travel on Auto is no policy, so it follows the tier default through promotion and relegation. `new_game` sets every standing decision to Auto. With everything on Auto a game matches the Phase A hashes (invariant 14, for clubs in each tier).
- **Registry.** `DecisionType` adds three fields to the spec's: `forecast(game, choice)` for the interface, `point(game)` to raise a point before `game.day` runs, and `standing`. Travel policy is standing (cadence `"standing"`), raises no point and can be decided any time; other decisions need a pending point.
- **Season budget point.** Raised before June 2 runs, the day after settlement, so the forecast uses next season's tier; due June 15 (`[decisions].season_budget_due`). The clock does not run a due day while its point is pending. No point is raised for a club in the Tier 4 pool. The forecast gives the squad budget the ambition buys and the owner money likely needed: max(0, squad budget + fixed costs (`finance.annual_fixed_costs_cents`) + the travel forecast under the current policy − `world.expected_revenue_cents(club)` − max(cash, 0)). It is an estimate at the club's current standing: when the point is raised, after movement, that is next season's tier, but market share, standing and the squad's real wages can still change before July 1. (Playtest fix: it used to read this season's ledger, which is empty on July 1 and in the old tier after a move.)
- **Travel forecast.** The bill and average fatigue penalty for one away game at every other club in your league, under the policy.
- **advance.** `"day"` runs one day, `"week"` seven, `"month"` to the 1st of next month, `"season"` through the rollover, `"decision"` until a point is raised or one blocks. Every unit stops when a point is raised. `Event(day, kind, text, data)` covers your club's results (league and playoffs), its movement, players joining and leaving it in the window, decisions raised, and the season end (with the `SeasonResult`).

### Saves

One SQLite file holds many saves. Table `saves`: save_id, label, created (local time), seed, club_id, season_year, day, and a blob of the pickled `Game` (the `numpy` generator state included). Table `seasons`: one summary row per finished season for the history screens. Auto-save at every season end; manual saves any time the clock is stopped.

**Round-trip rule.** Saving, loading and continuing gives exactly the result an unbroken game gives (invariant 15).

**Implementation decisions (step B0.3).**
- **Season end in a Game.** When `advance` finishes a season it appends a `SeasonSummary` of your club to `game.history` and drops the finished season's ledger entries. The rollover window's entries are kept, since they are dated in the new season. The summary holds the finish, final row, title, movement, money by ledger category, revenue, owner money, profit, end cash (on the season's last day, before the rollover window, so start cash + profit + owner money = end cash), every final table, both playoff brackets and the movement lists, which the History, League and Finances screens need. `run_season` keeps the whole ledger, as in Phase A, and the season hashes do not change (invariant 14).
- **Seed.** `Game.seed` records the seed `new_game` used, for the `saves` table.
- **Saves.** `pyramid/saves.py` adds `save_game`, `load_game`, `autosave` (label "Auto: end of season Y"), `list_saves` (newest first) and `season_rows`. `seasons` rows are stored per save (key: save_id, season_year), one per entry in `game.history`. A missing file raises `FileNotFoundError`, a missing save `KeyError`. A save is a pickle, so load only files you made. A mid-season save is about 1 MB and takes a few hundredths of a second each way.
- **Auto-save.** `advance` has no save path, so the interface calls `autosave` whenever `advance` returns a season end.
- **Invariant 15.** Seed 2 with a Tier 1 club: saves made on November 1 and at the waiting budget point, each loaded and continued on Auto, give the same two season hashes as the unbroken game, which are the Phase A hashes.

**Implementation decisions (hosted play, after B0.4).**
- **Two modes.** With no save key the app plays locally as above: one SQLite file, auto-save at every season end. With a save key (Streamlit secret `save_key`, or `$OPEN_PYRAMID_SAVE_KEY`, at least `[app].min_save_key_chars` characters) it runs hosted: each visitor's `Game` lives only in their browser session, the shared SQLite file is never read or written, and season end tells the player to download a save.
- **Signed save files.** `pack_game(game, key)` writes `OPSAVE1` + an HMAC-SHA256 tag + the zlib-compressed pickle; `unpack_game(data, key)` checks the tag with `hmac.compare_digest` before unpickling and raises `ValueError` for a foreign key, an edited file or a non-save. A visitor can only load a file this server signed, so a hand-made pickle never reaches `pickle.loads`. Uploads over `[app].max_upload_mb` are refused. Changing the key retires every save made with the old one.
- **Deploy.** `requirements.txt` lists numpy, pandas and streamlit for Streamlit Community Cloud, which reads it before `pyproject.toml`. Use Python 3.12.

### The Streamlit interface

`app.py` at the repository root; `streamlit run app.py` opens it in the browser on your computer. The `Game` lives in `st.session_state`.

| Screen | Shows | Does |
|---|---|---|
| Home | Date, next fixture, last result, cash, squad budget, table position, pending decisions | Advance: to next decision, a week, a month, end of season |
| Decisions | Each pending point with its context and forecast; standing decisions | Choose, or Auto; confirm |
| League | Every table, the title and promotion playoffs, movement | Click a club to view it |
| Club | Identity, squad (XI marked), ratings, edge, budget, morale | |
| Finances | This season by ledger category; revenue, costs, owner money; last five seasons | |
| History | Seasons played, finishes, titles, the club's tier path | |
| Sidebar | New game (seed, start year, club picker), save, load | |

Advancing to the season end takes about 1.5 seconds a season on a laptop, so every screen updates without a progress bar except a multi-season run.

**Implementation decisions (step B0.4).**
- **Layout.** A sidebar (your club and date; New game, Save, Load) and a row of screen buttons: Home, Decisions, League, Club, Finances, History. Actions run as callbacks, before the page is drawn, so every screen shows the state after the action.
- **New game.** The club picker builds the world for the chosen seed and start year (cached per seed and year) and lists every league club by name; Start then calls `new_game`. The Tier 4 pool is not offered.
- **Home.** Date, cash, squad budget, table position (this season's running table, else last season's finish), next fixture, last result, pending decisions (marked when the clock is waiting), the four advance buttons, a "Seasons on Auto" run (up to `[app].max_auto_seasons`; every point decided on Auto, auto-saved at each season end), and the latest `[app].recent_events` events.
- **Decisions.** The season budget is a slider over the ambition range, with the squad budget and owner money it implies updating live; Confirm or Auto. Travel policy is a standing form (Auto, or bus limit, far mode, hotel, night-before limit) with the league away bill and average fatigue penalty for those settings. A later decision without its own form shows its context and an Auto button.
- **League.** This season's running tables (gate table order), then last season's final tables, both playoff brackets and the movement, from `game.history`. Clicking a table row opens that club.
- **Club.** Any club: identity, market, tier, attack, defense, edge, morale, cash, squad budget and ambition, and the squad with the best XI starred.
- **Finances.** This season so far by ledger category, with revenue, costs and owner money; then the last `[app].finance_seasons` seasons.
- **History.** Seasons, titles, best Tier 1 finish, a row per season, and the tier path.
- **Saves.** The file is `[app].save_file` (`saves/`, not committed), or `$OPEN_PYRAMID_SAVE_FILE` if set; the tests use that to write to a temporary folder. The season-end auto-save happens after any advance that ends a season.
- **Tests.** `tests/test_app.py` drives the app headless with streamlit's `AppTest`: new game, every screen, advancing, both decisions, save and load, auto-save. `streamlit` is in the `dev` extra so CI runs them; without it they are skipped.

### Files

| File | Change |
|---|---|
| `pyramid/game.py` | New: `Game`, `SeasonState`, `step_day`, `advance`, `decide`, `new_game` |
| `pyramid/decisions.py` | New: the registry and the two B0 decisions |
| `pyramid/saves.py` | New: SQLite save and load |
| `pyramid/sim.py` | `run_season` rebuilt on `step_day`; results unchanged |
| `pyramid/finance.py`, `match.py` | Read your club's travel policy where a club has one |
| `app.py` | New: the Streamlit interface |
| `pyproject.toml` | `streamlit` as an optional `app` dependency |

### B0 invariants

| # | Invariant | How to check |
|---|---|---|
| 14 | Defaults change nothing | A `Game` with every decision on Auto gives the same season hashes as `run_season`, for three seeds over five seasons |
| 15 | Saves round-trip | Save mid-season, load, continue: the same hashes as an unbroken game |
| 16 | Decisions stay inside the rules | Every decision's `validate` rejects out-of-range choices; no decision posts money except through `post` |

### B0 build order

| Step | Work | Hours |
|---|---|---|
| B0.1 | `step_day` and `SeasonState`; `run_season` rebuilt on it; invariant 14 (done) | 8-10 |
| B0.2 | `Game`, `advance`, decision registry, the two decisions, invariant 16 (done) | 6-8 |
| B0.3 | Saves, invariant 15 (done) | 3-5 |
| B0.4 | Streamlit screens (done) | 8-12 |

## BM: the market (before B1)

Playtesting showed the Phase A money chain runs partly backwards: the squad budget ignores costs and owner profit, and after the window every club's wages are scaled up until the wage bill equals the budget, so money raises pay instead of buying players. BM rebuilds the chain the right way round, for every club:

**revenue − costs − owner's take (or + owner's investment) = squad budget → clubs compete for players → players choose → wages are what they accept, and unspent budget stays as cash.**

BM also gives owners goals and a head coach they can fire, because the owner's goals and the fans' expectations decide both who stays on the roster and who coaches it. BM changes results for all 120 clubs, so it ends with a full recalibration. Phase A's spec stays as the record of what was built; where BM replaces a Phase A rule it says so, and the Phase A section gets a one-line pointer.

### Owners

Each club has an owner with a type, wealth, patience and a stance. Types come from the design doc (World simulation); the multi-club group waits for Phase C.

| Type | Share of clubs | Wealth, $M (lognormal median, sd of ln) | Patience | Stance each June |
|---|---|---|---|---|
| Billionaire | 0.15 | 2,000, 0.8 | 0.3 | Invests what the season objective needs, capped (Ruling 4) |
| Local consortium | 0.40 | 150, 0.6 | 0.6 | Targets break-even: owner figure = 0, plus cover |
| Fan-owned | 0.20 | 20, 0.5 | 0.9 | Targets a small surplus: takes nothing, invests nothing, budget = revenue − costs − `fan_surplus` × revenue |
| Private equity | 0.25 | 400, 0.6 | 0.5 | Takes `pe_take` × expected revenue as profit; sells players at their peak |

Shares and wealth are drawn per tier from `[owners]` (Tier 1 skews billionaire, Tier 3 skews fan-owned and consortium). `ambition` is retired; the drawn ambition no longer exists.

**The owner figure.** One dollar amount a season: positive puts owner money into the club, negative takes profit out. It posts on July 1 as `OWNER_EQUITY` (in) or the new `OWNER_DIVIDEND` (out), and changes the owner's wealth by the same amount. A dividend can't exceed the club's cash. Your club's figure is the season budget decision, which now takes dollars instead of ambition.

**Owner cover stays automatic** (decision of December 7): when cash goes below zero the owner covers it, the cover reduces wealth, and the interface shows the owner's wealth and every cover as it happens. Wealth can go negative and is shown; insolvency and loans wait for B4.

### Squad budget

> squad budget = expected revenue − expected fixed costs − expected travel + owner figure

- Expected revenue is Phase A's `expected_revenue_cents` until B1 replaces it with fan-driven revenue; the chain doesn't change.
- Expected travel is the travel forecast under the club's policy.
- **Floor:** the budget is at least `squad_size` × the tier's minimum wage. If the floor binds, the gap shows up as owner cover during the season.
- **The budget is a ceiling on wage commitments, not a target.** At the end of the window, the sum of wages for next season's squad is at most the budget. Unspent budget stays as cash. The Phase A wage-settle step (window step 8) is removed.

Worked example. A Tier 3 club expects $1.45M revenue, $1.38M fixed costs and $0.29M travel, and its fan-owned owner targets a 2% surplus ($0.03M): budget = 1.45 − 1.38 − 0.29 − 0.03 = −$0.25M, so the floor applies (25 × $20,000 = $0.50M) and the owner covers about $0.25M over the season. Today the same club gets 0.25 × revenue on top of its costs and the owner covers more than double that. Whether small Tier 3 clubs should run at a loss at all is a calibration question: fixed costs may need to scale with revenue.

### Players: home and preferences

New `Player` fields:

```python
home_metro: str | None    # domestic players: drawn by metro population; imports: None (abroad)
pref: Preferences         # drawn once per player, sums to 1

@dataclass(frozen=True)
class Preferences:
    money: float          # weight on wage
    time: float           # weight on playing time
    market: float         # weight on market size and tier
    home: float           # weight on being near home
```

Weights are drawn from a Dirichlet with `[market_pref].dirichlet` (default 4, 3, 2, 1: money first, home last), so some players chase money and some stay near home.

### Offers and choice (replaces window steps 4, 4b, 5, 6 and 8)

Every July 1 the window runs as a deferred-acceptance market, which always ends and gives the same result for the same seed.

**Who is available.** Free agents (expired contracts, youth intake, released players, unsigned imports) and any contracted player whose club accepts a sale (see Keeping, selling and releasing). Players under contract are not available otherwise.

**What a club offers.** Each club ranks the available players it could use: a player it could afford who would start, or who would beat its weakest player at a position it must fill. For each it offers a wage and a role:

- **Role** = where the player would rank at his position in that squad: starter (in the best XI), rotation (next one per position), or bench. Playing time: starter 1.0, rotation 0.5, bench 0.15 (`[market].time_by_role`).
- **Wage** starts at the player's reference wage, the Phase A asking wage (world wage ÷ `home_preference` for home-grown players, × `import_premium` for imports, never below the tier minimum), and rises by `raise_step` (10%) each round the club is outbid, up to its limit.
- **Limit** = remaining budget − the minimum wage for every other open slot, and never above `max_wage_share` × the budget for one player. `max_wage_share` stays at 0.15 and now binds on the wage actually agreed.
- **Fee** for a contracted player = `transfer_fee_multiple` × the offered wage, paid to the selling club; fees count against `transfer_budget_share` × budget, as in Phase A.

**How a player chooses.** He scores each offer, plus staying where he is if he is under contract, plus any offer from abroad:

> U = money × ln(wage ÷ reference wage) + time × playing time + market × market score + home × home score

- Market score = ln(metro population ÷ `metro_ref`) ÷ `metro_scale` + `tier_bonus[tier]`.
- Home score = exp(−miles from home ÷ `home_miles`); 0 abroad; for imports, a flat `import_home`.
- An offer from abroad is the Phase A world offer: world wage, playing time 0.5, market score `abroad_market`, home score 0. This replaces the foreign drain: a player leaves when abroad scores highest, and his club books the Phase A sale fee.

**Rounds.** Clubs make offers in order of budget (highest first, ties by club_id). Each player holds the best offer so far and rejects the rest. Rejected clubs raise their offer, if their limit allows, or move to their next target. The market ends when a round makes no new offer, or after `max_rounds`. Players then sign the offers they hold; contracts run 1 to 4 years by age (`contract_years`).

**Fill.** Clubs with open slots sign the best remaining free agents willing to take their minimum wage, as in Phase A step 7. Every club ends with 25.

**Wages are locked.** A player's wage is the offer he accepted, until his contract ends or he moves. Nothing rescales it.

### Keeping, selling and releasing

Before offers open, each club's general manager reviews its contracted players against the owner's stance:

- **Sell** when a bid's fee is at least `sell_fee_floor` × the player's remaining contract wages and the player's value to the club (ability above his replacement at the club's next-best option) is below the fee's worth. Private equity owners lower `sell_fee_floor` for players at or past `peak_age`.
- **Release** when the club is over budget for next season: lowest ability per dollar first, until it fits. A release costs `release_buyout` × his remaining contract wages, posted as `TRANSFER`.
- **Keep** everyone else. Contracts now hold: a player under contract leaves only by sale, release or retirement.

For your club, the general manager follows the same rules under your owner figure and objective. You can't pick players by hand yet (that is B3's coach and squad work); the interface shows every sale, release and signing with its fee and wage.

### Owner goals, fan expectations and the head coach

**Objective.** Each June every owner sets the next season's objective from its type and the fans' expectation. Fan expectation = the finish implied by the club's budget rank in its league. Objectives: promotion, top half, survival, or a profit target (private equity). Your club's objective is your decision each June (see Rulings); on Auto it follows the fan expectation.

**Head coach.** A new minimal entity: `quality` drawn from N(0, `coach_sd`), a contract of 2 to 3 years and a wage. Club edge keeps its AR(1) form but now reverts to the coach's quality instead of 0, so a good coach is a lasting edge and a firing resets it. B3 adds the coach's system and tactics on top.

**Owner confidence.** Between 0 and 1, starting at 0.7. It moves each month by `confidence_step` × (points per game − expected points per game) and at season end by `objective_met` or `objective_missed`. Patience scales the moves. When it falls below `fire_threshold`, an AI owner fires the coach: the buyout (remaining contract wages) posts as `STAFF`, and a new coach is drawn. Confidence resets to 0.6 after a firing.

**Your club.** Firing the coach is a decision you can take at any time (cadence "event"); the game raises a point suggesting it when confidence falls below the threshold. On Auto, the AI rule fires.

### Config

New and changed sections (values are starting points for calibration):

```toml
[owners]
types = ["billionaire", "consortium", "fan_owned", "private_equity"]
type_shares = [[0.30, 0.40, 0.05, 0.25], [0.15, 0.40, 0.20, 0.25], [0.05, 0.40, 0.40, 0.15]]  # by tier
wealth_median_musd = [2000, 150, 20, 400]
wealth_sd_ln = [0.8, 0.6, 0.5, 0.6]
patience = [0.3, 0.6, 0.9, 0.5]
annual_share = 0.01          # billionaire: most it puts in per season, share of wealth (replaces invest_share 0.02)
chest_median = 0.05          # billionaire: war chest as a share of wealth, lognormal median
chest_sd_ln = 0.6
chest_range = [0.02, 0.15]
revenue_cap = 1.5            # billionaire: most it puts in per season, x expected revenue
target_margin = 0.05         # billionaire: aims this far above the objective's target budget
fan_surplus = 0.02           # fan-owned: surplus target, share of revenue
pe_take = 0.08               # private equity: profit taken, share of expected revenue

[market]
time_by_role = { starter = 1.0, rotation = 0.5, bench = 0.15 }
raise_step = 0.10
max_rounds = 50              # raised from 30 in BM.4: sales add vacancy chains
metro_ref = 1_000_000
metro_scale = 3.0
tier_bonus = [0.6, 0.3, 0.0]
home_miles = 300
import_home = 0.2
abroad_market = 0.8
sell_fee_floor = 1.0
pe_sell_fee_floor = 0.6
release_buyout = 0.5

[market_pref]
dirichlet = [4.0, 3.0, 2.0, 1.0]   # money, time, market, home

[coach]
coach_sd = 3.0               # ability points; replaces [edge] sd as the long-run spread
wage_usd = [1_500_000, 400_000, 120_000]
contract_years = [2, 3]
start_confidence = 0.7
after_firing_confidence = 0.6
confidence_step = 0.05
objective_met = 0.15
objective_missed = -0.25
fire_threshold = 0.3

[gm]
gm_sd = 1.0
plan_weight = { starter = 1.0, rotation = 0.45, bench = 0.2 }
overbid = 0.10
star_bias_max = 0.6
new_owner_gm_change = 0.7
overspend_tol = { billionaire = 0.20, consortium = 0.05, fan_owned = 0.0, private_equity = 0.0 }

[owner_sales]
sale_prob_empty = 0.25
sale_prob_frustrated = 0.15
sale_prob_base = 0.03
frustrated_misses = 2
```

Removed: `[owners] ambition_beta`, `overspend_share`; `tiers.csv squad_pct` (the budget no longer takes a share of revenue). `[transfers]` keeps the world wage, fees, import slots and caps; `drain_min_ability` and `home_preference` remain only inside the reference wage and the abroad offer.

### Invariants

| # | Invariant | Test |
|---|---|---|
| 17 | Budget is a ceiling | At the end of every window, each club's wage bill for the new season ≤ its squad budget, or = the floor |
| 18 | Wages are what was agreed | No player's wage changes except when he signs a new contract |
| 19 | Contracts hold | A contracted player leaves only by sale (fee posted), release (buyout posted) or retirement |
| 20 | Owner money is traced | Owner wealth change = −(owner equity in) + (dividends out) for every owner, every season, to the cent; a billionaire's war chest falls by exactly his investments and the cover it paid, never below 0, and he invests nothing once it is empty |
| 21 | The market is deterministic and ends | Same seed, same signings; the round count never reaches `max_rounds` in the calibration runs |

Invariants 1 to 16 still hold. Invariant 14's hashes are regenerated once, because `run_season` itself changes.

### Calibration targets

The Phase A targets stay, with two changed and five added:

| Check | Target | Note |
|---|---|---|
| Tier 1 spending vs finish (Spearman) | 0.60 to 0.80 | kept |
| Tier 2 squad spending / revenue | 70% to 100% | was 80 to 100; unspent budget now allowed |
| Largest single wage, share of wage bill, 95th percentile club | at most 25% | new: the $35M goalkeeper check |
| Players changing club each window, share of domestic players | 20% to 35% | new: was 40 to 90% churn in playtests |
| Coaches fired per season, share of clubs | 15% to 30% | new: roughly English Football League and MLS rates |
| Clubs whose owner takes a dividend, per season | 10% to 25% | new (Ruling 7) |
| Clubs changing owner, per season | 5% to 10% | new (Ruling 5) |
| Tier 1 top-quarter budgets finishing in the bottom half, per season | 0.5 to 1.5 | new (Ruling 6) |
| General manager skill vs points, controlling for budget (partial Spearman) | at least 0.2 | new (Ruling 6) |
| Ambition-0-style strippers out-earn Auto | not a target here | B1's fan base must close it; bots report it each run |

### BM decisions

- **Season budget** now takes the owner figure in dollars (positive invest, negative take); the forecast shows the budget it buys and the owner money the season is likely to need, as fixed in PR #14.
- **Season objective**: window cadence, due with the season budget; promotion, top half, survival or a profit target; Auto follows the fan expectation.
- **Fire the coach**: event cadence, any day; Auto follows the AI owner's rule.

### Interface

Club screen: owner type, wealth and confidence; coach and his quality band; each player's wage, contract and role. A Window screen lists every signing, sale, release and departure abroad, with fee, wage and the player's top reason (money, playing time, market or home). Players get generated names (from `data/names.toml`, the same blocklist rules).

### BM build order

| Step | Work |
|---|---|
| BM.1 | Owners: types, wealth, the owner figure, dividends, the new budget formula, the budget decision in dollars; fixed costs at elasticity 1.0 and the new Tier 2 and 3 levels; invariant 20 (done) |
| BM.2 | Players: home metro, preferences, names (done) |
| BM.3 | The market: offers, choice, rounds, fill, locked wages; the abroad offer replaces the drain; invariants 17, 18, 21 (done) |
| BM.3b | General manager quality: budget plan, price per player, star bias, scouting by skill, overspending by owner type (Ruling 6) (done) |
| BM.4 | Keeping, selling and releasing; invariant 19 (done) |
| BM.5 | Owner goals, fan expectation, the head coach, confidence and firing; the season objective and fire-coach decisions; simple club sales (Ruling 5) (done) |
| BM.6 | Interface (Club and Window screens), playtest CLI, regenerated hashes, full recalibration, a bots run and a playtest round (6a determinism, Ruling 8 and the interface, and 6b calibration, done; playtest round 3 done, playtest/findings_round3.md) |
| BM.7a | Bug fixes from playtest round 3 |
| BM.7b | Rulings 10 to 12: your investment caps, contract renewals, real fees, sell before release; recalibration |

### BM implementation decisions

**Step BM.1 (owners, the owner figure, the budget formula).**
- **Owner.** `pyramid/owners.py`: `Owner(owner_type, wealth_cents, patience, figure_cents, chosen_cents)` on `Club.owner`. Drawn in `load_world` in club_id order, where ambition used to be: a type with `rng.choice` on the tier's `type_shares` row (Tier 4 pool clubs use the Tier 3 row), then wealth = median × exp(sd × N(0, 1)), in integer cents. Patience comes from the type (used from BM.5).
- **Stance figures (AI owners and Auto).** Billionaire: `invest_share` × max(wealth, 0) (replaced in BM.1b, below). Consortium: 0. Fan-owned: 0, with `fan_surplus` × expected revenue held back from the squad budget (kept as cash, not paid out). Private equity: −`pe_take` × expected revenue, at most the club's cash. Pool clubs: 0.
- **When.** `season.roll_over` sets next season's figures after the new year and market shares and before the window, so the window's budgets include them; your decided figure (`chosen_cents`) is used instead of the stance and then cleared. The figures post on the season's first day (July 1), after the media deposit: `OWNER_EQUITY` if positive, `OWNER_DIVIDEND` (new category) if negative, with the dividend capped again at the club's cash. World creation sets the stance figures uncapped for the off-screen history windows, where nothing posts and wealth doesn't move, then sets season 1's figures, capped at opening cash.
- **Wealth.** `finance.post` moves the club owner's wealth by −cents whenever it posts `OWNER_EQUITY` or `OWNER_DIVIDEND`, so the July 1 figure and automatic cover (still `OWNER_EQUITY`, memo "owner cover") are traced in one place. Wealth can go negative. Reports count owner money as equity in less dividends out, and leave both out of profit and costs.
- **Squad budget.** `world.squad_budget_cents` = expected revenue − fixed costs (`finance.annual_fixed_costs_cents`) − league away travel under the club's plan (`finance.expected_travel_cents`: one trip to every other club in its league) + the owner figure (− the fan-owned surplus), at least `squad_size` × the tier's minimum wage. The Phase A window, including the wage-settle step, is unchanged until BM.3, so wage bills still equal the budget.
- **Fixed costs.** `cost_elasticity` 1.0 in every tier. Tier 2 refs: ops $1.65M, academy $0.45M, stadium $0.60M, admin $1.65M; Tier 3: $0.46M, $0.14M, $0.21M, $0.42M, each the old level scaled so the four sum to 40% of the tier reference revenue (Tier 2 $4.35M, Tier 3 $1.23M). Tier 1 is unchanged, at 34% of its reference revenue by `tier_reference_revenue_cents` (the ruling's 29% must come from a different revenue measure). Check from ruling 2: on seed 42 the lowest-revenue Tier 3 club ($1.58M) clears its floor squad, fixed costs and travel by $0.35M.
- **Season budget decision.** Choice `{"owner_figure_usd": x}`, or `{}` for the owner type's stance, which is what Auto applies, so an all-Auto game still equals `run_season` (invariant 14). Validate: a finite number from −(club cash) to +(owner wealth), both at zero if negative. The point's context shows the owner's type and wealth, its stance figure, the range and forecasts at the stance and both ends. The forecast's owner money likely needed = max(figure, 0) + max(0, squad budget + fixed costs + travel under the current policy − expected revenue − max(cash + figure, 0)): the investment plus any cover on top. Cover only appears when the floor squad costs more than the club earns.
- **Retired.** `Club.ambition`, `[owners] ambition_beta` and `overspend_share`, `[decisions] ambition_range`, `tiers.csv squad_pct`. `world.sqlite` stores owner type, wealth and figure instead of ambition. The bots' strategies now invest one season's expected revenue (max_budget) or take all cash as a dividend (min_budget), and pick consortium-owned clubs.
- **Invariant 20.** Over three seasons on two seeds, every owner's wealth change = −(equity in + dividends out, as posted), to the cent, with investment, dividend and cover all occurring; and the same for your club through a Game that invests one season and takes a dividend the next.
- **Hashes.** `tests/data/phase_a_hashes.json` is regenerated: owners replace the ambition draw, so every rng draw after it moves, and budgets, fixed costs and owner money all change.

**Step BM.1b (Ruling 4: goal-driven, capped billionaire investment and the war chest).**
- **War chest.** `Owner.chest_cents`, billionaires only (None for other types). Drawn in `draw_owner` right after a billionaire's wealth: share = `chest_median` × exp(`chest_sd_ln` × N(0, 1)), clipped to `chest_range`, times wealth, in cents. The chest is part of wealth, not extra to it.
- **What draws it.** `finance.post`: every `OWNER_EQUITY` post to a billionaire's club (the July 1 investment, automatic cover, or your own chosen investment if you own a billionaire's club) takes from the chest first, then from wealth beyond it; wealth falls by the whole amount either way. Dividends go to wealth and never refill the chest. The chest never goes below 0.
- **Base budgets.** `owners.base_budget_cents`: a club's squad budget with any positive owner figure set to 0 (dividends and the fan-owned surplus kept).
- **Targets.** `owners.target_budgets_cents(club, world)` from the other clubs in its (next season's) league, base budgets sorted: title or promotion = the `title_rank`-highest (2nd) × (1 + `target_margin`); top half = their median; survival = the `survival_rank`-lowest (4th). `title_rank` and `survival_rank` are new `[owners]` keys holding the spec's ranks. Read literally, the title target is the second-highest of the others, so a billionaire whose base budget is the league's highest still invests unless it is at least 5% above that.
- **Investment.** `owners.investment_cents` = max(0, title-or-promotion target − own base budget), capped at the smallest of `annual_share` × max(wealth, 0), `revenue_cap` × expected revenue and the chest left. With BM.5 still to come, every billionaire chases the title-or-promotion target. An empty chest means no investment.
- **Order.** `set_owner_figures` first sets every other figure (your chosen figure, other types' stances, billionaires at 0), then computes every league club's base budget once, then each billionaire's investment from those bases, so no billionaire sees another's investment and club order cannot change the result.
- **Forecast.** The season budget forecast adds `targets`: the three target budgets for your club's league, shown in the app and the playtest CLI.
- **Config.** `invest_share` is replaced by `annual_share`; added `chest_median`, `chest_sd_ln`, `chest_range`, `revenue_cap`, `target_margin`, `title_rank`, `survival_rank`.
- **Invariant 20** also replays each billionaire's chest through the season's owner-equity entries in ledger order and checks it against the chest he ends with, and that it never goes below 0.
- **Hashes.** Regenerated: the chest draw adds an rng draw for every billionaire at world creation, and billionaire figures change.

**Step BM.2 (players: home, preferences, names).**
- **Fields.** `Player` gains `name`, `home_metro` and `pref` (a frozen `Preferences(money, time, market, home)`), all with defaults so existing constructors still work.
- **Draws.** `players._give_identity`, for each new player in player_id order, from the one rng: a domestic player's home metro (`rng.choice` over every club metro, sorted, weighted by metro population; imports get None), then preferences (`rng.dirichlet([market_pref].dirichlet)`), then a name. At world creation the pool's identities are drawn after its positions, ages and talent, in player_id order; the youth intake and imports draw theirs as each player is created. Nothing reads preferences or home metros until BM.3.
- **Names.** One first + one last name, drawn uniformly from `[player_names]` in `data/names.toml`: `domestic_first` (150) and `domestic_last` (200) for home-grown players, `import_first` (100) and `import_last` (150) for imports (Spanish, Portuguese, French, German, Italian, Dutch, Scandinavian and West African names). A name is redrawn if it matches `[blocklist] players` (about 100 real players: USMNT and MLS stars and global stars) or any club in `[blocklist] names`, normalized as for clubs (`identity.is_blocked_player`), or if a living player already holds it. Names of retired or departed players can return.
- **Shown.** The app's Club screen (Player and Home columns), the playtest CLI squad list, the season's joined and left events (names captured before the window, so departed players are named) and the sandbox's best XI. `world.sqlite`'s players table adds `name`, `home_metro` and `pref_money` ... `pref_home`.
- **Hashes.** Regenerated: the new draws come from the one rng, so every later draw moves. No rule reads the new fields yet, so results change only through rng order.

**Step BM.3 (the market).**
- **The window.** `players.transfer_window`: develop, youth intake, expiry, then `_market`, then edges and ratings. Phase A's foreign drain (step 4), domestic transfers (4b), market rounds and imports (5, 6) and wage settle (8) are gone; `foreign_drain` and `domestic_transfers` are removed with their tests. World creation's opening market and the off-screen history windows use the same market.
- **Abroad.** Only home-grown players at or above `drain_min_ability` get an abroad offer (imports never do): world wage, against a reference of world wage ÷ `home_preference`, playing time `abroad_time` (0.5, new key), market `abroad_market`, home 0. Before offers open, every such player under contract at a league club compares it with staying (his locked wage, his rank at his club, its market and his home); if abroad scores higher he leaves and his club books Phase A's sale fee (`TRANSFER`, memo "sold abroad"). An eligible free agent holds the abroad offer from the start; a club must beat it, and if he still holds it when the market ends he leaves the world. Until BM.4, these are the only contracted players who leave their clubs, apart from pool releases.
- **Import candidates.** Before offers open, each league club with an open place and a free import slot creates one import: the highest ability whose world wage × `import_premium` fits its limit, at the open position where its weakest starter is lowest (Phase A's rule). Candidates are free agents open to every club; unsigned ones leave the world after the window.
- **Scores.** Market score = ln(metro population ÷ `metro_ref`) ÷ `metro_scale` + `tier_bonus`; home score = exp(−great-circle miles from the home metro, located at its first club's ground, ÷ `home_miles`), `import_home` for imports; role = the player's rank at his position against the club's contracted squad, by the club's perceived ability (scouting error `scout_sd`, drawn once per club and player each window): starter within the formation's count, rotation the next one, else bench (`time_by_role`). U = money × ln(wage ÷ reference) + time × playing time + market × market score + home × home score, with the reference wage = Phase A's asking wage at that club.
- **Proxy bidding** (decided in the BM.3 build). Offers that start at the reference wage and rise by `raise_step` each time outbid, as written, could not end within `max_rounds`: rich clubs alternated one 10% step per round up to a cap about 40× the reference wage, and blind offers herded onto the same players (about 900 offers on about 110 players a round, about 250 of 1,100 places filled by offers). The market settles the same ascending auction in one step instead: clubs see each player's best offer and bid for the best player they can still win; a contested player goes to the club whose offer at its own limit he values most, at the lowest `raise_step` grid wage (reference × (1 + `raise_step`)^k) that beats every rival's best possible offer, the holder and the abroad offer included. Every agreed wage is on that grid.
- **Rounds.** Each round, clubs in budget order (ties by club_id) bid once per open place not covered by an offer a player holds: for the best player at that position (perceived ability) whose best possible offer from it beats his current holder's best possible offer, within its limit and import slots. Each bid is then re-priced at settlement against the club's position at that moment, so a club never commits more than its limit. A holder defends within its current limit and never pays less than its standing offer. Ties go to the higher budget, then the earlier club. The market ends when a round makes no bid, or at `max_rounds`.
- **Limit.** Budget − locked wages − wages of offers it holds − the minimum wage for every other open place, at most `max_wage_share` × budget.
- **Signing and fill.** Players sign the offers they hold, at the agreed wage; contracts run by age band (`contract_years_by_age`: [3, 4] up to `peak_age`, [2, 3] to `decline_age`, [1, 2] older). Then Phase A step 7 fills open places: the best free agent willing to take the minimum wage, else the cheapest, at his reference wage.
- **Wages are locked.** Nothing rescales a wage; unspent budget stays as cash. A club whose locked wages exceed a smaller budget (after relegation) signs only minimum-wage fills until BM.4 brings releases.
- **Report.** `World.last_window` (new field) holds the rounds, offer signings, fills, abroad departures and every (player, club) signing.
- **Invariants.** 17: after each window every club's wage bill is at most its budget or the floor, or the excess is all carried-over wages plus minimum-wage fills. 18: a wage changes only when a contract is signed (checked at January 1 and across the window). 21: same seed, same signings and wages; no season window reaches `max_rounds` (world creation's opening market, with every place open, may, and the fill completes it). Phase A's invariant 12 now checks the same budget rule over its window snapshots, and invariant 13 holds vacuously until BM.4: no domestic fees, and no contracted player changes club except through the pool.
- **Calibration.** `tools/calibration_targets.toml` adds the largest single wage's share of the wage bill at the 95th-percentile club, the share of domestic players under contract who are at a different league club after the window, and the most rounds in any window.
- **Hashes.** Regenerated: the market replaces the Phase A window.

**Step BM.3b (Ruling 6: general managers).**
- **General manager.** `pyramid/staff.py`: `GeneralManager(skill, s)` on `Club.gm`, skill ~ N(0, `gm_sd`), s = Φ(skill). Drawn in `load_world` in club_id order, right after each club's owner. Bands by s (new `[gm] bands`, `band_names`): poor below 0.25, average to 0.75, good to 0.95, elite above. The app's Club screen and the playtest CLI show every club's band, never the skill.
- **Plan.** Before bidding, each club's budget − locked wages (the budget itself; the tolerance only widens the hard limit) is split over its open places by `plan_weight`: at each position, places below the formation's starter count are starter places, the next is rotation, the rest bench. Planned wage for a role = that amount × the role's weight ÷ the sum of weights over all open places. The plan is fixed for the window.
- **Price.** A club's price for a player = the planned wage for the role he would take there (starter, rotation or bench by the club's perceived rank) × (1 + `overbid`) × (1 + `star_bias_max` × (1 − s) if he would start). In the BM.3 auction a club's best possible offer is the highest grid wage within the smaller of its price and its hard limit, both when it bids and when bids are settled. Import candidates are created at the highest ability affordable within the club's starter price and hard limit.
- **Scouting.** Each club's perceived-ability error has sd `scout_sd` × (1.5 − s) (the same normal draws, scaled per club).
- **Hard limit.** budget × (1 + `overspend_tol` for the owner type) − locked wages − held offers − the minimum wage for every other open place, at most `max_wage_share` × budget. Overspending is real money: it shows up as losses and owner cover. Invariants 17 and 12 now allow the owner type's tolerance.
- **Calibration.** Two new checks in `tools/calibration_targets.toml`: Tier 1 clubs in the top quarter by budget (at the season's start) finishing in the bottom half, per season (0.5 to 1.5); and the general manager's s against league points with budget partialled out (partial Spearman per league per season, averaged; at least 0.2).
- **Finding.** Until players outside the best XI matter (B3: injuries, fitness), a poor general manager's star bias moves money from the bench into starters, which the best-XI rating rewards, and in a full market overpaying wins contested stars. With budget held equal, a poor general manager's squad rates slightly *higher* (partial Spearman of s and rating −0.12), so the general manager check misses. In a controlled two-club case with no competition for stars, the good general manager's better scouting and discipline win, as the tests check.
- **Hashes.** Regenerated: the general manager draw adds an rng draw for every club at world creation, and prices, scouting and limits change every signing.

**Step BM.4 (keeping, selling and releasing).**
- **Tenure.** `Player.joined` and `joined_club`: the season a player joined his current club. Kept when he re-signs with that club after his contract runs out; reset when he moves. At world creation every contracted player's tenure starts at season 1.
- **Value to the club** (decided in the BM.4 build: "mostly wage-equivalent over the contract, with some familiarity and loyalty"). (world wage of his ability − world wage of his replacement's) × remaining contract years × (1 + min(`tenure_premium` × seasons at the club, `tenure_cap`)), with `tenure_premium` 0.05 and `tenure_cap` 0.25. The replacement is the club's next-best player at his position, the one who would take his XI place (`ability_min` if there is none). A player who doesn't start is worth 0 to his club.
- **Sale floor.** His club accepts a fee of at least `sell_fee_floor` × his remaining contract wages (`pe_sell_fee_floor` for a private equity owner and a player at or past `peak_age`), and at least his value to the club.
- **Sales in the market.** Every player under contract at a league club joins the auction from the start, holding "stay" (his locked wage, his rank and his club's market and home score), as an abroad holder does. A bid must beat staying; its fee is `transfer_fee_multiple` × the offered wage, all fees a club holds must fit `transfer_budget_share` × its budget, and no club bids for its own player. A club targets a contracted player only if he would start for it or beat its weakest player at that position (the BM.3 target rule). At settlement the price is the lowest grid wage that beats every rival and gives a fee at least his club's floor; a bid that can't reach the floor at any grid wage within the buyer's limits is out. The first accepted bid makes the sale certain (held offers only improve), so his place at the seller opens at once and his wage leaves the seller's commitments; the seller bids for a replacement in later rounds. At signing the fee posts out of the buyer ("bought from") and into the seller ("sold to"), both `TRANSFER`.
- **Releases.** Before offers, after the abroad departures: while a league club's locked wages plus the minimum wage for every open place exceed budget × (1 + its owner type's `overspend_tol`), it releases its player with the lowest ability per dollar of wage (ties by player_id), posting `release_buyout` × his remaining contract wages (`TRANSFER`, "released"). Released players are free agents in this window's market.
- **Memos.** Sale, purchase, release and abroad memos carry the player id, so every departure traces to its ledger entry.
- **Market convergence.** A bidder beaten by staying, by the abroad offer or by a holder who defends, or whose bid is out of reach at settlement, does not bid on that player again in the window (BM.3's market repeated such bids every round). Even so, sales create vacancy chains (A buys from B, then B buys from C), one link per round, and 3 of 90 calibration windows reached the old `max_rounds` of 30; `max_rounds` is raised to 50 (decided in the BM.4 build).
- **Invariants.** 19: over three seasons, every contracted player who leaves his league club before his contract ends does so by a domestic sale (matching fees on both sides), an abroad sale (fee in), a release (buyout out), retirement (gone, at retirement age, no fee) or his club's drop into the Tier 4 pool. Invariant 13 checks sales again: fees paid = received, every bought player is at his buyer, and no contracted player changes club without a sale.
- **Hashes.** Regenerated: sales, releases and tenure change every window.

**Speed (before BM.5).** One squad index per window instead of scanning every player per club; the taken-name set built once per market; reference wages computed once per player; the market caches each club's fixed per-position arrays, keeps only players it could ever want, and skips a club and position whose last search found nothing until something that could widen it changes. `tests/conftest.player_free_world` builds the same clubs, identities, owners and general managers without players for tests that need only those. Results unchanged (the hashes file byte-identical); world creation 17.2 s → 12.2 s, the suite about 12.4 → 7.3 minutes.

**Step BM.5 (owner goals, the head coach, confidence, firing, club sales).**
- **Objectives.** Fan expectation from the club's budget rank r in its league (budgets after the owner figures): title or promotion if r ≤ the places that go up (Tier 1: 1, the champion; Tiers 2 and 3: `[movement]`'s promoted per conference or division), top half if r ≤ N / 2, else survival. An AI owner's objective: billionaire title or promotion; private equity a profit (season profit before owner money ≥ 0); consortium and fan-owned the fans' expectation. Set at world creation and at every rollover after the owner figures (`goals.set_objectives`). Met at settlement: Tier 1 champion or promoted; finish ≤ N / 2; not relegated; profit ≥ 0 over the season's entries so far.
- **Your objective.** `season_objective` (window cadence), raised and due with the season budget. Choice `{"objective": ...}` from `[coach] objectives`, or Auto. **Auto follows your owner's own rule** (the fans' expectation for consortium and fan-owned owners, the title or promotion for a billionaire, a profit for private equity), not the fans' expectation for every type as the spec reads: otherwise an all-Auto game would differ from `run_season` for a billionaire's or private equity club (invariant 14).
- **Head coach.** `staff.Coach(quality ~ N(0, coach_sd), contract_end, wage_cents)` on `Club.coach`, drawn at world creation right after the general manager. General managers now also have a contract and a wage (`[coach] gm_wage_usd`). Contracts run 2-3 years (`[coach] contract_years`) and renew automatically at the rollover at the current tier's wage. Both wages are part of the club's fixed costs (`Cat.STAFF`, new), so they come out of the squad budget and post weekly. Edge each window = quality + persistence × (edge − quality) + a shock with `[edge] sd` × √(1 − persistence²).
- **Confidence.** `Owner.confidence`, 0 to 1, from `start_confidence`. At the end of each month's last day: + `confidence_step` × (this month's points per game − the season-so-far points per game of the club at its budget rank in the live table) × 2(1 − patience). At settlement: + `objective_met` or `objective_missed` × 2(1 − patience), and a run of misses is counted (`Owner.misses`).
- **Firing.** After each update, an owner below `fire_threshold` fires, at the start of the next day: the general manager if rating rank − budget rank (money not turned into players) exceeds points rank − rating rank (players not turned into results), else the coach. The buyout (wage × contract seasons left, the current one included) posts as `STAFF`; a new coach resets the edge to his quality; confidence resets to `after_firing_confidence`. Firings run at the start of the day in club_id order and are recorded in `SeasonResult.staff_changes`.
- **Your club.** Never fired automatically: the AI rule's choice becomes a `fire_coach` or `fire_gm` point (event cadence, due the day it would take effect); Auto fires exactly as the AI owner would, on the same day and in the same order, so invariant 14 holds. Both can also be decided at any time with no point waiting (`DecisionType.anytime`, new): `{"fire": true}` fires at the start of the current day; `{"fire": false}` answers a point by keeping him.
- **Club sales (Ruling 5).** At the rollover, before the owner figures, in club_id order: probability `sale_prob_empty` (billionaire with an empty chest), `sale_prob_frustrated` (`frustrated_misses` objectives missed in a row) or `sale_prob_base`; the new owner is drawn like a world-creation owner for the club's tier, confidence `start_confidence`, and brings a new general manager with probability `new_owner_gm_change`. Cash stays and nothing posts; sales are recorded in `SeasonResult.owner_changes`. Your club is never sold: its draws are made and discarded so the rng stays in step. Invariant 14 therefore holds for any club that `run_season` keeps with its owner; `tests/data/phase_a_hashes.json` now also lists, per seed, the clubs sold in its five seasons, and the all-Auto test owns the first club in each tier outside that list. Invariant 20 traces the owners that keep their club through the season (a buyer starts a fresh purse).
- **A sale never breaks the seller's budget.** Staff wages lowered the squad budgets enough to expose a gap in the market: a club sold a player paid below its tier's minimum wage (signed before promotion), the place he left had to be filled at the minimum, and the club ended $200 over its hard budget (invariant 17). At settlement, the first accepted bid for a contracted player now also needs his club to afford the replacement: hard budget − committed wages + his wage − held offers − the minimum wage for every open place, his included, must stay ≥ 0. Otherwise he stays, and the bidders' offers for him are out (as when staying beats them). Invariant 18's test now leaves out players released and re-signed by the same club in one window: a new contract, even when it ends the same year.
- **Interface.** The app's Club screen and the playtest CLI show the coach's band (his quality as a share of N(0, `coach_sd`), cut like the general manager's), the owner's objective and confidence.
- **Calibration.** Three checks added: coaches fired per season (share of league clubs), clubs whose owner takes a dividend per season, and clubs changing owner per season (share of all clubs).
- **Hashes.** Regenerated: coaches, contracts, staff wages, confidence, firings, sales and the new SeasonResult fields change every season.

**Step BM.6b (calibrating BM).** Config only (`data/config.toml`, `data/tiers.csv`); no code changed. Each variant ran 30 seasons on a set of seeds. Three seeds are too noisy to tune on: one Spearman moves about ±0.03 and the underdog count about ±0.08 between seed sets with no change at all. So candidates were compared on 8 to 12 other seeds (1 to 15, and 12 to 19), and seeds 42, 7 and 11 were used only for the final table. Every candidate was also checked against `test_gm.py`'s two-club test (Ruling 6: a careless general manager's club rates below a well-run one), on its own world and on five more.

| Value | Before | After | Why |
|---|---|---|---|
| `[coach] objective_missed` | −0.25 | −0.35 | Coaches fired 10% → 21%: a missed objective now costs a billionaire's owner 0.49 of confidence and a consortium's 0.28, so one bad season plus a poor run gets below `fire_threshold`. |
| `[coach] confidence_step` | 0.05 | 0.10 | With the above: a month a full point per game below expectation now costs 0.14 for a billionaire (0.10 × 1.4). `fire_threshold` 0.4 alone reached only 14%; 0.4 with this step overshot to 29%. |
| `tiers.csv` Tier 2 `ops_ref_usd` | 1,650,000 | 900,000 | Tier 2 squad spending / revenue 57% → 72 to 74%: fixed costs plus travel left too little of revenue for the squad. Fixed costs at the Tier 2 reference fall from 40% to 23% of revenue ($4.35M to $2.5M of $10.9M). Ruling 2's level was a starting value for this step. |
| `tiers.csv` Tier 2 `admin_ref_usd` | 1,650,000 | 900,000 | As above. |
| `tiers.csv` Tier 2 `stadium_fixed_ref_usd` | 600,000 | 400,000 | As above. |
| `tiers.csv` Tier 2 `academy_ref_usd` | 450,000 | 300,000 | As above. |
| `[market] contract_years_by_age` | [3, 4], [2, 3], [1, 2] | [4, 5], [3, 4], [1, 2] | Players changing club 45% → 34%: fewer contracts end each window. Longer contracts also raised spending vs finish (0.55 → 0.61 alone), because wages paid track the squad a club fields. Shorter contracts did the opposite (0.41). |
| `[transfers] transfer_fee_multiple` | 3.0 | 4.0 | Players changing club: dearer sales, about 1.5 points fewer moves. `sell_fee_floor` 1.5 cut moves as much but lowered spending vs finish (0.58 against 0.65). |
| `[gm] star_bias_max` | 0.6 | 0.3 | Less of a careless club's budget goes on one starter, so money turns into rating a little more reliably: spending vs finish +0.02, underdogs −0.10 (on the same 8 seeds). The two-club test still shows the careless general manager well behind (+37 points of attack + defense on average over six worlds, against +20 before). |
| `[owners] revenue_cap` | 1.5 | 0.5 | Top / bottom Tier 1 spending: longer contracts pushed it to 5.1 to 5.4 at 1.5, and at 0.75 on two of three seed sets; at 0.5 it is 4.8. |
| `[owners] target_margin` | 0.05 | 0.0 | As above: a billionaire matches the second-highest budget instead of beating it. |
| `[owner_sales] sale_prob_base` | 0.03 | 0.04 | Clubs changing owner fell to 4.3 to 4.8% once fewer owners were frustrated; 0.04 gives 5.6 to 6.0%. |

Unchanged levers: `fire_threshold`, `sell_fee_floor`, `overbid` (0 and 0.25 moved nothing beyond noise), owner wealth and type shares (more Tier 1 billionaires pushed top / bottom spending above 5 and moved nothing else beyond noise).

**Tried and not kept: `[gm] plan_weight`.** A plan that pays more for depth (rotation 0.6 to 0.9, bench 0.35 to 0.6, from 0.45 and 0.2) brought spending vs finish to 0.63 to 0.69 and underdogs to 0.28 to 0.45. It also brought the top metro's share of titles up to 40% and the top-quarter flops down to 0.43 to 0.6. Most important, it broke Ruling 6: in the two-club test the careless general manager's club then rated level with or above the well-run one (−10 points on average; −34 on the test's own world). With more of the plan on depth, his star bias moves money from the bench to the XI, and team rating counts only the XI, so it no longer costs him. The plan weights stay as they are until B3 makes depth count.

**What config can't reach.** On seeds 42, 7 and 11, three checks miss besides general manager skill, which waits for B3 (Ruling 6). Results on 12 tuning seeds are in brackets. All three trace back to team rating counting only the best XI.
- **Promoted clubs relegated straight back: 4% (5.5%).** No value tried moved it above 9%, including Tier 2 costs up or down, billionaire caps, plan weights and contract lengths. Promoted clubs arrive with a cheap, locked Tier 2 bench and put their new Tier 1 money into starters: 84% of their wage bill goes to the XI, against 72% at established Tier 1 clubs. So they rate about 8th of 20 on about the 14th-largest bill. A club that spends nothing on depth loses nothing for it until player availability (injuries, suspensions, rest) arrives in B3.
- **Bottom-half-budget clubs in the top four: 0.52 (0.53).** The same cause: most of these underdogs are recently promoted clubs. It can be reached only with the depth-heavy plan above, which breaks Ruling 6.
- **Tier 1 spending vs finish: 0.58 (0.58).** The same: established clubs pay for benches that never play, so spending tracks rating loosely (Spearman about 0.6). The depth-heavy plan reached 0.65, with the costs above.

The top metro's share of titles is a related tension to watch in B3. New York has the most revenue, so the more reliably money buys results, the more often its clubs win: 17 to 30% at spending vs finish 0.55, 31 to 40% at 0.65.

**Tests.** Four tests assumed things about one world that the new values changed, and none checks less than before:
- `test_invariant_15` and `test_invariant_20_your_figure` assumed the season budget is the first point raised. Firing suggestions now come more often, so both decide other points on Auto until the budget point waits, as `_play` does.
- `test_budget_figure_sets_next_season` now expects a dividend to post at most the cash left on July 1. This is the rule in `post_owner_figures`: dearer transfer fees can spend cash between the figure and the post.
- `test_tenure_premium_and_cap` takes the best player with contract years left, since longer contracts changed who that is.

**Hashes.** Regenerated: every value above changes results from the first window.

**Step BM.6a (determinism, Ruling 8, the Club and Window screens).**
- **Why main failed.** After PR #27 merged, main failed invariants 14 and 15 on seed 2 while the same code passed on the PR and locally, with identical packages. The cause is reproduced here by switching off AVX-512 in numpy (`NPY_DISABLE_CPU_FEATURES="AVX512_SPR AVX512_ICL X86_V4"`), which gives exactly CI's seed-2 hash. numpy's vectorized `sin`, `cos`, `arcsin` and `exp` take CPU-specific SIMD paths. On an AVX-512 machine the market's home scores (`_home_scores`) came out a last bit different from an AVX2 machine's, and that tipped a near-tie in the market. Computing them with scalar `math` made both machines agree. Unchanged main still differs across CPUs on seed 5 (all three seasons), so seed 2 was not the only case.
- **The rule from BM.6a.** Every float that decides an order or a threshold is rounded to `[determinism] decimals` (9) with `pyramid.precision.fix`, or the comparison is in integer cents. Club_id or player_id stays the final tie-break: sorts key on it, and `argmax` picks the lowest index of an array in player_id order.
  - **Home scores:** scalar `math`, once per home metro and club, then rounded; no vectorized trigonometry.
  - **Market score, utilities and scouted ability:** the market score, every offer utility (base, best offer, held, staying, abroad) and every scouted (perceived) ability are rounded.
  - **Money limits in whole cents:** the hard budget, the wage cap, the fee cap and each general manager's price are floored to whole cents.
  - **The raise grid.** Grid wage k = round(reference × (1 + `raise_step`)^k), with the multipliers built by repeated multiplication (`precision.multipliers`: exact arithmetic, the same on every CPU), not `**` or `log`. The step is found by binary search in that table (exact comparisons) and settled by comparing whole-cent wages. The fewest steps whose fee reaches the seller's floor are found the same way. The steps a winner needs to beat the runner-up are rounded before the floor. The old `1e-9` epsilons are gone.
  - **Import ability:** the log2 guess is rounded before its floor (the exact search after it decides).
  - **Ratings, goals and owners:**
    - team attack and defense, the tier's rating offset, the club edge and each match's goal rates (before the Poisson draw) are rounded;
    - owner confidence is rounded at every update, since it is compared with `fire_threshold`;
    - the general manager's score s = Φ(skill) is rounded at the draw, and the coach's band score likewise.
  - **Unchanged:** money already rounded to whole cents (revenues, costs, wages), points and goal difference, and rng draws.
- **Speed.** The scalar home scores are computed once per home metro and club and cached across windows (a pure function of coordinates and config), and a club's bid search computes steps only for players it could bid for. World creation is about 13 s against 10 to 12 s before.
- **Check.** Invariant 14 (run_season, a Game stepped by day, and an all-Auto Game owning a Tier 2 club that is never sold give the same five season hashes) holds on seeds 1 to 10. The hashes are identical with numpy's AVX-512, AVX2 and baseline (SSE) paths.
- **Hashes.** Regenerated: rounding, the whole-cent limits and the exact grid change near-ties from the first window.
- **Ruling 8.** The market notes each released player's club before `release_over_budget` runs. That club is barred from him for the window: it can't bid for him (his bids are void from the start) and the fill can't pick him. Invariant 18 is back to its full form, and `test_ruling_8_no_release_and_resign` checks that no released player appears among his old club's signings in the same window. Both fail without the bar (p005662 re-signed at a lower wage). Hashes regenerated again: some released players now sign elsewhere or stay free.
- **The Window screen's lines.** `world.last_window["detail"]` holds one line per move: kind (signing, sale, fill, release, abroad), player, position, age, ability, from, to, fee, wage and top reason. Fee is the transfer fee for a sale or a departure abroad and the buyout for a release; a release has no reason, since it isn't his choice.
  - **Top reason.** The term (money, playing time, market or home, the four weighted terms of his utility, `players.utility_terms`) in which the alternative he took beat his runner-up most. That is chosen here; the spec named the reasons but not the rule.
  - **Runner-up.** At each settlement of a player the market notes his second-best entry: a rival club's best offer, staying at his club, or abroad. A contracted player leaving abroad is weighed against staying, and a free agent leaving abroad against his best domestic offer.
  - **No runner-up.** A fill, or a signing no one contested, shows his offer's largest term.
  - **Results unchanged.** The lines are a record only: they draw nothing and the result hashes are unchanged.
- **Club screen.** Owner type, wealth and confidence, and the head coach's and general manager's bands, as metrics. The owner's figure and objective, the two staff contracts (wage and end), and each player's role (starter, rotation or bench by ability rank at his position, `players.squad_roles`) with wage and contract.
- **Window screen.** Counts by kind, a filter for your club and for kinds, and the table of lines with club names (a free agent's "from" and a departure's "to" say so).
- **Playtest CLI.** `window [--mine] [--kind ...]` prints the same lines. `club` adds the owner's wealth, confidence and objective, both staff bands with wage and contract, and each player's role.

**Step BM.7a (bug fixes from playtest round 3, playtest/findings_round3.md).** One commit per bug, each with a test that fails before its fix.
- **1. Owner figures post at the rollover.** `season.roll_over` posts next season's figures right after `set_owner_figures` and `set_objectives`, before the transfer window, dated the window's day (July 1, the new season's first). A dividend now comes out of June 30 cash in full: the figure was capped at that cash when set, and the window can no longer spend it first. An investment is in the bank before the window spends. `World.figures_posted` records the season whose figures have posted, and season start posts only when no rollover has, which means season 1. Hashes regenerated: AI private equity dividends now pay in full and investments arrive before the window, so cash and owner cover change from the first rollover.

- **2. Owner money in the forecast and on screen.** The forecast's "owner money likely needed" now counts next July's window (`decisions.window_costs_cents`):
  - **Release buyouts:** the release rule (now `players.release_plan`, which `release_over_budget` also uses) run on the planned budget, for the squad without the contracts that end in June. This part is exact.
  - **Net fees:** bought less sold in the club's last window. This part is a guess.
  - **Overspend:** the wages its owner type's `overspend_tol` lets it commit beyond budget.
  - **How cover is worked out.** The window's buyouts and net fees are paid first, out of cash after the figure. The season then costs squad budget + overspend + fixed costs + travel − expected revenue, out of whatever cash is left. Cover makes up each shortfall, and owner money = the figure if it invests + cover. The forecast returns `cover_cents` and `window_cents` (buyouts, fees, overspend) beside it.
  - **On screen.** Owner money is split into the figure posted and automatic cover (memo `finance.COVER_MEMO`): `SeasonSummary.figure_cents` and `cover_cents` (summing to `owner_cents`), and `game.owner_money_cents` for the season so far. The playtest CLI's `status`, `finances` and `history` and the app's Home, Finances and History screens show both, and the budget prompt shows the window's parts. Results are unchanged.
- **3. Firing suggestions.** `Owner.fire_on` and `Owner.suggest` are now maps from the staff member (`"coach"`, `"gm"`) to the day, so both can be fired on one day and answering one suggestion never touches the other. `Owner.suggested` lists who has been suggested since confidence last stood at or above `fire_threshold`: the AI rule's choice is suggested once and not again for that person while confidence stays below. `check_firings` empties the list whenever it finds confidence back at or above the threshold, and any firing empties it too, since `after_firing_confidence` puts confidence back above. An all-Auto game still fires exactly as the AI owner would: Auto accepts every suggestion, and the list empties at every firing, so invariant 14 holds and results are unchanged. Declining a suggestion is now final for that person until confidence recovers and falls again.
- **4. The figure range.** `_figure_range_usd` is in whole dollars, rounded toward zero: take at most the whole dollars of cash, put in at most the whole dollars of wealth. The ends as printed are exactly what validation allows. A waiting budget point's context (range and forecasts) is rebuilt every day before the clock checks for points (`decisions.refresh_points`), so on the due date the prompt shows that day's range. A figure chosen earlier is still capped at cash at the rollover.
- **5. A new game starts in June.** `new_game` starts on settlement day of the start year (June 1), with `Game.preseason` set. Season 1's budget and objective points are raised on that day, due `season_budget_due` (June 15). Nothing is played or paid in June. On its last day your choices take effect: `set_owner_figures` and `set_objectives` run again, as at a rollover, then season 1 starts on July 1 and posts its figures. Season 1's squad was bought in the last off-screen history window, which keeps no money, so a season 1 investment arrives as cash and counts toward your budget rank and objective; the first window it funds is next summer's (your choice). The season 1 forecast therefore counts no window costs.
  - **Firing in June:** a firing decided in June takes effect on July 1.
  - **Results unchanged:** run_season and an all-Auto game are untouched. Auto repeats the figures and objectives set at world creation, and invariant 14's all-Auto game counts one extra budget decision, season 1's.
  - **Tests:** those about a game in progress from July 1 use `conftest.skip_preseason`, and the bots look up the budget point rather than taking the first one waiting.
- **6. Labels and confirmations.**
  - **Window labels:** the playtest `window` command and the app's Window screen label a sale from your club's side: a buy when your club is the buyer, a sale when it sells, a transfer between two other clubs.
  - **`decide … auto`:** says what Auto chose (the owner figure and whether it is the stance, the objective and whether it is the owner's own rule, fire or keep, the travel policy). Every `decide` reports the decision as it now stands.
  - **Status:** once season budget and objective are decided, status shows the decided figure (your figure capped at cash, or the stance) and objective, before they take effect at the rollover or, in the first June, on June 30.
  - Results are unchanged.
- **7. Champions in the history.** Checked: `SeasonSummary.champion_id` is the title playoff's winner (the winner of its final), and `title` is true when that is your club. Over six seasons of seed 301 the playoff champion was not the table winner in two. The data was right; what the testers met was an unexplained playoff. The fix is labels:
  - **CLI history:** starts with one line on the title playoff (the top `title_playoff_clubs` of Tier 1 play it). Each season names both the Tier 1 table winner and the title playoff champion, and your row is marked TITLE PLAYOFF CHAMPIONS or TOP OF THE TABLE.
  - **App History screen:** has both columns and the same note.
  - Results are unchanged.
### Rulings (December 7)

1. **Owner wealth and type shares** stay as written as starting values. BM.6 calibrates them, together with the cost levels below, until the spending and finish targets hold.
2. **Fixed costs scale with revenue.** They already scale at `cost_elasticity` 0.5, but at the starting levels the median Tier 3 club spends 63% of revenue on fixed costs (79% at the top of the range), plus about 10% on travel, so the 25-man minimum squad puts small clubs into loss. BM.1 sets `cost_elasticity` to 1.0 in every tier and lowers the Tier 2 and Tier 3 reference fixed costs so that fixed costs are about 40% of revenue at the tier reference (Tier 1 is unchanged, about 34% of its tier reference revenue). BM.6 calibrates the levels. Check: a Tier 3 club at the bottom of the revenue range can break even at the floor squad.
3. **You choose your objective in BM.** Each June, with the owner figure, you pick promotion, top half, survival or a profit target. It drives your owner confidence and the coach-firing suggestion. On Auto it follows the fan expectation. Add `season_objective` to the BM decisions (cadence "window", due with the season budget).

4. **Billionaire investment is goal-driven and capped** (from the BM.1 review). BM.1 invested `invest_share` × wealth every season whatever the club, so a $5.8B owner put about $117M a season into any club (once $135M into a Tier 2 club with $12.6M revenue) and one New York billionaire won 23 of 30 titles. The rule from BM.1b on:
   - **Target budget** by objective, measured against the other clubs in the league's budgets *before* any owner's investment (so the order of owners doesn't matter): title or promotion = the second-highest such budget × (1 + `target_margin`); top half = the league median; survival = the fourth-lowest.
   - **Investment** = max(0, target budget − the club's own budget before investment), capped at the smallest of `annual_share` × wealth, `revenue_cap` × expected revenue, and what is left in the war chest.
   - **War chest.** A club is rarely a billionaire's only investment. Clubs and other luxury assets together are under 2% of a typical billionaire's holdings, and even Abramovich, the extreme case, put in about £80M a season (about 1% of his wealth) and about £1.5bn over 18 years at Chelsea. So at world creation, and whenever a billionaire takes over a club, he sets a war chest: `chest_share` × wealth, drawn lognormal with median `chest_median` and sd of ln `chest_sd_ln`, clipped to `chest_range`. Each investment draws the chest down. Automatic cover draws on the chest first, then on wealth beyond it (cover stays automatic, Ruling of December 7). When the chest is empty he stops investing, and the club lives on its own revenue. In B4 an owner with an empty chest becomes a candidate to sell, which opens the design doc's takeover events.
   - Example: a $2B owner typically commits about $100M and spends at most $20M a season; a $5.8B owner commits about $290M and spends at most $58M a season.
   - **Objective** until BM.5 makes it explicit: a billionaire in Tier 2 or 3 chases promotion, in Tier 1 the title.
   - Other owner types are unchanged. Your own figure is your choice; the forecast shows the target budget for each objective.

5. **Simple club sales in BM** (from the BM.1b review). War chests run dry within about ten seasons (by season 11, 1.7 of about 13 billionaires have any left), so without turnover the long run is revenue-only. From BM.5:
   - **When.** Each June at the rollover, before owner figures are set, every AI-owned club may be sold, drawn in club_id order: probability `sale_prob_empty` if its owner is a billionaire with an empty chest, `sale_prob_frustrated` if the owner's objective has been missed `frustrated_misses` seasons running, else `sale_prob_base`.
   - **Buyer.** A new owner drawn exactly like a world-creation owner for the club's current tier: type by the tier's shares, fresh wealth, patience and, for a billionaire, a fresh chest. Owner confidence resets to `start_confidence`.
   - **Money.** The club keeps its cash; no sale price moves in BM (the seller's price, bidding, debt and your own sale wait for B4). The ledger is untouched; the change is logged as an event.
   - **Your club** is never sold.
   - **Target.** About 5 to 10% of clubs change owner each season.

6. **Bidding wars and general manager quality** (BM.3b, from the BM.3 review). Bidding wars stay: they happen, teams overspend, and a disciplined club with less money can beat a careless rich one. What BM.3 lacked is a sane value on each player. As written, every club valued every player at its whole remaining budget, which is why the literal auction never ended. From BM.3b each club has a general manager, and his skill decides what the club thinks a player is worth.
   - **General manager.** Each club has one, with `skill` drawn N(0, `gm_sd`) and turned into a 0-to-1 score s = Φ(skill). Drawn at world creation in club_id order; a new general manager is drawn when one is fired (BM.5) or when a new owner arrives (Ruling 5) with probability `new_owner_gm_change`. Your club's general manager shows as a band (poor, average, good, elite).
   - **Budget plan.** Before bidding, the general manager splits the budget left after locked wages across the club's open places in proportion to `plan_weight` by role (starter, rotation, bench). That is the planned wage for each place: a complete team, not one star and 24 minimum wages.
   - **His price for a player** filling a place = planned wage × (1 + `overbid`) × (1 + star bias), where star bias = `star_bias_max` × (1 − s) if the player would start, else 0. A poor general manager pays up to 60% over plan for a starter; a good one barely over. The price replaces "the whole remaining budget" as the club's best possible offer in the BM.3 auction, so a bidding war ends at the runner-up's price, and a biased runner-up drives the winner's price up (the winner's curse).
   - **Scouting.** Perceived ability error sd = `scout_sd` × (1.5 − s): a poor general manager also misjudges who is good.
   - **Overspending.** A club may commit beyond its budget by `overspend_tol` for its owner type (billionaire 20%, consortium 5%, fan-owned and private equity 0%). The excess is real: it shows up as losses and automatic owner cover, drawing a billionaire's war chest first. The hard limit becomes budget × (1 + `overspend_tol`) − locked wages − held offers − the minimum wage for every other open place, still at most `max_wage_share` × budget for one player.
   - **What follows.** A careless rich club overpays for stars, runs out of plan, fills the rest at minimum wage and rates below a well-run club with less. That replaces part of the random club edge as the room for smaller clubs; BM.5 ties the rest of edge to the coach.
   - **Firing.** In BM.5, owner confidence can fire the general manager as well as the coach, and you can fire yours (decision cadence "event").
   - **Calibration.** New checks: Tier 1 clubs in the top quarter by budget that finish in the bottom half, per season (target 0.5 to 1.5); the general manager's skill correlates with points after controlling for budget (partial Spearman at least 0.2). The BM.3 misses (spending vs finish, underdogs in the top four) are re-measured after BM.3b.
   - **Depth waits for B3** (decided after BM.3b). Team rating counts only the best XI, so a careless general manager's star bias moves money from the bench to starters at no cost, and the skill check measured −0.09. Player availability (injuries, suspensions, rest) arrives with B3; until then the general manager skill check is expected to miss and is not a target for BM.4 to BM.6. B3 must bring it into range.

7. **Dividends stay with private equity** (from the BM.5 review). Real lower-league clubs rarely pay their owners, so only private equity takes money out. The dividend target becomes 10% to 25% of clubs a season.

8. **No release and re-sign in one window** (from the BM.5 review). A released player can't sign again with the club that released him in the same window; otherwise a club could cut a wage mid-contract by paying half of it. Invariant 18 returns to its full form: a wage changes only when a player signs a new contract with a different club, or re-signs after his contract ends.

9. **Insolvency waits for B4** (from playtest round 3). Cover stays automatic and unlimited, so owners can go below zero (14 of 120 after 14 seasons in one world) and broke clubs keep spending. B4's capital wave must add the limit: cover stops at wealth, forced sales, administration, loans.

10. **Your investment has the AI's caps** (from playtest round 3). A positive owner figure for your club is at most min(`annual_share` × your wealth, `revenue_cap` × the club's expected revenue), the same yearly caps as an AI billionaire (Ruling 4); a tester put $2.48B into a Tier 2 club in one season. There is no war chest for you: your wealth is your chest. Dividends are unchanged. The forecast and the prompt show the cap.

11. **Contract renewals and real fees** (from playtest round 3). Every fee was exactly `transfer_fee_multiple` × the new wage, and nobody could extend a contract, so cores walked every summer.
    - **Renewals.** In the July window, a player entering the last year of his contract may get a renewal offer from his club: the general manager offers one if the player would start or rotate there and his reference wage fits the plan for his place. The renewal enters the BM.3 auction as the holder's offer, at the planned wage for his place; a rival must beat it, paying a fee because he is still under contract. If no rival does, he signs a new contract at the renewal wage for `contract_years_by_age` years.
    - **Fees.** Fee = the player's remaining contract wages at his current wage × `fee_contract_multiple` × `fee_age_factor` for his age band (young up to `peak_age`, peak to `decline_age`, older). A young player on a long deal costs much more than a veteran in his last year. `transfer_fee_multiple` is retired. Starting values: `fee_contract_multiple` = 1.5, `fee_age_factor` = [1.5, 1.0, 0.5]; calibration tunes them.
    - **Seller floor** stays `sell_fee_floor` × remaining wages (Ruling of BM.4), so older players near the end of a deal are rarely sold.

12. **Sell before release** (from playtest round 3). A club over budget × (1 + `overspend_tol`) no longer releases before the market. It enters the market as a seller: its lowest ability-per-dollar players are listed with the sale floor cut to `distress_floor` × remaining wages, in that order, until the listed wages would bring it within budget. Only players still unsold when the market ends are released, with `release_buyout` × remaining wages; they join the fill step as free agents. A released player still can't re-sign with that club in the same window (Ruling 8).

## B1 to B4 in outline

Each wave's section is written in full before its build starts, from the design doc's Business decisions chapter.

- **B1: fan base and culture.** Replaces the Phase A attendance formula with the four fan stocks (casual fans, core fans, season ticket holders, sponsor appeal), keeping the Phase A ranges as their bounds. Culture starts to move: market culture and club loyalty drift 15% a season toward targets set by results, community work and marketing; loyalty falls more slowly than it rises. Decisions: ticket prices by match and section (elasticity starting at −0.3), season ticket price and perks, a monthly marketing split, per-trip travel overrides.
  Settled on December 7: keep the four fan groups; one ticket price per section for the season plus an optional markup on chosen matches; a season marketing budget across 3 or 4 channels, editable monthly; price sensitivity set from published research. The fan base must make tanking (minimum spend, profit taken out) cost fans and revenue. A better hotel cuts fatigue as well as lifting morale. Wages follow revenue; no separate rescale of money levels.
- **B2: commercial.** Sponsor offers arrive with deadlines (shirt, sleeve, training kit, naming rights, local partners); accept, counter or reject, with fan sentiment on sponsor fit. Merchandise orders and write-offs, concessions model, premium seating build and pricing, stadium events, community programs, the supporters' section.
- **B3: operations and players.** Player detail grows: injuries, fitness, a coach with a preferred system, system fit and familiarity in team strength (design doc, Team strength). Then the 13 operations decisions: medical budget, sports science, return-to-play, analytics, pitch surface and size, kickoff times, away allocation, bonus structure, insurance, relocation support, community appearances, preseason plan.
- **B4: capital.** The stadium project model (build, renovate, finance), city relations and public money, minority investors and loans, local media rights deals.

## Prompt template

```text
Read docs/phase_b_spec.md, section "<wave and step>", and CLAUDE.md.
Implement exactly that step. Read constants from config.toml; add none to the code.
Keep every Phase A test passing; add the step's invariants to tests/test_invariants_b.py.
Do not change modules the step does not list. If the spec is unclear, stop and ask.
Run pytest and show me the results.
```
