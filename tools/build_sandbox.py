"""Rebuild the sandbox's pre-run worlds from the current code.

    python tools/build_sandbox.py                 # worlds 42, 7, 2026, 50 seasons each
    python tools/build_sandbox.py --seeds 42 --seasons 20

Writes sandbox/worlds/seed<N>.json next to sandbox/index.html. Publish the sandbox folder
(index.html plus worlds/) as the artifact; the JSON files are build output and not committed.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pyramid.players import best_xi  # noqa: E402
from pyramid.sim import run_season  # noqa: E402
from pyramid.world import load_world, squad_budget_cents  # noqa: E402

REV = {"matchday", "media", "merit", "broadcast", "parachute", "commercial", "other"}


def club_row(c, w) -> list:
    return [c.tier, c.division, round(c.attack, 1), round(c.defense, 1), round(c.edge, 1),
            round(squad_budget_cents(c, w) / 1e8, 1) if c.tier <= 3 else 0,
            round(c.cash_cents / 1e8, 1), round(c.standing, 2)]


def xi_all(w) -> dict:
    return {c.club_id: [[p.position, p.ability, int(p.home_grown), p.age, p.name] for p in best_xi(c, w)]
            for c in w.clubs.values() if c.tier <= 3 and c.identity}


def season(res, ledger, w) -> dict:
    fin = defaultdict(lambda: {"rev": 0, "squad": 0, "cost": 0, "owner": 0, "fees": 0})
    for e in ledger:
        if e.account not in w.clubs:
            continue
        f, cat = fin[e.account], str(e.cat)
        if cat == "owner_equity":
            f["owner"] += e.cents
        elif cat == "transfer":
            f["fees"] += e.cents
        elif cat in REV:
            f["rev"] += e.cents
        elif cat == "squad":
            f["squad"] -= e.cents
        else:
            f["cost"] -= e.cents
    return {
        "year": res.season_year,
        "tables": [{"tier": t, "div": d, "rows": [[r.club_id, r.played, r.won, r.drawn, r.lost,
                                                   r.goals_for, r.goals_against, r.points] for r in rows]}
                   for (t, d), rows in sorted(res.tables.items())],
        "playoffs": {k: {"winner": p.winner_id, "rounds": [[list(x) for x in rnd] for rnd in p.rounds]}
                     for k, p in res.playoffs.items()},
        "up": [list(x) for x in res.movement.promoted], "down": [list(x) for x in res.movement.relegated],
        "fin": {k: {a: round(b / 1e8, 2) for a, b in v.items()} for k, v in fin.items()},
        "state": {c.club_id: club_row(c, w) for c in w.clubs.values() if c.identity},
        "xi": xi_all(w),
    }


def build(seed: int, seasons: int, start: int, out: Path) -> None:
    rng = np.random.default_rng(seed)
    w = load_world(ROOT / "data", start, rng)
    static = {c.club_id: {"name": c.identity.name, "short": c.identity.short, "nick": c.identity.nickname,
                          "colors": list(c.identity.colors), "founded": c.identity.founded,
                          "ground": c.identity.ground, "market": c.market, "st": c.state,
                          "pro": c.pro_teams, "col": c.college_programs, "pop": c.metro_pop,
                          "owner": c.owner.owner_type} for c in w.clubs.values() if c.identity}
    doc = {"seed": seed, "start": start, "static": static,
           "state0": {c.club_id: club_row(c, w) for c in w.clubs.values() if c.identity},
           "xi0": xi_all(w), "seasons": []}
    for _ in range(seasons):
        ledger: list = []
        res = run_season(w, ledger, rng)
        doc["seasons"].append(season(res, ledger, w))
    out.mkdir(parents=True, exist_ok=True)
    (out / f"seed{seed}.json").write_text(json.dumps(doc, separators=(",", ":")))
    print(f"world {seed}: {seasons} seasons written")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--seeds", type=int, nargs="+", default=[42, 7, 2026])
    ap.add_argument("--seasons", type=int, default=50)
    ap.add_argument("--start", type=int, default=2030)
    a = ap.parse_args()
    for s in a.seeds:
        build(s, a.seasons, a.start, ROOT / "sandbox" / "worlds")


if __name__ == "__main__":
    main()
