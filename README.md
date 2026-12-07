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

Phase A is built and calibrated. Phase B wave B0 is built: decision points, saves and the Streamlit interface, with the season budget and travel policy decisions (see `docs/phase_b_spec.md`). Waves B1 to B4 are next.

| Phase | What it adds | Estimate |
|---|---|---|
| A | Command-line season sim: fixtures, a minimal player pool and talent market, Poisson results, club finances, playoffs, promotion and relegation | 100-150 h |
| B | Players, team strength, owner decisions (business levers, operations, travel), fan base and culture | 180-250 h |
| C | Market data layer, long-run world history, polish | 70-110 h |

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
streamlit run app.py      # play: pick a club, advance, decide, save
```

All 499 tests pass, including the thirteen Phase A invariants and Phase B invariants 14 to 16.

## Repository

```text
data/       clubs.csv, tiers.csv, state_divisions.csv, config.toml, names.toml
docs/       phase_a_spec.md (build spec), design_doc.md (full game design)
pyramid/    one module per spec section, signatures written, bodies stubbed
tests/      data-shape tests and invariant placeholders
run.py      command-line entry point
app.py      the Streamlit game (Phase B)
CLAUDE.md   rules for AI-assisted sessions
```

## Tools

| Command | What it does |
|---|---|
| `pytest -q` | All tests, about 2 to 3 minutes |
| `python tools/calibrate.py` | 2 seeds x 30 seasons against the calibration targets in `tools/calibration_targets.toml` (about 45 s); `--quick` for 10 seasons, `--seeds 42 7 11 --seasons 50` for the full check |
| `python run.py --seed 42 --seasons 10` | Print ten seasons and write `out/` |
| `python tools/build_sandbox.py` | Rebuild the sandbox's pre-run worlds into `sandbox/worlds/` |
| `python tools/playtest.py -h` | Play from the command line, one command at a time, for AI playtesters; the game lives in a pickle file and every command is logged |
| `python tools/bots.py` | Scripted owner strategies (max and min budget, bus everywhere, luxury travel, push when close) on identical copies of the same clubs; prints a Markdown comparison |

AI playtest reports go in `playtest/reports/`, one per persona.

Every pull request runs the tests and a quick calibration on GitHub (`.github/workflows/ci.yml`); the calibration table appears in the run's summary.

## Phase A build order

Build one step per session. Commit when its tests pass.

| Step | Work | Hours |
|---|---|---|
| 1 | Repository, `config.toml`, data files | 4-6 (done) |
| 2 | `world.py` with validation and tests | 6-10 (done) |
| 3 | `identity.py` and `names.toml` | 6-10 (done) |
| 4 | `schedule.py` with invariants 3 and 4 | 8-12 (done) |
| 5 | `players.py`: pool, development, window, team ratings, invariants 9, 11 and 12 | 30-40 (done) |
| 5b | `match.py` | 4-6 (done) |
| 6 | `finance.py` with invariants 1 and 2 | 10-15 (done) |
| 7 | `season.py` with invariants 5 to 8 | 15-25 (done) |
| 8 | `sim.py`, `report.py`, `run.py`, invariant 10 | 8-12 (done) |
| 8b | `players.py`: domestic transfers (window step 4b), invariant 13 | 6-10 (done) |
| 9 | 50-season calibration runs and tuning | 6-10 (done) |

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

- [ ] All thirteen invariants pass for 50 seasons with three different seeds
- [ ] Every calibration check lands in range (goals 2.7-3.0 a match, home/draw/away 44-50 / 22-28 / 25-31%, spend-finish Spearman 0.6-0.8, 4+ champions a decade, 30-50% of promoted clubs go straight back down, Tier 1 wins 70-85% of promotion playoffs, Tier 1 budgets 4-5x top to bottom)
- [ ] Ten seasons run in under 30 seconds
- [ ] Read one full season's printout and note what was interesting and what was flat
- [ ] Decide: start Phase B, or redesign first

## Hosted play (Streamlit Community Cloud)

Deploy `app.py` from this repository with Python 3.12, and add a secret in the app's settings:

```toml
save_key = "a long random string, at least 32 characters"
```

With the key set, each visitor's game lives in their browser tab and they keep it by downloading a signed `.opsave` file, then uploading it later. The server keeps no saves, and it loads only files it signed. Without the key the app runs in local mode and writes `saves/open_pyramid.sqlite`, which you do not want on a shared server.
