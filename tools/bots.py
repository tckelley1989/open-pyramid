"""Scripted playtest bots: fixed owner strategies on the same clubs and seeds, compared pairwise.

Every strategy starts from an identical copy of each (seed, club) game, so any difference in
results comes from the decisions. Prints a Markdown summary; --csv writes every run.

    python tools/bots.py                       # 3 seeds, 2 clubs a tier, 8 seasons
    python tools/bots.py --seeds 1 2 --seasons 5 --clubs-per-tier 1
"""

from __future__ import annotations

import argparse
import copy
import csv
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pyramid.decisions import AUTO  # noqa: E402
from pyramid.game import Game, advance, decide, new_game  # noqa: E402
from pyramid.world import CENTS_PER_DOLLAR, expected_revenue_cents, load_world  # noqa: E402

DATA = ROOT / "data"
START_YEAR = 2030

BUS_EVERYWHERE = {"bus_max_miles": 1e9, "far_mode": "commercial", "hotel": "budget",
                  "day_before_miles": 1e9}
LUXURY = {"bus_max_miles": 0.0, "far_mode": "charter", "hotel": "premium", "day_before_miles": 0.0}


def _last_finish(g: Game) -> float | None:
    h = g.history[-1] if g.history else None
    return h.position / h.league_size if h and h.position else None


def _budget_point(g: Game):
    return next(p for p in g.pending if p.decision_id == "season_budget")


def _invest(g: Game) -> dict:
    """Owner puts in one season's expected revenue, as far as its wealth allows."""
    lo, hi = _budget_point(g).context["range_usd"]
    revenue = expected_revenue_cents(g.world.clubs[g.club_id], g.world) / CENTS_PER_DOLLAR
    return {"owner_figure_usd": min(hi, revenue)}


def _strip(g: Game) -> dict:
    """Owner takes all the club's cash as a dividend."""
    return {"owner_figure_usd": _budget_point(g).context["range_usd"][0]}


# Each strategy: (travel policy or None for Auto, function game -> budget choice)
STRATEGIES = {
    "auto": (None, lambda g: dict(AUTO)),
    "max_budget": (None, _invest),
    "min_budget": (None, _strip),
    "bus_everywhere": (BUS_EVERYWHERE, lambda g: dict(AUTO)),
    "luxury_travel": (LUXURY, lambda g: dict(AUTO)),
    # spend big only after a top-quarter finish (chase promotion), else cut to the bone
    "push_when_close": (None, lambda g: _invest(g) if (_last_finish(g) or 1) <= 0.25 else _strip(g)),
}


def pick_clubs(seed: int, per_tier: int) -> list[tuple[int, str]]:
    """Clubs with consortium owners (a break-even stance, so Auto sits between the strategies),
    in club_id order."""
    world = load_world(DATA, START_YEAR, np.random.default_rng(seed))
    out = []
    for tier in sorted(world.tiers):
        ids = [c for lg in world.leagues if lg.tier == tier for c in lg.club_ids]
        ids.sort(key=lambda c: (world.clubs[c].owner.owner_type != "consortium", c))
        out += [(tier, c) for c in ids[:per_tier]]
    return out


def play(job: tuple) -> list[dict]:
    seed, tier, cid, seasons = job
    base = new_game(DATA, seed, START_YEAR, cid)
    rows = []
    for strat, (travel, budget) in STRATEGIES.items():
        g = copy.deepcopy(base)
        if travel is not None:
            decide(g, "travel_policy", dict(travel))
        while len(g.history) < seasons:
            advance(g, "season")
            for p in list(g.pending):
                choice = budget(g) if p.decision_id == "season_budget" else dict(AUTO)
                decide(g, p.decision_id, choice)
        h = g.history
        rows.append({
            "seed": seed, "start_tier": tier, "club": cid, "strategy": strat,
            "avg_finish_pct": round(float(np.mean([x.position / x.league_size for x in h if x.position])), 3),
            "best_tier": min(x.tier for x in h), "end_tier": g.world.clubs[cid].tier,
            "promotions": sum(x.movement == "promoted" for x in h),
            "relegations": sum(x.movement == "relegated" for x in h),
            "titles": sum(x.title for x in h),
            "owner_money_m": round(sum(x.owner_cents for x in h) / CENTS_PER_DOLLAR / 1e6, 2),
            "revenue_m": round(sum(x.revenue_cents for x in h) / CENTS_PER_DOLLAR / 1e6, 2),
            "end_cash_m": round(g.world.clubs[cid].cash_cents / CENTS_PER_DOLLAR / 1e6, 2),
        })
    return rows


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seeds", type=int, nargs="+", default=[3, 11, 29])
    ap.add_argument("--seasons", type=int, default=8)
    ap.add_argument("--clubs-per-tier", type=int, default=2)
    ap.add_argument("--csv", type=Path)
    a = ap.parse_args()

    jobs = [(s, t, c, a.seasons) for s in a.seeds for t, c in pick_clubs(s, a.clubs_per_tier)]
    with ProcessPoolExecutor(max_workers=min(len(jobs), os.cpu_count() or 1)) as ex:
        rows = [r for batch in ex.map(play, jobs) for r in batch]
    if a.csv:
        with a.csv.open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)

    print(f"### Bot strategies: seeds {', '.join(map(str, a.seeds))}, {a.seasons} seasons, "
          f"{len(jobs)} clubs each\n")
    for tier in sorted({r["start_tier"] for r in rows}):
        sub = [r for r in rows if r["start_tier"] == tier]
        print(f"**Clubs starting in Tier {tier}** (finish % = position / league size, lower is better)\n")
        print("| Strategy | Avg finish % | Promotions | Relegations | Titles | Owner money $M | Revenue $M | End cash $M |")
        print("|---|---|---|---|---|---|---|---|")
        for strat in STRATEGIES:
            s = [r for r in sub if r["strategy"] == strat]
            mean = lambda k: float(np.mean([r[k] for r in s]))
            print(f"| {strat} | {mean('avg_finish_pct'):.2f} | {sum(r['promotions'] for r in s)} | "
                  f"{sum(r['relegations'] for r in s)} | {sum(r['titles'] for r in s)} | "
                  f"{mean('owner_money_m'):.1f} | {mean('revenue_m'):.1f} | {mean('end_cash_m'):.2f} |")
        print()


if __name__ == "__main__":
    main()
