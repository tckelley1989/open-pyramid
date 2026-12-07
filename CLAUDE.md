# Open Pyramid: rules for AI-assisted work

The spec is the source of truth: `docs/phase_a_spec.md` for Phase A, `docs/phase_b_spec.md` for Phase B, `docs/design_doc.md` for everything later. The repo copies are the only full specs; write implementation decisions there and nowhere else.
Build one step per session, in the spec's build order. Phase A is done and calibrated: its tests and invariants must keep passing. Commit when its tests pass.

## Hard rules

- Money is integer cents. Never a float in the ledger or in `cash_cents`.
- Only `finance.post` changes `cash_cents`. Only the clock (`sim.py` and `game.py`) mutates the world.
- One seeded `numpy.random.Generator` is passed into every function that draws. Never `random`, never `np.random.<func>` globals, never iterate a set or dict where order affects a draw.
- Every constant lives in `data/config.toml` or `data/tiers.csv`. No magic numbers in code. If a needed constant is missing, add it to config and say so.
- Signatures in `pyramid/` match the spec. Do not change a signature or another module without asking.
- If the spec is unclear or contradicts itself, stop and ask. Do not guess.
- No real club names (check `[blocklist]` in `data/names.toml`). No Canada, no women's leagues in version one.

## Tests

- `pytest` runs everything. `tests/test_data.py` checks the input files and must always pass.
- `tests/test_invariants.py` holds the thirteen invariants: real tests once their module is built, placeholders that fail on purpose until then. Replace each with a real test when its module is built; never delete or skip one to get green.
- Run `pytest -q` and show the result at the end of every session.
- Before opening a pull request that can change results, run `python tools/calibrate.py` and paste its table into the pull request. A miss is not a failure by itself, but say why it happens or what you changed to fix it.
- Tests share built worlds through a cache in `tests/conftest.py`. A test that needs many worlds but not their history should copy `data/` to a temp folder with `history_years = 0`, as `test_ambition_mean_matches_beta` does.

## Style

- Python 3.12, dataclasses, type hints on every public function.
- Short docstrings that say what, not how.
