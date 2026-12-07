# Open Pyramid

A management sim set in an alternate-history United States where soccer grew up with an open pyramid: 120 clubs across three national tiers plus a grassroots pool, full promotion and relegation, and a shared media pool. You play the owner. The coach picks the tactics; you run the club, the stadium, the money and the market.

No real clubs. Every club is generated from a real metro market, with its population, location and soccer culture.

## The world

| Tier | Clubs | Format | Moves |
|---|---|---|---|
| 1 | 20, one national league | 38 games, top-8 title playoff | Bottom 2 down; 18th plays the Tier 2 playoff winner |
| 2 | 36, East and West conferences of 18 | 34 games, playoff for 2nd to 5th | Both conference winners up plus the playoff winner if it wins; bottom 2 of each conference down |
| 3 | 64, four regions of 16 | 30 games | Region winners up, bottom club of each region down |
| 4 | Abstract pool | Lottery | Four clubs rise each season |

Seasons run July to May with a winter break from December 15 to February 7.

## Status

Phase A, step 1 done: repository, data files and module stubs. Nothing simulates yet.

| Phase | What it adds | Estimate |
|---|---|---|
| A | Command-line season sim: fixtures, Poisson results, club finances, playoffs, promotion and relegation | 60-100 h |
| B | Players, team strength, owner decisions (business levers, operations, travel), fan base and culture | 180-250 h |
| C | Market data layer, long-run world history, polish | 70-110 h |

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
```

Today `tests/test_data.py` passes and the ten invariant tests in `tests/test_invariants.py` fail on purpose. Each turns green when its module is built.

## Repository

```text
data/       clubs.csv, tiers.csv, state_divisions.csv, config.toml, names.toml
docs/       phase_a_spec.md (build spec), design_doc.md (full game design)
pyramid/    one module per spec section, signatures written, bodies stubbed
tests/      data-shape tests and invariant placeholders
run.py      command-line entry point
CLAUDE.md   rules for AI-assisted sessions
```

## Phase A build order

Build one step per session. Commit when its tests pass.

| Step | Work | Hours |
|---|---|---|
| 1 | Repository, `config.toml`, data files | 4-6 (done) |
| 2 | `world.py` with validation and tests | 6-10 |
| 3 | `identity.py` and `names.toml` | 6-10 |
| 4 | `schedule.py` with invariants 3 and 4 | 8-12 |
| 5 | `ratings.py` and `match.py` (invariant 9) | 6-10 |
| 6 | `finance.py` with invariants 1 and 2 | 10-15 |
| 7 | `season.py` with invariants 5 to 8 | 15-25 |
| 8 | `sim.py`, `report.py`, `run.py`, invariant 10 | 8-12 |
| 9 | 50-season calibration runs and tuning | 6-10 |

## Prompt template for each step

```text
Read docs/phase_a_spec.md, section "<module name>".
Implement pyramid/<file>.py exactly to that section's signatures and rules.
Read constants from config.toml; add none to the code.
Write tests/test_<file>.py covering <invariant numbers> and the rules in the section.
Do not change any other module. If the spec is unclear, stop and ask instead of guessing.
Run pytest and show me the results.
```

## The Phase A gate

- [ ] All ten invariants pass for 50 seasons with three different seeds
- [ ] Every calibration check lands in range (goals 2.7-3.0 a match, home/draw/away 44-50 / 22-28 / 25-31%, spend-finish Spearman 0.6-0.8, 4+ champions a decade, 30-50% of promoted clubs go straight back down)
- [ ] Ten seasons run in under 30 seconds
- [ ] Read one full season's printout and note what was interesting and what was flat
- [ ] Decide: start Phase B, or redesign first
