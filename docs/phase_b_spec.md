# Phase B specification: the owner's game

Phase B turns the Phase A world into a game. You own one club; the clock stops for your decisions; you save and come back. Phase B builds in five waves, B0 to B4, each ending with something you can play. This file details B0 and outlines B1 to B4; each wave gets its full section before it is built.

Phase A stays the foundation. Every Phase A module, invariant and calibration target still holds, and the other 119 clubs keep their Phase A behavior until Phase C gives them the levers too.

## Waves

| Wave | What you get | Hours |
|---|---|---|
| B0 | Decision points in the clock, saves, the Streamlit interface, two first decisions (season budget, travel policy) | 25-35 |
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

## B1 to B4 in outline

Each wave's section is written in full before its build starts, from the design doc's Business decisions chapter.

- **B1: fan base and culture.** Replaces the Phase A attendance formula with the four fan stocks (casual fans, core fans, season ticket holders, sponsor appeal), keeping the Phase A ranges as their bounds. Culture starts to move: market culture and club loyalty drift 15% a season toward targets set by results, community work and marketing; loyalty falls more slowly than it rises. Decisions: ticket prices by match and section (elasticity starting at −0.3), season ticket price and perks, a monthly marketing split, per-trip travel overrides.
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
