# Phase A specification: vertical slice

Phase A delivers a command-line simulation of full seasons for all 120 clubs: fixtures, results, club finances, playoffs, promotion and relegation. No players, no interface, no owner decisions yet.

## Overview

Phase A is seven modules, a simulation loop and a test suite, about 60 to 100 hours of work. Every later phase plugs into these modules, so the conventions below matter more than speed.

**Stack.** Python 3.12, dataclasses, NumPy for random draws, pandas for output tables, `tomllib` for config, SQLite (standard library) for saves, pytest for tests. No other dependencies in Phase A.

**Repository layout.**

```text
open-pyramid/
  data/
    clubs.csv            # 120 clubs: market, metro, tier, division, culture
    tiers.csv            # reference values, elasticities and ranges by tier
    state_divisions.csv  # state -> Tier 2 conference and Tier 3 region
    names.toml           # word lists for club identities
    config.toml          # media pool, splits, match constants, calendar, travel
  docs/
    phase_a_spec.md      # this file
    design_doc.md        # the full game design
  pyramid/
    world.py             # module 1: data classes and loader
    identity.py          # module 2: club identity generator
    schedule.py          # module 3: fixture scheduler
    ratings.py           # module 4: placeholder ratings
    match.py             # module 5: Poisson match model
    finance.py           # module 6: ledger, finance ticks, travel
    season.py            # module 7: standings, playoffs, movement, payouts
    sim.py               # the daily clock
    report.py            # tables and summaries
  tests/                 # one test file per module, plus invariants
  run.py                 # command-line entry point
```

**Conventions.**

- **Money is integer cents.** No floats in the ledger, so the ledger-matches-cash test can be exact.
- **One random generator.** A single `numpy.random.Generator` built from a seed is passed into every function that draws. The same seed always produces the same seasons.
- **Pure functions where possible.** Modules take data in and return data out; only `sim.py` changes the world's state.
- **Every constant lives in `config.toml`.** No magic numbers in code, so tuning never touches logic.
- **Dates are `datetime.date`.** A season runs July 1 to June 30, with league play mid-July to May.

## Inputs

| File | Source | Columns |
|---|---|---|
| `clubs.csv` | Sheet, Pyramid tab | club_id, market, state, metro, metro_pop, lat, lon, tier, division, market_share, culture_seed |
| `tiers.csv` | Sheet, Club P&L tab | tier, league_home_games; a reference value, beta and min and max percentages for attendance, ticket yield, commercial and other income; per_cap_usd, squad_pct, cost references, cost_elasticity, travel defaults (dollars; the loader converts to cents) |
| `config.toml` | Sheet, Revenue tab, plus match constants | media pool, tier shares, Tier 1 split, parachute option, μ, h, k, rating formula, calendar dates, travel and morale constants |
| `names.toml` | Written by hand | place words, suffixes, nicknames, colors, ground types, block list |
| `state_divisions.csv` | Written by hand | state, tier2_conference, tier3_region |

The real club names in the Sheet are dropped; only the markets survive.

**Market model.** Each club's base values come from its tier's reference values, its metro population (2025 Census estimates), its share of that metro and its soccer culture:

```latex
\text{base attendance} = \text{ref}_{tier} \times \left(\frac{\text{metro pop}}{2{,}000{,}000}\right)^{0.35} \times \text{share} \times \text{culture}
```

- **Commercial and other income** use the same form with a beta of 0.5 and culture to the power 0.5. Ticket yield uses a beta of 0.1, so big markets charge a little more, and ignores market share and culture: a rival in your metro shrinks your crowd, not your price.
- **Base revenue** = attendance × home games × (ticket yield + per cap) + commercial + other + expected media, where expected media = pool × tier share ÷ clubs in the tier ($22.5M, $2.5M and $0.66M). Merit, broadcast and parachute money average out to this.
- **Squad cost** = base revenue × the tier's squad share × the club's spending multiplier.
- **Costs** scale with the club's base revenue: cost = cost reference × (base revenue ÷ tier reference revenue)^0.5.
- **Market share** = (club weight ÷ sum of weights in its metro)^0.5, with weights 3, 2 and 1 for Tiers 1, 2 and 3. It is recomputed after every promotion and relegation, so a rival's rise takes some of your market.
- **Culture seeds** are hand estimates from 0.5 to 2.0 based on each market's soccer tradition. They stay fixed in Phase A and move in Phase B.
- **Calibration:** tier reference attendance is set so tier averages land near 25,000, 7,500 and 3,000 (references 18,600, 7,400 and 4,000).

**Owner variation.** At world creation each club also draws a spending multiplier from a lognormal distribution (mean 1, sigma 0.15, a config value), so two clubs with the same market and culture still spend differently.

## Module 1: world loader

The loader turns the input files into one `World` object and refuses to start if the pyramid's shape is wrong.

```python
@dataclass
class Club:
    club_id: str
    market: str
    state: str
    metro: str
    metro_pop: int
    lat: float
    lon: float
    tier: int
    division: str          # "National", "East", "West", "Northeast", ...
    market_share: float    # recomputed after movement
    culture: float         # seeded from culture_seed, fixed in Phase A
    standing: float        # performance momentum, -1 to +1
    spend_mult: float      # lognormal draw, fixed for the club
    identity: Identity     # from module 2
    cash_cents: int
    rating: float = 10.0   # set by module 4 each season
    morale: float = 0.0    # travel morale, -1 to +1

@dataclass
class League:
    tier: int
    division: str
    club_ids: list[str]

@dataclass
class World:
    season_year: int
    clubs: dict[str, Club]
    leagues: list[League]
    config: dict
    tiers: dict[int, TierRef]   # rows of tiers.csv
    tier4_pool: list[str]

def load_world(data_dir: Path, start_year: int, rng: Generator) -> World: ...
def validate_world(world: World) -> None: ...   # raises on any shape error
@dataclass(frozen=True)
class BaseValues:          # a club's p = 0 values, integer cents except attendance
    attendance: int
    ticket_yield_cents: int
    commercial_cents: int
    other_cents: int
    media_cents: int       # expected media share
    revenue_cents: int     # matchday + commercial + other + media

def base_values(club: Club, world: World) -> BaseValues: ...   # the market model
def expected_media_cents(tier: int, config: dict) -> int: ...
```

**Validation rules.** Tier 1 has one league of 20. Tier 2 has East and West of 18 each. Tier 3 has four divisions of 16. Every club appears in exactly one league, and every club ID is unique.

**Opening cash.** Each club starts with three months of its projected costs in cash, so no club is insolvent on day one.

## Module 2: club identity generator

The generator gives each club a fictional identity built from its market, unique across the world and the same for the same seed.

```python
@dataclass
class Identity:
    name: str        # "Grand River FC"
    short: str       # "Grand River"
    nickname: str    # "the Rivermen"
    colors: tuple[str, str]
    founded: int
    ground: str      # "Millrace Park"

def make_identity(market: str, state: str, metro_pop: int, rng: Generator,
                  taken: set[str], market_siblings: list[Identity], *,
                  data_dir: Path = DATA_DIR) -> Identity: ...
# taken: names and nicknames already used (the caller adds the new ones).
# market_siblings: identities already given to other clubs in the same market.
```

**Rules.** Names combine a place or landmark word tied to the market (from `names.toml`) with a suffix (FC, SC, United, Athletic, City). No name may match a real professional club; keep a block list in `names.toml`. Founding years run from 1890 to 2015, older for larger markets. Two clubs in one market get different suffixes and colors.

## Module 3: fixture scheduler

The scheduler builds a double round-robin for every league with the circle method, then places rounds on dates around the winter break.

```python
@dataclass
class Fixture:
    fixture_id: str
    tier: int
    division: str
    round: int
    date: date
    home_id: str
    away_id: str
    home_goals: int | None = None
    away_goals: int | None = None

def round_robin(club_ids: list[str], rng: Generator, *, max_run: int) -> list[list[tuple[str, str]]]: ...
def assign_dates(n_rounds: int, season_year: int, calendar: dict) -> list[date]: ...
def build_schedule(world: World, rng: Generator) -> list[Fixture]: ...
```

**Round-robin rules.** Shuffle each league's club order with the seed, then use the circle method for N − 1 rounds. The second half repeats the first with home and away swapped. No club plays more than two home or two away matches in a row (`[calendar].max_same_venue_run`), including across the halfway point.

**Dates.** Rounds fall on Saturdays from July 15 to May 10, skipping December 15 to February 7, which leaves about 35 weekends. Spare Saturdays are spread evenly through the season. When a league has more rounds than Saturdays, the extra rounds go on Wednesdays at evenly spaced points, never in the break and never the first or last round.

| Tier | Clubs per league | Rounds | Matches a season | Midweek rounds needed |
|---|---|---|---|---|
| 1 | 20 | 38 | 380 | 2-4 as the calendar needs (Wednesdays, spread evenly; 3 in most years) |
| 2 | 18 | 34 | 612 (two conferences) | 0 |
| 3 | 16 | 30 | 960 (four divisions) | 0 |

Playoffs and promotion matches use the rest of May, scheduled by module 7.

## Module 4: placeholder ratings

Until players exist, a club's strength comes from what it spends on its squad compared with its tier. Ratings are set once at the start of each season.

```python
def squad_cost_cents(club: Club, world: World) -> int:
    # base revenue from the market model x tier squad share x the club's spending multiplier
    ...

def rate_clubs(world: World) -> None:
    # rating = clamp(base + slope * ln(cost / tier_median), floor, cap)
    ...
```

With the config values (base 10, slope 4, floor 5, cap 15), a club spending twice its tier's median rates 12.8 and one spending half rates 7.2. Attack and defense both use this single rating in Phase A.

**Promoted and relegated clubs.** A club is re-rated against its new tier's median at the start of the next season, using its base revenue in the new tier from the market model, times its own multiplier. A promoted club therefore starts near the bottom of its new tier, as in real leagues.

## Module 5: Poisson match model

Each match draws two scores from Poisson distributions whose means come from the two ratings.

```latex
\lambda_{home} = \exp\big(\mu + h + k(R_{home} - 10) - k(R_{away} - 10)\big) \qquad \lambda_{away} = \exp\big(\mu + k(R_{away} - 10) - k(R_{home} - 10)\big)
```

```python
def expected_goals(home: Club, away: Club, cfg: dict) -> tuple[float, float]: ...
def play_match(fx: Fixture, world: World, rng: Generator) -> Fixture: ...       # fills the score
def play_knockout(fx: Fixture, world: World, rng: Generator) -> str: ...        # returns the winner's id
```

R here is the match rating: the season rating, minus the away side's travel fatigue penalty, plus 0.5 × morale (module 6).

**Knockout ties.** Phase A has no extra time. A tied knockout match or aggregate goes to penalties, won by the home side with probability 0.5 + 0.02 × (rating difference), held between 0.4 and 0.6.

**Worked example.** Two clubs rated 10 meet: λ home = e^0.46 ≈ 1.58 and λ away = e^0.20 ≈ 1.22, so about 2.8 goals. A 12.8 club hosting a 7.2 club: λ home = e^(0.46 + 0.224) ≈ 1.98 and λ away = e^(0.20 − 0.224) ≈ 0.98.

## Module 6: finance ticks and the ledger

Every dollar moves through one function, `post`, which writes a ledger entry and changes cash in the same step. Nothing else may touch `cash_cents`.

```python
class Cat(StrEnum):
    MATCHDAY = "matchday"; MEDIA = "media"; MERIT = "merit"; BROADCAST = "broadcast"
    PARACHUTE = "parachute"; GRASSROOTS = "grassroots"
    COMMERCIAL = "commercial"; OTHER = "other"; SQUAD = "squad"; OPS = "ops"
    ACADEMY = "academy"; STADIUM = "stadium"; MATCHDAY_COST = "matchday_cost"; TRAVEL = "travel"
    ADMIN = "admin"; OWNER_EQUITY = "owner_equity"

@dataclass(frozen=True)
class Entry:
    day: date
    account: str      # a club_id, or "league" for the media pool
    cat: Cat
    cents: int        # positive in, negative out
    memo: str

def post(world: World, ledger: list[Entry], account: str, day: date, cat: Cat, cents: int, memo: str) -> None: ...
def attendance(club: Club, world: World, recent_ppg: float) -> int: ...
```

| Event | When | Entries |
|---|---|---|
| Home match | Match date | Matchday revenue = attendance × (ticket yield + per cap); matchday cost = 25% of it |
| Weekly costs | Every Monday | Squad, operations, academy, stadium fixed and admin, each annual cost ÷ 52 |
| Monthly income | 1st of each month | Commercial and other, each annual ÷ 12; media equal share ÷ 12 from the league account |
| Season settlement | June 1 | Tier 1 merit and broadcast shares, parachute payments, Tier 4 grassroots fund |
| Owner cover | Any day cash goes below zero | Owner equity brings cash back to zero; counted for reports |

**Travel.** Every away match posts a travel cost and applies fatigue and morale effects, from the great-circle distance between the two clubs and the trip plan. In Phase A every club uses its tier's default plan from `tiers.csv`; Phase B lets you choose (design doc, Business decisions, Travel).

| Tier | Default plan | Season average | Cheapest | Most expensive |
|---|---|---|---|---|
| 1 | Bus under 350 miles, else charter; standard hotel the night before beyond 200 miles | $1.66M | Cincinnati, $1.34M | Seattle, $2.20M |
| 2 | Bus under 500 miles, else commercial; standard hotel beyond 200 miles | $0.33M | Lexington, $0.24M | Madison, $0.46M |
| 3 | Bus under 700 miles, else commercial; budget hotel beyond 300 miles | $0.15M | New York, $0.04M | Corpus Christi, $0.36M |

**Costs.** Bus: $8 per round-trip mile. Commercial: 30 travelers × ($150 + $0.20 per one-way mile) × 2 legs. Charter: the tier's base plus its rate per round-trip mile ($40,000 + $20 in Tier 1, $25,000 + $12 in Tier 2, $15,000 + $8 in Tier 3). Hotels: 30 rooms a night at $110 budget, $160 standard or $280 premium. Operations references in `tiers.csv` exclude travel, which posts to its own ledger category, `TRAVEL`.

```python
@dataclass(frozen=True)
class TripPlan:
    mode: str          # "bus", "commercial", "charter"
    nights: int        # 0 = match day, 1 = day before, 2 = two days before
    hotel: str         # "budget", "standard", "premium"

def default_plan(miles: float, tier: TierRef) -> TripPlan: ...
def trip_cost_cents(miles: float, plan: TripPlan, tier: TierRef) -> int: ...
def trip_fatigue(miles: float, zones: int, plan: TripPlan, cfg: dict) -> float: ...
def comfort(plan: TripPlan) -> int: ...
```

**Fatigue and morale in the match model.** Hours = miles ÷ 50 by bus, 3.5 + miles ÷ 450 by commercial, 1 + miles ÷ 480 by charter. F = mode factor (bus 1.0, commercial 0.7, charter 0.4) × hours × rest factor (1, 0.5 or 0.25 by nights) + time zones × zone factor (1, 0.5 or 0), plus 2 for a match-day trip over four hours. The away club's rating for that match drops by min(1, 0.08 × F). Each club carries a team morale between −1 and +1: each trip adds 0.03 × (comfort − tier expectation of 3, 2 or 1), it drifts 10% a week toward 0, and it adds 0.5 × morale to every match rating. Time zones come from each club's longitude in Phase A (Eastern east of −87.5, Central to −101, Mountain to −114.5, Pacific beyond).

**Performance ranges.** Four revenue lines move between a floor and a ceiling set as percentages of the club's base value in `tiers.csv`: attendance, ticket yield, commercial and other income. A performance index p, between −1 and +1, picks the value inside each range:

```latex
v(p) = \begin{cases} v_{base} + p\,(v_{max} - v_{base}) & p \ge 0 \\ v_{base} + p\,(v_{base} - v_{min}) & p < 0 \end{cases}
```

| Line | Index used | When it updates | Why |
|---|---|---|---|
| Attendance | 0.5 × form + 0.5 × table position this season | Every home match | Crowds react within weeks |
| Ticket yield | Club standing | Season start | Pricing power follows reputation |
| Commercial | Club standing | Season start | Sponsor contracts renew yearly |
| Other income | Club standing | Season start | Player sales and events follow success |

**The indexes.** Form is points per game over the last five matches against the tier average, held between −1 and +1. Table position scores 1 − 2 × (position − 1) ÷ (clubs − 1), so first is +1 and last is −1. Club standing carries momentum: standing = 0.6 × last season's finish score + 0.4 × the previous standing. A promoted club's finish score is +0.5 and a relegated club's is −0.5, because it re-enters a new tier's range.

**Worked example.** A Tier 2 club with base attendance 7,000 (range 70% to 125%, so 4,900 to 8,750) in good form and third in its conference has p = 0.5 × 0.6 + 0.5 × 0.76 = 0.68, so it draws 7,000 + 0.68 × 1,750 = 8,190. On a five-match losing run in 15th, p = 0.5 × (−1) + 0.5 × (−0.65) = −0.82, and it draws 7,000 − 0.82 × 2,100 ≈ 5,280. Phase B replaces attendance with the fan base model, which keeps these ranges as its bounds.

**The league account.** The media pool is deposited into a `league` account at the start of each season and paid out from it, so the pool's money can be checked to the cent. Broadcast shares are split equally in Phase A because there are no TV picks yet.

## Module 7: season-end pass

The season-end pass turns results into tables, plays the playoffs, moves clubs between tiers, pays out the media pool and resets the world for next season.

```python
def standings(fixtures: list[Fixture], league: League, rng: Generator) -> list[Row]: ...
def title_playoff(table: list[Row], world: World, rng: Generator) -> PlayoffResult: ...
def promotion_playoffs(world: World, tables: dict, rng: Generator) -> PlayoffResult: ...
def move_clubs(world: World, tables: dict, playoffs: PlayoffResult, rng: Generator) -> Movement: ...
def settle_media(world: World, ledger: list[Entry], tables: dict) -> None: ...
def roll_over(world: World, rng: Generator) -> None: ...   # new year, re-rate, rebuild schedule
```

**Tiebreakers.** Points, then goal difference, goals scored, points between the tied clubs, and finally a seeded draw.

| Tier | Playoffs | Up | Down |
|---|---|---|---|
| 1 | Top 8: two-leg quarterfinals, single-match semifinals and final at the higher seed | n/a | 19th and 20th; 18th plays the Tier 2 playoff winner over two legs |
| 2 | 2nd-5th in each conference: single-match semifinals and conference finals at the higher seed, then a final between conference winners | Both conference winners, plus the playoff winner if it beats Tier 1's 18th | Bottom 2 in each conference |
| 3 | None in Phase A | The four division winners | Bottom club in each division |

**Tier 4 pool.** Phase A keeps Tier 4 abstract: a pool of dormant clubs holds Tier 3's relegated clubs plus eight generated clubs in unserved markets. Each season four pool clubs rise, one per Tier 3 region where possible, picked by a seeded lottery weighted by rating.

**Reassigning divisions.** Clubs entering Tier 2 join East or West, and clubs entering Tier 3 join a region, by `state_divisions.csv`. If a conference or division ends up over size, the club in it closest (by lat and lon) to the average location of an undersized division moves there.

**Settlement and rollover.** On June 1 the pass pays Tier 1 merit and broadcast shares, starts parachute payments for relegated clubs, records the season's results, then advances the year, re-rates every club and builds the next schedule.

## The simulation loop

One daily clock drives everything, the same tick structure Phase B and C will extend. Each day runs its events in a fixed order so results never depend on dictionary ordering.

```python
def run_season(world: World, ledger: list[Entry], rng: Generator) -> SeasonResult:
    for day in season_days(world.season_year):      # July 1 .. June 30
        if day.day == 1:            monthly_income(world, ledger, day)
        if day.weekday() == 0:      weekly_costs(world, ledger, day)
        for fx in fixtures_on(day): play_match(fx, world, rng); home_gate(fx, world, ledger)
        cover_negative_cash(world, ledger, day)
        if day == playoff_start:    schedule_playoffs(...)
        if day == settlement_day:   settle_media(...); result = close_season(...)
    roll_over(world, rng)
    return result
```

**Command line.** `python run.py --seed 42 --seasons 10 --start 2030` simulates ten seasons and prints, for each season:

- the final Tier 1 table and the title playoff bracket
- the top three of every Tier 2 and Tier 3 league
- every club promoted and relegated, with its new division
- league-wide finance lines: total revenue by tier, owner cash injections, the five most and least profitable clubs

It also writes `out/standings.csv`, `out/fixtures.csv` and `out/ledger_summary.csv` for analysis in pandas or Excel, and saves the world to `out/world.sqlite`.

**Speed target.** Ten seasons in under 30 seconds on a laptop. Phase A plays about 2,000 matches and 40,000 ledger entries a season, well within that.

## Tests

Invariant tests must pass on every run; they catch the quiet mistakes AI-written code makes. Calibration checks run over 50 seasons and must land inside their ranges before the Phase A gate.

### Invariants (exact, every season)

| # | Invariant | How to check |
|---|---|---|
| 1 | Ledger matches cash | For every account, end cash − start cash = sum of its entries, to the cent |
| 2 | Media pool is conserved | Pool deposited = sum of all media, merit, broadcast, parachute and grassroots payouts |
| 3 | Fixtures are complete | Every pair in a league meets twice, once at each ground; 380 / 612 / 960 league matches by tier |
| 4 | One match per round | No club plays twice in a round or twice on one date |
| 5 | Tables add up | Wins + draws + losses = games; total points = 3 × decisive matches + 2 × draws |
| 6 | Tiers keep their size | 20 / 36 / 64 after movement; Tier 2 conferences 18 each; Tier 3 divisions 16 each |
| 7 | Movement balances | Clubs promoted between two tiers = clubs relegated between them |
| 8 | No club in two places | Every club in exactly one league or the Tier 4 pool |
| 9 | Ratings stay in range | Every rating between 5 and 15 |
| 10 | Same seed, same world | Two runs with one seed produce identical result hashes |

### Calibration (50 seasons, ranges)

| Check | Target range |
|---|---|
| Goals per match | 2.7 to 3.0 |
| Home win / draw / away win | 44-50% / 22-28% / 25-31% |
| Spending rank vs finishing rank (Spearman) | 0.6 to 0.8 in Tier 1 |
| Different Tier 1 champions per decade | 4 or more |
| Promoted clubs relegated straight back | 30% to 50% |
| Owner cash injections | Some every season, concentrated in median and small clubs |

## Build order and the gate

Build in this order, one module per session with Claude Code, committing when its tests pass. The season-end pass is the hardest piece, so it gets the most time.

| Step | Work | Hours |
|---|---|---|
| 1 | Repository, `config.toml`, save clubs.csv, tiers.csv and state_divisions.csv in data/ | 4-6 |
| 2 | `world.py` with validation and tests | 6-10 |
| 3 | `identity.py` and `names.toml` | 6-10 |
| 4 | `schedule.py` with invariants 3 and 4 | 8-12 |
| 5 | `ratings.py` and `match.py` | 6-10 |
| 6 | `finance.py` with invariants 1 and 2 | 10-15 |
| 7 | `season.py` with invariants 5 to 8 | 15-25 |
| 8 | `sim.py`, `report.py`, `run.py`, invariant 10 | 8-12 |
| 9 | 50-season calibration runs and tuning | 6-10 |
| | **Total** | **69-110** |

**Prompt template for each step.**

```text
Read docs/phase_a_spec.md, section "<module name>".
Implement pyramid/<file>.py exactly to that section's signatures and rules.
Read constants from config.toml; add none to the code.
Write tests/test_<file>.py covering <invariant numbers> and the rules in the section.
Do not change any other module. If the spec is unclear, stop and ask instead of guessing.
Run pytest and show me the results.
```

### The Phase A gate

- [ ] All ten invariants pass for 50 seasons with three different seeds
- [ ] Every calibration check lands in range
- [ ] Ten seasons run in under 30 seconds
- [ ] Read one full season's printout start to finish and write down what was interesting and what was flat: title races, promotion fights, a club's rise or collapse
- [ ] Decide: the slice is worth following, so start Phase B; or it isn't, so redesign before adding systems
