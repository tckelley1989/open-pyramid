"""Run seasons and check them against the calibration targets.

    python tools/calibrate.py                    # 2 seeds x 30 seasons (about 1.5 min)
    python tools/calibrate.py --seeds 42 7 11 --seasons 50
    python tools/calibrate.py --quick            # 1 seed x 10 seasons, for CI

Prints a Markdown table (so CI can post it) and exits 1 if any check misses with --strict.
Short runs are noisy: --quick reports, it does not fail.
"""
from __future__ import annotations

import argparse
import sys
import tomllib
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pyramid.sim import run_season  # noqa: E402
from pyramid.players import squad_budget_cents  # noqa: E402
from pyramid.world import load_world  # noqa: E402

REVENUE = {"matchday", "media", "merit", "broadcast", "parachute", "commercial", "other", "transfer"}


def spearman(a: list[float], b: list[float]) -> float:
    ra, rb = np.argsort(np.argsort(a)), np.argsort(np.argsort(b))
    return float(np.corrcoef(ra, rb)[0, 1])


def partial_spearman(x: list[float], y: list[float], z: list[float]) -> float:
    """Spearman correlation of x and y with z partialled out."""
    rxy, rxz, ryz = spearman(x, y), spearman(x, z), spearman(y, z)
    return (rxy - rxz * ryz) / max(((1 - rxz ** 2) * (1 - ryz ** 2)) ** 0.5, 1e-12)


def run(seed: int, seasons: int, start: int, data: Path) -> dict:
    rng = np.random.default_rng(seed)
    world = load_world(data, start, rng)
    m = defaultdict(list)
    goals = home = draw = games = 0
    champions, playoff_t1, prom_next, metro_titles = [], [], [], Counter()
    promoted_last: set[str] = set()
    for _ in range(seasons):
        tier_at_start = {cid: c.tier for cid, c in world.clubs.items()}
        league_ids = {c for lg in world.leagues for c in lg.club_ids}
        contracted = {pid: p.club_id for pid, p in world.players.items()
                      if p.home_grown and p.club_id in league_ids}
        budget_at_start = {cid: squad_budget_cents(world.clubs[cid], world) for cid in league_ids}
        gm_at_start = {cid: world.clubs[cid].gm.s for cid in league_ids}
        ledger: list = []
        res = run_season(world, ledger, rng)
        # BM.5: coaches fired, owners taking a dividend, clubs changing owner.
        n_league = sum(len(lg.club_ids) for lg in world.leagues)
        m["coaches_fired"].append(sum(k == "coach" for _, k, _, _ in res.staff_changes) / n_league)
        m["dividend_clubs"].append(len({e.account for e in ledger
                                         if str(e.cat) == "owner_dividend"}) / n_league)
        m["owner_changes"].append(len(res.owner_changes) / len(world.clubs))
        # Ruling 6: rich Tier 1 clubs that flop, and the general manager's effect beyond money.
        for (tier, _), rows in res.tables.items():
            ids = [r.club_id for r in rows]
            if tier == 1:
                top = sorted(ids, key=lambda c: -budget_at_start[c])[:len(ids) // 4]
                m["rich_flop"].append(sum(ids.index(c) >= len(ids) // 2 for c in top))
            m["gm_partial"].append(partial_spearman([gm_at_start[c] for c in ids],
                                                    [r.points for r in rows],
                                                    [budget_at_start[c] for c in ids]))
        # The window ran at the end of run_season: who moved, and how wages are spread.
        league_ids = {c for lg in world.leagues for c in lg.club_ids}
        stayed = [(pid, cid) for pid, cid in contracted.items()
                  if pid in world.players and world.players[pid].club_id in league_ids]
        m["club_change"].append(sum(world.players[pid].club_id != cid for pid, cid in stayed)
                                / max(len(stayed), 1))
        bills = defaultdict(list)
        for p in world.players.values():
            if p.club_id in league_ids:
                bills[p.club_id].append(p.wage_cents)
        m["top_wage_share"].append(float(np.percentile([max(w) / sum(w) for w in bills.values()], 95)))
        m["market_rounds"].append(world.last_window.get("rounds", 0))
        for f in res.fixtures:
            goals += f.home_goals + f.away_goals
            home += f.home_goals > f.away_goals
            draw += f.home_goals == f.away_goals
            games += 1
        squad, revenue = Counter(), Counter()
        for e in ledger:
            if str(e.cat) == "squad":
                squad[e.account] -= e.cents
            elif str(e.cat) in REVENUE:
                revenue[e.account] += e.cents
        t1 = next(rows for (t, _), rows in res.tables.items() if t == 1)
        ids = [r.club_id for r in t1]
        spend = [squad[c] for c in ids]
        m["spend_finish"].append(spearman(spend, [-i for i in range(len(ids))]))
        m["t1_spread"].append(max(spend) / max(min(spend), 1))
        median = float(np.median(spend))
        m["underdogs"].append(sum(1 for i, c in enumerate(ids[:4]) if squad[c] < median))
        t2 = [r.club_id for (t, _), rows in res.tables.items() if t == 2 for r in rows]
        m["t2_spend"].append(sum(squad[c] for c in t2) / max(sum(revenue[c] for c in t2), 1))
        champ = res.playoffs["title"].winner_id
        champions.append(champ)
        metro_titles[world.clubs[champ].metro] += 1
        tie = res.playoffs["promotion"].rounds[-1][0]
        t1_side = tie[0] if tier_at_start[tie[0]] == 1 else tie[1]
        playoff_t1.append(tie[2] == t1_side)
        for cid in promoted_last:
            if tier_at_start.get(cid) == 1:
                prom_next.append(any(c == cid for c, _, _ in res.movement.relegated))
        promoted_last = {c for c, t, _ in res.movement.promoted if t == 1}
    decades = [len(set(champions[i:i + 10])) for i in range(0, len(champions) - 9, 10)]
    return {
        "goals_per_match": goals / games, "home_win": home / games, "draws": draw / games,
        **{k: float(np.mean(v)) for k, v in m.items() if k != "market_rounds"},
        "market_rounds": float(max(m["market_rounds"])),
        "champions_per_decade": float(np.mean(decades)) if decades else float("nan"),
        "straight_back": float(np.mean(prom_next)) if prom_next else float("nan"),
        "playoff_t1": float(np.mean(playoff_t1)),
        "_metro_titles": metro_titles,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--seeds", type=int, nargs="+", default=[42, 7])
    ap.add_argument("--seasons", type=int, default=30)
    ap.add_argument("--start", type=int, default=2030)
    ap.add_argument("--data", type=Path, default=ROOT / "data")
    ap.add_argument("--quick", action="store_true", help="1 seed x 10 seasons; report only")
    ap.add_argument("--strict", action="store_true", help="exit 1 if any check misses")
    a = ap.parse_args()
    if a.quick:
        a.seeds, a.seasons = a.seeds[:1], 10
    targets = tomllib.loads((ROOT / "tools" / "calibration_targets.toml").read_text())
    runs = [run(s, a.seasons, a.start, a.data) for s in a.seeds]
    seeds = ", ".join(map(str, a.seeds))
    print(f"### Calibration: seeds {seeds}, {a.seasons} seasons each from {a.start}\n")
    print("| Check | Target | Result | |\n|---|---|---|---|")
    misses = 0
    pct = {"home_win", "draws", "t2_spend", "straight_back", "playoff_t1", "top_metro_titles",
           "top_wage_share", "club_change", "coaches_fired", "dividend_clubs", "owner_changes"}
    pooled = sum((r["_metro_titles"] for r in runs), Counter())
    top_metro, top_n = pooled.most_common(1)[0]
    for r in runs:   # structural bias: one metro's share of all titles across every world run
        r["top_metro_titles"] = top_n / sum(pooled.values())
    for key, t in targets.items():
        vals = [r[key] for r in runs]
        v = float(np.nanmax(vals) if key == "market_rounds" else np.nanmean(vals))
        fmt = (lambda x: f"{x:.0%}") if key in pct else (lambda x: f"{x:.2f}")
        lo, hi = t.get("lo"), t.get("hi")
        ok = (lo is None or v >= lo) and (hi is None or v <= hi)
        misses += not ok
        rng_txt = (f"{fmt(lo)} to {fmt(hi)}" if lo is not None and hi is not None
                   else f"at least {fmt(lo)}" if lo is not None else f"at most {fmt(hi)}")
        extra = f" ({top_metro.split('-')[0]})" if key == "top_metro_titles" else ""
        print(f"| {t['label']} | {rng_txt} | {fmt(v)}{extra} | {'ok' if ok else 'MISS'} |")
    if a.quick:
        print("\nQuick run: 10 seasons on one seed is noisy; misses here are a prompt to run the full check.")
    print(f"\n{len(targets) - misses} of {len(targets)} checks in range.")
    return 1 if (a.strict and misses) else 0


if __name__ == "__main__":
    raise SystemExit(main())
