# Phase A specification: vertical slice

Phase A delivers a command-line simulation of full seasons for all 120 clubs: fixtures, results, club finances, a minimal player pool and transfer market, playoffs, promotion and relegation. No interface and no owner decisions yet.

## Overview

Phase A is seven modules, a simulation loop and a test suite, about 100 to 150 hours of work. Every later phase plugs into these modules, so the conventions below matter more than speed.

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
    players.py           # module 4: players, talent market, team ratings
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
| `config.toml` | Sheet, Revenue tab, plus match constants | media pool, tier shares, Tier 1 split, parachute option, μ, h, k, player pool and market constants, owner ambition, calendar dates, travel and morale constants |
| `names.toml` | Written by hand | place words, suffixes, nicknames, colors, ground types, block list |
| `state_divisions.csv` | Written by hand | state, tier2_conference, tier3_region |
| `metro_sports.csv` | Written by hand, checked against 2026 franchise locations | metro, nfl, mlb, nba, nhl, p4_college, colleges, note: major-league teams per metro as of 2030 (the Athletics counted in Las Vegas) and Power Four college football programs |

The real club names in the Sheet are dropped; only the markets survive.

**Market model.** Each club's base values come from its tier's reference values, its metro population (2025 Census estimates), its share of that metro and its soccer culture:

```latex
\text{base attendance} = \text{ref}_{tier} \times \left(\frac{\text{metro pop}}{2{,}000{,}000}\right)^{0.35} \times \text{share} \times \text{culture}
```

- **Commercial and other income** use the same form with a beta of 0.5 (0.8 for Tier 1 commercial, where brand power concentrates money) and culture to the power 0.5. Ticket yield uses a beta of 0.1, so big markets charge a little more, and ignores market share and culture: a rival in your metro shrinks your crowd, not your price.
- **Base revenue** = attendance × home games × (ticket yield + per cap) + commercial + other + expected media, where expected media = pool × tier share ÷ clubs in the tier ($22.5M, $2.5M and $0.66M). Merit, broadcast and parachute money average out to this.
- **Squad budget** = expected revenue × (the tier's squad share + owner ambition × the tier's overspend share), where expected revenue is base revenue with ticket yield, commercial and other income moved by the club's standing (module 6 ranges); see module 4. Established winners therefore spend more than newcomers in the same market.
- **Costs** scale with the club's base revenue: cost = cost reference × (base revenue ÷ tier reference revenue)^0.5.
- **Market share** = (club weight ÷ sum of weights in its metro)^0.5, with weights 3, 2 and 1 for Tiers 1, 2 and 3. It is recomputed after every promotion and relegation, so a rival's rise takes some of your market.
- **Competition for attention.** Other major-league teams (NFL, MLB, NBA and NHL) and Power Four college football programs (ACC, Big Ten, Big 12, SEC; 2026 membership) compete for fans and sponsors. Rivals = pro teams + `college_weight` (1.0) × college programs. Attendance and commercial income are multiplied by ((1 + 2) ÷ (1 + rivals))^0.25, so a metro with two rivals is neutral, an empty metro gets 1.32, and New York's ten (nine pro teams plus Rutgers) leave 0.72. Over 50 seasons on two seeds, New York's share of titles went from 50% with no competition, to 14% with pro teams only, to 12% with colleges added; Austin, which had won 6% as an empty metro, stops winning once Texas counts. Title shares with colleges: Philadelphia 21%, Houston 19%, Chicago 18%, New York 12%, Riverside 11%. A stronger effect (gamma 0.40) overshoots. MLS does not exist in this world, so it is not counted.
- **Culture seeds** are hand estimates from 0.5 to 2.0 based on each market's soccer tradition. They stay fixed in Phase A and move in Phase B.
- **Calibration:** tier reference attendance is set so tier averages land near 25,000, 7,500 and 3,000 (references 20,860, 6,950 and 3,550, after the competition factor).

**Owner variation.** At world creation each owner draws an ambition from 0 to 1 (uniform from 0 to 1 in Phase A; a Beta distribution in config), which sets how far past the tier's squad share the owner will spend with equity (module 4). Two clubs with the same market and culture still spend differently.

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
    ambition: float        # owner's appetite to overspend, 0 to 1, fixed in Phase A
    identity: Identity     # from module 2
    cash_cents: int
    attack: float = 0.0    # team rating in ability units, set by module 4
    defense: float = 0.0
    morale: float = 0.0    # travel morale, -1 to +1
    edge: float = 0.0      # operations and chemistry, ability points (module 4)
    pro_teams: int = 0     # NFL, MLB, NBA and NHL teams in the metro (metro_sports.csv)
    college_programs: int = 0   # Power Four college football programs in the metro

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
    players: dict[str, Player]   # every player at home: at clubs and free agents
    next_player_id: int          # running counter, so a player id is never reused
    league_cash_cents: int       # the "league" account that holds the media pool
    rating_offset: dict[int, float]   # tier -> mean attack - mean defense (module 4)
    parachutes: dict[str, list[float]]   # club -> parachute rates still to pay (module 7)
    state_divisions: dict[str, tuple[str, str]]   # state -> (conference, region)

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

## Module 4: players and the talent market

A club is as good as the players it has. Money decides who can sign whom, but the number of good players is fixed: the domestic pool thins out sharply as quality rises, and foreign clubs bid for the best of it. Spending is not the limit; the talent pool is.

Phase A keeps players minimal: a position, an age, a hidden ability and potential, a wage and a contract. System fit, familiarity, attributes, injuries and scouting reports wait for Phase B.

```python
@dataclass
class Player:
    player_id: str
    position: str            # "GK", "DF", "MF", "FW"
    age: int
    ability: int             # hidden current ability, 1-200
    potential: int           # hidden ceiling, ability <= potential <= 200
    home_grown: bool         # False for imports
    club_id: str | None      # a club_id; None = free agent
    wage_cents: int          # annual
    contract_end: int        # last season year of the contract

@dataclass
class TeamRating:
    attack: float            # ability units
    defense: float

def generate_pool(world: World, rng: Generator) -> dict[str, Player]: ...      # world creation
def squad_budget_cents(club: Club, world: World) -> int: ...
def world_wage_cents(ability: int, cfg: dict) -> int: ...
def develop(players: dict[str, Player], rng: Generator, cfg: dict) -> None: ...   # age, grow, decline, retire
def youth_intake(world: World, rng: Generator) -> list[Player]: ...
def foreign_drain(world: World, ledger: list[Entry], rng: Generator) -> list[str]: ...  # ids sold abroad
def domestic_transfers(world: World, ledger: list[Entry], rng: Generator) -> list[tuple[str, str, str]]: ...  # (player, seller, buyer)
def transfer_window(world: World, ledger: list[Entry], rng: Generator) -> None: ...
def best_xi(club: Club, world: World) -> list[Player]: ...
def team_rating(xi: list[Player], cfg: dict) -> TeamRating: ...
def rate_clubs(world: World) -> None: ...                                        # sets club.attack, club.defense
```

**The domestic pool.** At world creation the pool holds `pool_ratio` × roster spots (120 clubs × 25 = 3,000 spots, so about 3,900 players). Each player's potential is drawn from an exponential tail: the number of players at or above ability a falls by a factor of e for every `ability_scale` points above `ability_min`. With a floor of 30 and a scale of 25, about 3,900 players means roughly 240 with potential of 100 or better, 110 at 120, 50 at 140 and 10 at 180. Tier 1 needs 220 starters, so the top flight takes most of the 100-plus players and Tier 2 and Tier 3 fill from the thick middle and bottom of the pool. Ability starts between 60% of potential (age 17) and potential (age 24 and up), positions follow the squad template, ages run 17 to 35.

**Squad budget.** squad budget = expected revenue × (tier squad share + ambition × tier overspend share). Each owner draws an ambition from 0 to 1 at world creation (Beta(1, 1), uniform, in config). Overspend shares are 0.50, 0.90 and 0.35 for Tiers 1, 2 and 3: a Tier 1 owner spends 55% to 105% of revenue, so a few big spenders pull away, and an all-in Tier 2 owner spends 125%, as Championship owners do, covering the loss with equity. This replaces the spending multiplier.

*Replaced in Phase B, BM.1: the squad budget is expected revenue − fixed costs − travel + the owner figure, with a floor, and ambition is retired (docs/phase_b_spec.md, BM: Squad budget). Fixed costs now scale at `cost_elasticity` 1.0.*

**World prices.** A player's world wage doubles every `world_wage_doubling` ability points: world wage = `world_wage_ref` × 2^((ability − 150) ÷ doubling). With $1.0M at 150 and doubling every 12 points, ability 126 earns $250k abroad, 174 earns $4M and 198 earns $16M. Domestic minimum wages are $90k, $40k and $20k by tier.

**The summer window** runs every July 1, in this order:

1. **Develop.** Everyone ages a year. Players under the peak age close `growth_rate` of the gap to potential, plus noise. Players over the decline age lose `decline_per_year`, plus noise. Players retire with rising probability from age 33; none play past 37.
2. **Youth intake.** New 17-year-olds enter the free-agent pool, enough to keep the pool near `pool_ratio` × roster spots. Their potential comes from the same exponential tail.
3. **Expiry.** Players whose contract ended become free agents.
4. **Foreign drain.** Every home-grown player at or above `drain_min_ability` gets a world offer at his world wage. He stays only for at least world wage ÷ `home_preference`. His club keeps him if that is no more than `max_wage_share` of its squad budget; otherwise he is sold abroad and the club books a fee of `sale_fee_multiple` × world wage (`TRANSFER` income). A free agent above the threshold leaves unless a club with an open slot at his position could pay it.
4b. **Domestic transfers.** Clubs act in rounds, in order of squad budget (highest first, ties by club_id), one purchase per club per round, until a round has no purchase or every club has made `max_buys_per_window`. On its turn a club looks at every player under contract at a club with a smaller squad budget and picks the one with the largest edge, where edge = perceived ability − the ability of the club's weakest starter at his position. It buys him if:
   - the edge is at least `transfer_min_edge`;
   - his asking wage at the buyer is no more than `max_wage_share` of its budget, and the buyer can still cover its squad at asking wages;
   - the fee, `transfer_fee_multiple` × his asking wage at the buyer, keeps the club's fees this window within `transfer_budget_share` × its squad budget;
   - the player agrees: the buyer is in the same or a higher tier, or its asking wage is at least his current wage.

   The fee posts twice as `TRANSFER`: out of the buyer's cash and into the seller's. The player's contract restarts at the buyer for 1 to 4 years. The buyer releases the lowest-ability player at that position to the free-agent pool, so its squad stays at 25; the seller fills the hole in the domestic market. Imports can be bought and sold the same way. This is how talent rises: without it, a club can only add players into open places, so rich clubs with full squads stop buying, and good young players stay at the small clubs that signed them.
5. **Domestic market.** Clubs fill their squads in rounds. Each round, every club with an open slot, in order of remaining budget per open slot (highest first, ties by club_id), signs the best free agent it can see at a position it needs, if his asking wage is no more than `max_wage_share` of its budget and it can still pay the minimum wage for its other open slots. Asking wage = max(the club's minimum wage, world wage ÷ `home_preference`). A club sees ability with scouting error: perceived ability = ability + Normal(0, `scout_sd`), drawn once per club and player each window. Contracts run 1 to 4 years.
6. **Imports.** Instead of a domestic player, a club may sign an import of any ability at world wage × `import_premium`, up to its tier's `import_slots` (6, 2 and 1). Imports are generated on signing, so the world's supply is unlimited but the slots are not.
7. **Fill.** A club that cannot afford anyone signs the best free agents willing to take its minimum wage. Every club ends the window with a full squad of 25.
8. **Wages settle.** Each club's wages are scaled up, in proportion to each player's asking wage, until its wage bill equals its squad budget. This stands in for clubs bidding against each other for scarce players: more money raises wages, not quality. Phase A resets wages every window; contracts only decide who is free to move. *Replaced in Phase B wave BM (docs/phase_b_spec.md, BM: the market): wages are what players accept, and the budget is a ceiling.*

*Replaced in Phase B, BM.3: window steps 4, 4b, 5, 6 and 8 are replaced by the deferred-acceptance market, and wages are locked (docs/phase_b_spec.md, BM: Offers and choice).*

**Team rating.** The best XI is the highest-ability players that fill the formation (1 GK, 4 DF, 4 MF, 2 FW). Units combine with the design doc's CES rule, R = (Σ w·x^ρ)^(1/ρ) with equal weights: forwards with ρ = 4 (stars carry an attack), defenders with ρ = −2 (the weakest link costs you), midfielders with ρ = 1. Defense unit = 0.65 × back four + 0.35 × goalkeeper. Then attack = 0.6 × forwards + 0.4 × midfield, defense = 0.6 × defense unit + 0.4 × midfield. Ratings are recomputed after every window.

**Worked example.** A Tier 1 club fields forwards of 150 and 120: CES with ρ = 4 gives ((150⁴ + 120⁴) ÷ 2)^(1/4) ≈ 137, closer to the star than the average of 135. Its back four of 125, 120, 118 and 95 with ρ = −2 gives about 112, pulled down by the 95; the plain average is 115. A 130 goalkeeper makes the defense unit 0.65 × 112.5 + 0.35 × 130 ≈ 119.

**Implementation decisions (step 5).**

- **World creation.** `load_world` generates the pool `[world].history_years` (20) years before season 1, runs `opening_market` (steps 5 to 8 only), then runs 20 full transfer windows off-screen, then `rate_clubs`, then sets opening cash. The off-screen history lets aging, intake and drain settle the pool, which a freshly generated pool overstates: without it, home-grown players of 140+ fell from 34 to 8 over the first 15 seasons. History's money is discarded; the world's year counter starts at the start year. Player ids come from `World.next_player_id`, a running counter, so an id is never reused.
- **Pool clubs.** Tier 4 pool clubs sit out the window. A club that drops into the pool releases its squad (module 7).
- **Market accounting.** During the market every contracted player counts at his asking wage for his club. Step 8 scales the squad's asking wages up or down to exactly the budget, never below the minimum wage, so a relegated club's bill also equals its new budget.
- **Needs.** A club shops for open starting-XI places (the formation) before bench places.
- **Imports.** On each pick with an import slot left, the club works out the best import it can afford: the highest ability whose world wage × `import_premium` fits under `max_wage_share` of budget and the minimums for its other open slots. It signs that import, at the starting position where its best domestic option is weakest, if the import beats the best domestic free agent it can see and afford. Imports are `import_age` years old, with potential equal to ability.
- **Fill.** If no free agent at a position will take the minimum wage, the club signs the cheapest asking one there.
- **Details.** Ages at creation are uniform from 17 to 35. Potential = 30 + Exponential(25), capped at 200. Positions split exactly by the template. Develop uses the new age; retirement chance = `retire_prob_per_year` × (age − 32) from 33, and everyone retires after 37. Contracts run a uniform 1 to 4 years and expire when `contract_end` < `season_year`. The youth intake tops up the home-grown pool, with positions going where it is short of the template.

**Implementation decisions (step 8b).**

- **Pick.** A club buys the player with the largest edge among those who meet all four conditions (ties by player_id); it skips its turn only when nobody qualifies. An empty starting place counts as a weakest starter of ability 0. A club sees its own players' true ability; scouting error for each target is drawn once per club and player at the start of step 4b.
- **Once per window.** A player bought in step 4b cannot be bought again until the next window, and a player released in step 4b goes to step 5 as a free agent.
- **Release.** The buyer releases its lowest-ability player at the position (ties by player_id) only if that position is full; otherwise the purchase fills the open place.
- **Covering the squad.** Allowed if the asking wages of the squad after the swap, plus the buyer's minimum wage for each place still open, come within its squad budget.
- **Imports.** A buyer may not take on an import beyond its tier's `import_slots`, counting an import it releases.
- **Cash.** Fees post on the window day; a buyer can go below zero until that day's owner cover.

**Promoted and relegated clubs.** Squads carry over. A promoted club arrives with its old players and a bigger budget, so it improves through the next windows instead of overnight. A relegated club keeps its squad on a smaller wage bill and loses its best players over a season or two: to foreign clubs when it can no longer match their offers, and to richer domestic clubs as contracts run out.

## Module 5: Poisson match model

Each match draws two scores from Poisson distributions whose means come from one side's attack against the other side's defense.

```latex
\lambda_{home} = \exp\big(\mu + h + k(A_{home} - D_{away} - o)\big) \qquad \lambda_{away} = \exp\big(\mu + k(A_{away} - D_{home} - o)\big)
```

```python
def expected_goals(home: Club, away: Club, cfg: dict, *,
                   away_penalty: float = 0.0, offset: float = 0.0) -> tuple[float, float]: ...   # cfg = whole config
def match_offset(home: Club, away: Club, world: World) -> float: ...   # o: tier offset, or mean of two
def play_match(fx: Fixture, world: World, rng: Generator) -> Fixture: ...       # a scored copy of fx
def play_knockout(fx: Fixture, world: World, rng: Generator, *,
                  first_leg: Fixture | None = None) -> str: ...                 # returns the winner's id
```

A and D are the match ratings in ability units: the team's attack and defense, minus the away side's travel fatigue penalty, plus the morale bonus (module 6), plus the club's edge (below). Attack runs 20 to 30 points above defense by construction (the CES shapes and goalkeeper weight), which would add 0.2 to 0.3 to every scoring rate, so the formula subtracts the tier's offset, mean attack minus mean defense, from every A − D (the mean of the two tiers' offsets in a cross-tier tie). `rate_clubs` stores it in `World.rating_offset` after every window. k = 0.018 per ability point, so a 10-point edge in attack over the other side's defense lifts expected goals about 20%.

**Club edge.** Each club carries an edge in ability points, added to attack and defense in every match. It stands in for what Phase B models directly: operations, coaching, chemistry, familiarity and tactics. Every window it is redrawn as edge = `persistence` × last edge + a shock, so its long-run spread is `sd` (4 points) and about 60% carries into the next season. A well-run small club can ride a good edge to the top four for a season or two; it fades unless the club turns it into better players. Calibration target: a club in the bottom half of Tier 1 budgets finishes in the top four about once every three to five seasons.

**Travel in the match.** `play_match` works out the away side's penalty itself: great-circle miles between the grounds, time zones crossed, the away club's tier default plan, then `trip_fatigue` (module 6 helpers `great_circle_miles`, `time_zone`, `default_plan`, `trip_fatigue`).

**Knockout legs.** The caller plays each leg with `play_match`, then calls `play_knockout` on the played match, or on the second leg with `first_leg=`. It returns the winner on goals or aggregate. A tie goes to penalties at the second leg's ground. There is no away-goals rule.

**Knockout ties.** Phase A has no extra time. A tied knockout match or aggregate goes to penalties, won by the home side with probability 0.5 + 0.005 × (difference in average of attack and defense), held between 0.4 and 0.6.

**Worked example.** Two evenly matched clubs meet: λ home = e^0.44 ≈ 1.55 and λ away = e^0.18 ≈ 1.20, so about 2.75 goals. A club rated 125 in attack and defense hosting one rated 100, both with zero edge: λ home = e^(0.44 + 0.45) ≈ 2.44 and λ away = e^(0.18 − 0.45) ≈ 0.76.

## Module 6: finance ticks and the ledger

Every dollar moves through one function, `post`, which writes a ledger entry and changes cash in the same step. Nothing else may touch `cash_cents`.

```python
class Cat(StrEnum):
    MATCHDAY = "matchday"; MEDIA = "media"; MERIT = "merit"; BROADCAST = "broadcast"
    PARACHUTE = "parachute"; GRASSROOTS = "grassroots"
    COMMERCIAL = "commercial"; OTHER = "other"; SQUAD = "squad"; OPS = "ops"
    ACADEMY = "academy"; STADIUM = "stadium"; MATCHDAY_COST = "matchday_cost"; TRAVEL = "travel"
    ADMIN = "admin"; OWNER_EQUITY = "owner_equity"; TRANSFER = "transfer"

@dataclass(frozen=True)
class Entry:
    day: date
    account: str      # a club_id, or "league" for the media pool
    cat: Cat
    cents: int        # positive in, negative out
    memo: str

def post(world: World, ledger: list[Entry], account: str, day: date, cat: Cat, cents: int, memo: str) -> None: ...
def attendance(club: Club, world: World, form: float, table_score: float) -> int: ...
def form_index(points: list[int], tier_avg_ppg: float, cfg: dict) -> float: ...   # clamp(ppg - tier avg, -1, 1)
def table_score(position: int, clubs: int) -> float: ...

# The ticks the simulation loop calls (all post through `post`):
def deposit_media(world: World, ledger: list[Entry], day: date) -> None: ...      # July 1: pool into "league"
def monthly_income(world: World, ledger: list[Entry], day: date) -> None: ...     # commercial, other, media
def weekly_costs(world: World, ledger: list[Entry], day: date) -> None: ...       # wages, fixed costs; morale decay
def home_gate(fx: Fixture, world: World, ledger: list[Entry], form: float, table_score: float) -> None: ...
def away_trip(fx: Fixture, world: World, ledger: list[Entry]) -> None: ...        # travel cost, morale step
def cover_negative_cash(world: World, ledger: list[Entry], day: date) -> None: ...
```

**Implementation decisions (step 6).** `World.league_cash_cents` holds the league account. The caller works out form and table score from the season so far; the tier average is this season's average points per game to date, and form is 0 before any match. Each 1st of the month every league club gets its equal media share ÷ 12 (Tier 1: the equal half of its share; Tiers 2 and 3: the whole tier share), with June paying the remainder so each club's season total is exact. Every other posting is rounded to whole cents on its own. Comfort counts the hotel only for an overnight stay. Morale decays 10% each Monday and is clamped to −1..1. Tier 4 pool clubs have no ticks.

| Event | When | Entries |
|---|---|---|
| Home match | Match date | Matchday revenue = attendance × (ticket yield + per cap); matchday cost = 25% of it |
| Weekly costs | Every Monday | Squad (the sum of current wages), operations, academy, stadium fixed and admin, each annual cost ÷ 52 |
| Monthly income | 1st of each month | Commercial and other, each annual ÷ 12; media equal share ÷ 12 from the league account |
| Transfer window | July 1 | Fees for players sold abroad (`TRANSFER`, income) |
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
def trip_cost_cents(miles: float, plan: TripPlan, tier: TierRef, cfg: dict) -> int: ...   # cfg = [travel]
def trip_fatigue(miles: float, zones: int, plan: TripPlan, cfg: dict) -> float: ...
def comfort(plan: TripPlan, cfg: dict) -> int: ...
def great_circle_miles(lat1: float, lon1: float, lat2: float, lon2: float, cfg: dict) -> float: ...
def time_zone(lon: float, cfg: dict) -> int: ...
```

**Fatigue and morale in the match model.** Hours = miles ÷ 50 by bus, 3.5 + miles ÷ 450 by commercial, 1 + miles ÷ 480 by charter. F = mode factor (bus 1.0, commercial 0.7, charter 0.4) × hours × rest factor (1, 0.5 or 0.25 by nights) + time zones × zone factor (1, 0.5 or 0), plus 2 for a match-day trip over four hours. The away club's attack and defense for that match drop by min(4, 0.32 × F) ability points. Each club carries a team morale between −1 and +1: each trip adds 0.03 × (comfort − tier expectation of 3, 2 or 1), it drifts 10% a week toward 0, and it adds 2 × morale ability points to attack and defense in every match. Time zones come from each club's longitude in Phase A (Eastern east of −87.5, Central to −101, Mountain to −114.5, Pacific beyond).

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

**The indexes.** Form is points per game over the last five matches against the tier average, held between −1 and +1. Table position scores 1 − 2 × (position − 1) ÷ (clubs − 1), so first is +1 and last is −1. Club standing carries momentum: standing = 0.6 × last season's finish score + 0.4 × the previous standing. A promoted club's finish score is −0.5 and a relegated club's is +0.5: a promoted club arrives as a newcomer near the bottom of its new tier's pricing and sponsor range, and a relegated club arrives as one of the biggest names in the tier below.

**Worked example.** A Tier 2 club with base attendance 7,000 (range 70% to 125%, so 4,900 to 8,750) in good form and third in its conference has p = 0.5 × 0.6 + 0.5 × 0.76 = 0.68, so it draws 7,000 + 0.68 × 1,750 = 8,190. On a five-match losing run in 15th, p = 0.5 × (−1) + 0.5 × (−0.65) = −0.82, and it draws 7,000 − 0.82 × 2,100 ≈ 5,280. Phase B replaces attendance with the fan base model, which keeps these ranges as its bounds.

**The league account.** The media pool is deposited into a `league` account at the start of each season and paid out from it, so the pool's money can be checked to the cent. Broadcast shares are split equally in Phase A because there are no TV picks yet.

## Module 7: season-end pass

The season-end pass turns results into tables, plays the playoffs, moves clubs between tiers, pays out the media pool and resets the world for next season.

```python
def standings(fixtures: list[Fixture], league: League, rng: Generator) -> list[Row]: ...
def title_playoff(table: list[Row], world: World, rng: Generator) -> PlayoffResult: ...
def promotion_playoffs(world: World, tables: dict, rng: Generator) -> PlayoffResult: ...
def move_clubs(world: World, tables: dict, playoffs: PlayoffResult, rng: Generator) -> Movement: ...
def settle_media(world: World, ledger: list[Entry], tables: dict, season_pool: list[str]) -> None: ...
def roll_over(world: World, ledger: list[Entry], rng: Generator) -> None: ...   # new year, window, re-rate, rebuild schedule
```

**Tiebreakers.** Points, then goal difference, goals scored, points between the tied clubs, and finally a seeded draw.

| Tier | Playoffs | Up | Down |
|---|---|---|---|
| 1 | Top 8: two-leg quarterfinals, single-match semifinals and final at the higher seed | n/a | 19th and 20th; 18th plays the Tier 2 playoff winner over two legs |
| 2 | 2nd-5th in each conference: single-match semifinals and conference finals at the higher seed, then a final between conference winners | Both conference winners, plus the playoff winner if it beats Tier 1's 18th | Bottom 2 in each conference |
| 3 | None in Phase A | The four division winners | Bottom club in each division |

**Tier 4 pool.** Phase A keeps Tier 4 abstract: a pool of dormant clubs holds Tier 3's relegated clubs plus eight generated clubs in unserved markets. Each season four pool clubs rise, one per Tier 3 region where possible, picked by a seeded lottery weighted by squad strength (average of attack and defense). A club that drops into the pool releases its squad to free agents; a rising pool club gets a squad of 25 from the free-agent pool in the next window.

**Reassigning divisions.** Clubs entering Tier 2 join East or West, and clubs entering Tier 3 join a region, by `state_divisions.csv`. If a conference or division ends up over size, the club in it closest (by lat and lon) to the average location of an undersized division moves there.

**Settlement and rollover.** On June 1 the pass pays Tier 1 merit and broadcast shares, starts parachute payments for relegated clubs, records the season's results, then advances the year, runs the transfer window (module 4), re-rates every club and builds the next schedule.

**Implementation decisions (step 7).**
- **Pool data.** The eight generated pool clubs live in `data/pool_clubs.csv` (tier 4, division `Pool`, market share 0; populations approximate). They load at the weakest Tier 3 rating, with no opening cash and no players. `World.tier4_pool` lists every tier 4 club.
- **World fields.** `World.state_divisions` (state → conference, region) is read from `state_divisions.csv`; `World.parachutes` (club id → remaining rates) holds queued parachute payments.
- **Playoffs.** The playoff functions play their own fixtures (dates from `[playoffs]`) and return them in `PlayoffResult.fixtures`; they post no money. The Tier 2 final host is the better league position, then points, goal difference, goals, then a seeded draw. The Tier 1 vs Tier 2 tie has the Tier 2 club host leg 1 and Tier 1's 18th host leg 2; `PlayoffResult.winner_id` is the tie winner. Movement counts live in `[movement]`.
- **Lottery.** One pool club per Tier 3 region in config order, weighted by (attack + defense) / 2, then any remaining picks from the whole pool. It draws before this season's Tier 3 relegations join the pool.
- **Standing.** 0.6 × finish + 0.4 × old, where finish is the table score, +0.5 if promoted, −0.5 if relegated.
- **Settlement.** Parachutes are paid the June after relegation as rate × the Tier 1 equal share, and stop when the club returns to Tier 1. The merit pot is what remains in the league account after broadcast, grassroots and parachutes, split 20..1 in exact cents; broadcast is equal. The grassroots share goes equally to the clubs that spent the season in the Tier 4 pool, including those promoted out of it that day and not those relegated into it: the clock takes `season_pool` from `world.tier4_pool` before `move_clubs` and passes it to `settle_media` (a signature change, made after playtesting found the fund going to the newly relegated). The league account ends at exactly 0.
- **Rollover.** `roll_over` advances the year, recomputes market shares (pool clubs weigh 0) and runs the transfer window, which re-rates clubs. `sim.py` builds the next schedule.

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
    roll_over(world, ledger, rng)                    # includes the July 1 transfer window
    return result
```

**Command line.** `python run.py --seed 42 --seasons 10 --start 2030` simulates ten seasons and prints, for each season:

- the final Tier 1 table and the title playoff bracket
- the top three of every Tier 2 and Tier 3 league
- every club promoted and relegated, with its new division
- league-wide finance lines: total revenue by tier, owner cash injections, the five most and least profitable clubs

It also writes `out/standings.csv`, `out/fixtures.csv` and `out/ledger_summary.csv` for analysis in pandas or Excel, and saves the world to `out/world.sqlite`.

**Speed target.** Ten seasons in under 30 seconds on a laptop. Phase A plays about 2,000 matches and 40,000 ledger entries a season, well within that.

**Implementation decisions (step 8).**
- **The loop.** `run_season` builds the season's schedule, deposits the media pool on July 1, then runs each day in order: monthly income (1st), weekly costs (Monday), the day's league matches in fixture-id order (play, home gate, away trip), owner cover. On the first `[playoffs]` date it builds the final tables with `standings` and plays both playoffs; playoff matches post no gate, travel or morale. On June 1 (after that day's monthly income) it runs `move_clubs` then `settle_media`. After June 30 it calls `roll_over`. One generator drives world creation and every season.
- **Gate inputs.** Before each home match the gate uses the league position by points, goal difference, goals and then club id (no draw, so it never consumes the rng), and form against this season's tier average points per game to date. Same-day results count from the next day.
- **SeasonResult.** Holds the tables, both playoff results (`"title"`, `"promotion"`), movement and the league fixtures played, plus the end state after rollover: every club's cash, league cash, the count and sum of the season's ledger entries and a digest of every player's club, ability, potential, wage and contract. `result_hash` is a SHA-256 of all of it, for invariant 10.
- **Reports.** Revenue counts positive matchday, media, merit, broadcast, parachute, grassroots, commercial, other and transfer entries; profit is every entry but owner equity. A ledger entry belongs to the season its date falls in, and a club to the tier of the table it played in that season (else Tier 4). `[report]` sets how many lower-league clubs and profit rows to show. `standings.csv` adds each mover's new tier and division; `fixtures.csv` includes playoff matches with a competition column; `ledger_summary.csv` sums by season, account and category; `world.sqlite` holds meta, clubs, leagues and players at the end of the run.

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
| 9 | Squads are legal | Every club has 25 players matching the template, no more imports than its tier allows, and attack and defense between 1 and 200 |
| 10 | Same seed, same world | Two runs with one seed produce identical result hashes |
| 11 | Every player in one place | Each player is at exactly one club or in the free-agent pool; players sold abroad or retired leave the world |
| 12 | Wage bills match budgets | After each window, every club's wage bill equals its squad budget, unless minimum wages force it above |
| 13 | Domestic fees net to zero | Every window, domestic transfer fees paid equal fees received, to the cent; every bought player starts the next season at his buyer |

### Calibration (50 seasons, ranges)

| Check | Target range |
|---|---|
| Goals per match | 2.7 to 3.0 |
| Home win / draw / away win | 44-50% / 22-28% / 25-31% |
| Spending rank vs finishing rank (Spearman) | 0.6 to 0.8 in Tier 1 |
| Tier 1 squad budgets, top ÷ bottom | 4 to 5 |
| Tier 1 side wins the promotion playoff | 70% to 85% (Bundesliga, about 78% since 2008/09) |
| Tier 2 squad spending ÷ revenue | 80% to 100% |
| Expected goals, best vs worst Tier 1 side at a neutral ground | a ratio of about 3 to 1 |
| Different Tier 1 champions per decade | 4 or more |
| Promoted clubs relegated straight back | 10% to 30% (big-metro clubs that win promotion are meant to stay if they have the resources) |
| Home-grown players of 120+ playing in Tier 1 | 70% or more |
| Tier 1 squad budget vs team strength (Spearman) | 0.6 or more |
| Owner cash injections | Some every season, concentrated in median and small clubs |
| Bottom-half-budget clubs in the Tier 1 top four | about 0.2 to 0.35 a season |

## Build order and the gate

Build in this order, one module per session with Claude Code, committing when its tests pass. The season-end pass is the hardest piece, so it gets the most time.

| Step | Work | Hours |
|---|---|---|
| 1 | Repository, `config.toml`, save clubs.csv, tiers.csv and state_divisions.csv in data/ (done) | 4-6 |
| 2 | `world.py` with validation and tests (done) | 6-10 |
| 3 | `identity.py` and `names.toml` (done) | 6-10 |
| 4 | `schedule.py` with invariants 3 and 4 (done) | 8-12 |
| 5 | `players.py`: pool, development, window, team ratings, invariants 9, 11 and 12 (done) | 30-40 |
| 5b | `match.py` (done) | 4-6 |
| 6 | `finance.py` with invariants 1 and 2 (done) | 10-15 |
| 7 | `season.py` with invariants 5 to 8 (done) | 15-25 |
| 8 | `sim.py`, `report.py`, `run.py`, invariant 10 (done) | 8-12 |
| 8b | `players.py`: domestic transfers (window step 4b), invariant 13 (done) | 6-10 |
| 9 | 50-season calibration runs and tuning (done) | 6-10 |
| | **Total** | **103-156** |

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

- [x] All thirteen invariants pass for 50 seasons with three different seeds
- [x] Every calibration check lands in range
- [x] Ten seasons run in under 30 seconds
- [ ] Read one full season's printout start to finish and write down what was interesting and what was flat: title races, promotion fights, a club's rise or collapse
- [ ] Decide: the slice is worth following, so start Phase B; or it isn't, so redesign before adding systems
