"""Play Open Pyramid from the command line, one command at a time, for AI playtesters.

The game lives in a pickle file (--game, default playtest/game.pkl) between commands, and every
command and its output are appended to a log beside it (game.pkl -> game.log.txt).

    python tools/playtest.py clubs --seed 7 --tier 3
    python tools/playtest.py new --seed 7 --club <club_id>
    python tools/playtest.py status
    python tools/playtest.py forecast budget 500000     # owner figure in dollars: + invests, - takes a dividend
    python tools/playtest.py decide budget 500000       # or: decide budget auto
    python tools/playtest.py decide objective top_half  # title_or_promotion | top_half | survival | profit | auto
    python tools/playtest.py decide fire_coach yes      # yes | no | auto (also fire_gm); allowed any day
    python tools/playtest.py forecast travel 300 charter premium 200
    python tools/playtest.py decide travel 300 charter premium 200   # or: decide travel auto
    python tools/playtest.py advance month              # decision | day | week | month | season
    python tools/playtest.py table | squad | club <club_id> | finances | history | events
    python tools/playtest.py window [--mine] [--kind sale]   # the last transfer window
"""

from __future__ import annotations

import argparse
import contextlib
import io
import pickle
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pyramid.staff import band as gm_band  # noqa: E402
from pyramid.staff import coach_band  # noqa: E402
from pyramid.decisions import AUTO, budget_forecast, objective_forecast, resolve, travel_forecast  # noqa: E402
from pyramid.decisions import _figure_cents  # noqa: E402
from pyramid.finance import Cat  # noqa: E402
from pyramid.game import UNITS, Game, advance, decide, new_game, owner_money_cents  # noqa: E402
from pyramid.players import POSITIONS, best_xi, squad_budget_cents, squad_of, squad_roles  # noqa: E402
from pyramid.report import REVENUE_CATS, season_of  # noqa: E402
from pyramid.world import CENTS_PER_DOLLAR, load_world  # noqa: E402

DATA = ROOT / "data"
START_YEAR = 2030


def usd(cents: int) -> str:
    return f"${cents / CENTS_PER_DOLLAR:,.0f}"


def name(g: Game, cid: str) -> str:
    i = g.world.clubs[cid].identity
    return i.name if i else cid


def live_league(g: Game, cid: str) -> tuple[tuple[int, str], list] | None:
    """((tier, division), this season's table so far) for the league cid played in, or None."""
    st = g.season
    if not st.started:
        return None
    for key, ids in st.gate.leagues.items():
        if cid in ids:
            rows = [st.gate.rows[c] for c in ids]
            rows.sort(key=lambda r: (-r.points, -(r.goals_for - r.goals_against), -r.goals_for,
                                     r.club_id))
            return key, rows
    return None


def live_rows(g: Game, cid: str) -> list | None:
    found = live_league(g, cid)
    return found[1] if found else None


def league_of(g: Game, cid: str):
    return next((lg for lg in g.world.leagues if cid in lg.club_ids), None)


def load(path: Path) -> Game:
    if not path.exists():
        sys.exit(f"no game at {path}: run `new` first")
    with path.open("rb") as f:
        return pickle.load(f)


def store(g: Game, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("wb") as f:
        pickle.dump(g, f, protocol=pickle.HIGHEST_PROTOCOL)


# --- views --------------------------------------------------------------------------------------

def show_table(g: Game, cid: str) -> None:
    found = live_league(g, cid)
    if found is None:
        lg = league_of(g, cid)
        if lg is None:
            print("Not in a league (Tier 4 pool).")
            return
        print(f"Tier {lg.tier} {lg.division} table")
        print("  (no games played yet this season)")
        return
    (tier, division), rows = found
    print(f"Tier {tier} {division} table (this season)")
    if not rows:
        print("  (no games played yet this season)")
        return
    print(f"  {'Pos':>3} {'Club':32} {'P':>3} {'W':>3} {'D':>3} {'L':>3} {'GD':>4} {'Pts':>4}")
    for i, r in enumerate(rows, 1):
        mark = " <" if r.club_id == g.club_id else ""
        print(f"  {i:>3} {name(g, r.club_id)[:32]:32} {r.played:>3} {r.won:>3} {r.drawn:>3} "
              f"{r.lost:>3} {r.goals_for - r.goals_against:>4} {r.points:>4}{mark}")


def show_status(g: Game) -> None:
    c = g.world.clubs[g.club_id]
    print(f"{g.day:%A %d %B %Y}  |  season {g.world.season_year}")
    if g.preseason:
        print("The June before season 1: decide its budget and objective; the season starts July 1.")
    print(f"You own {name(g, g.club_id)} ({c.market}, {c.state}), Tier {c.tier} {c.division}")
    print(f"Cash {usd(c.cash_cents)}  |  owner {c.owner.owner_type}, wealth {usd(c.owner.wealth_cents)},"
          f" figure {usd(c.owner.figure_cents)}  |  general manager {gm_band(c.gm.s, g.world.config)}"
          f"  |  coach {coach_band(c.coach.quality, g.world.config)}"
          f"  |  objective {c.owner.objective}, owner confidence {c.owner.confidence:.2f}"
          f"  |  attack {c.attack:.1f}"
          f"  defense {c.defense:.1f}  edge {c.edge:+.1f}  morale {c.morale:+.2f}")
    figure, cover = owner_money_cents(g)
    print(f"Owner money this season: figure {usd(figure)} + cover {usd(cover)} = {usd(figure + cover)}")
    if decided_this_june(g):                 # BM.7a: decided, though not in effect until July
        print(f"Decided for {'season 1' if g.preseason else 'next season'}: owner figure "
              f"{usd(next_figure_cents(g))}, objective {next_objective(g).replace('_', ' ')}")
    if league_of(g, g.club_id):
        print(f"Squad budget {usd(squad_budget_cents(c, g.world))}")
        rows = live_rows(g, g.club_id)
        if rows and rows[0].played:
            pos = next(i for i, r in enumerate(rows, 1) if r.club_id == g.club_id)
            r = rows[pos - 1]
            print(f"League position {pos} of {len(rows)}, {r.points} pts from {r.played} games")
        elif g.history and g.history[-1].position:
            h = g.history[-1]
            print(f"Last season: finished {h.position} of {h.league_size} in Tier {h.tier}")
    tp = c.travel_policy
    print("Travel policy: " + ("Auto (tier default)" if tp is None else
          f"bus up to {tp.bus_max_miles:.0f} mi, else {tp.far_mode}; {tp.hotel} hotel; "
          f"night before beyond {tp.day_before_miles:.0f} mi"))
    upcoming = sorted((f for fs in g.season.fixtures_left.values() for f in fs
                       if g.club_id in (f.home_id, f.away_id)), key=lambda f: f.date)
    if upcoming:
        f = upcoming[0]
        print(f"Next match {f.date:%a %d %b}: {name(g, f.home_id)} v {name(g, f.away_id)}")
    for p in g.pending:
        wait = "  << the clock is waiting for you" if p.due <= g.day else ""
        print(f"DECISION NEEDED: {p.decision_id}, due {p.due}{wait}")
        if p.decision_id == "season_budget":
            lo, hi = p.context["range_usd"]
            for label, fc in p.context["forecast"].items():
                w = fc.get("window_cents", {})
                print(f"  figure {label:6} {usd(fc['owner_figure_cents']):>14}: squad budget "
                      f"{usd(fc['squad_budget_cents'])}, owner money likely needed "
                      f"{usd(fc['owner_money_cents'])} (cover {usd(fc.get('cover_cents', 0))}; window "
                      f"buyouts {usd(w.get('buyouts', 0))}, net fees {usd(w.get('fees', 0))}, "
                      f"overspend room {usd(w.get('overspend', 0))})")
            targets = p.context["forecast"]["stance"].get("targets", {})
            if targets:
                print("  target budgets: " + ", ".join(f"{k.replace('_', ' ')} {usd(v)}"
                                                       for k, v in targets.items()))
            print(f"  choose with: decide budget <dollars, {lo:.0f} to {hi:.0f}> | decide budget auto"
                  " (+ invests, - takes a dividend)")


def show_squad(g: Game, cid: str) -> None:
    c = g.world.clubs[cid]
    squad = squad_of(cid, g.world)
    if not squad:
        print("No players: the club is in the Tier 4 pool.")
        return
    xi = {p.player_id for p in best_xi(c, g.world)} if league_of(g, cid) else set()
    roles = squad_roles(squad, g.world)
    print(f"{'XI':2} {'Player':24} {'Role':8} {'Pos':3} {'Age':>3} {'Abil':>5} {'HG':>3} "
          f"{'Wage':>12} {'To':>5}  Home")
    for p in sorted(squad, key=lambda p: (POSITIONS.index(p.position), -p.ability)):
        print(f"{'*' if p.player_id in xi else '':2} {(p.name or p.player_id)[:24]:24} "
              f"{roles[p.player_id]:8} {p.position:3} {p.age:>3} {p.ability:>5.0f} "
              f"{'y' if p.home_grown else '':>3} {usd(p.wage_cents):>12} {p.contract_end:>5}  "
              f"{(p.home_metro or 'abroad').split('-')[0]}")
    print(f"Wage bill {usd(sum(p.wage_cents for p in squad))}")


def show_club(g: Game, cid: str) -> None:
    if cid not in g.world.clubs:
        sys.exit(f"no club {cid!r}")
    c, i = g.world.clubs[cid], g.world.clubs[cid].identity
    print(f"{name(g, cid)}  [{cid}]")
    if i:
        print(f"  {i.nickname}, founded {i.founded}, plays at {i.ground}")
    print(f"  {c.market}, {c.state} (metro pop {c.metro_pop:,}, {c.pro_teams} other pro teams)"
          f"  Tier {c.tier} {c.division}")
    cfg, o = g.world.config, c.owner
    print(f"  attack {c.attack:.1f} defense {c.defense:.1f} edge {c.edge:+.1f} cash {usd(c.cash_cents)}")
    if o:
        print(f"  owner {o.owner_type.replace('_', ' ')}, wealth {usd(o.wealth_cents)}, confidence "
              f"{o.confidence:.2f}, objective {(o.objective or '-').replace('_', ' ')}")
    for label, x, band in (("head coach", c.coach, lambda x: coach_band(x.quality, cfg)),
                           ("general manager", c.gm, lambda x: gm_band(x.s, cfg))):
        if x:
            terms = (f", {usd(x.wage_cents)} a season to {x.contract_end}"
                     if x.contract_end is not None else "")
            print(f"  {label} {band(x)}{terms}")
    if league_of(g, cid):
        print(f"  squad budget {usd(squad_budget_cents(c, g.world))}")
    show_squad(g, cid)


WINDOW_KINDS = {"signing": "signing", "sale": "sale", "fill": "fill", "release": "release",
                "abroad": "abroad"}


def move_label(line: dict, club_id: str) -> str:
    """A window line's kind from your club's side (BM.7a): a sale to you is a buy; a sale
    between two other clubs is a transfer."""
    if line["kind"] != "sale":
        return line["kind"]
    return "buy" if line["to"] == club_id else "sale" if line["from"] == club_id else "transfer"


def show_window(g: Game, mine: bool, kind: str | None) -> None:
    lines = (g.world.last_window or {}).get("detail", [])
    if not lines:
        print("No window yet: the first runs at the end of this season.")
        return
    counts = ", ".join(f"{sum(x['kind'] == k for x in lines)} {k}" for k in WINDOW_KINDS)
    print(f"Transfer window, July {g.world.season_year}: {counts}")
    rows = [x for x in lines if (kind is None or x["kind"] == kind)
            and (not mine or g.club_id in (x["from"], x["to"]))]
    where = lambda c, gone: (name(g, c) if c else gone)[:22]
    label = lambda x: move_label(x, g.club_id)
    print(f"{'Move':8} {'Player':22} {'Pos':3} {'Age':>3} {'Abil':>4} {'From':22} {'To':22} "
          f"{'Fee':>12} {'Wage':>12}  Reason")
    for x in rows:
        print(f"{label(x):8} {x['name'][:22]:22} {x['position']:3} {x['age']:>3} {x['ability']:>4} "
              f"{where(x['from'], 'free agent'):22} "
              f"{where(x['to'], 'abroad' if x['kind'] == 'abroad' else 'free agent'):22} "
              f"{usd(x['fee_cents']) if x['fee_cents'] else '':>12} {usd(x['wage_cents']):>12}  "
              f"{x['reason']}")
    print(f"{len(rows)} of {len(lines)} moves")


def show_finances(g: Game) -> None:
    year, money = g.world.season_year, {}
    for e in g.ledger:
        if e.account == g.club_id and season_of(e.day, g.world) == year:
            money[e.cat] = money.get(e.cat, 0) + e.cents
    print(f"Season {year} so far, by ledger category:")
    for cat, cents in sorted(money.items(), key=lambda kv: -kv[1]):
        print(f"  {cat.value:22} {usd(cents):>14}")
    rev = sum(v for k, v in money.items() if k in REVENUE_CATS and v > 0)
    owner = money.get(Cat.OWNER_EQUITY, 0) + money.get(Cat.OWNER_DIVIDEND, 0)
    figure, cover = owner_money_cents(g)
    print(f"  revenue {usd(rev)}, owner money {usd(owner)} (figure {usd(figure)} + cover "
          f"{usd(cover)}), net excluding owner money {usd(sum(money.values()) - owner)}")
    for h in g.history[-5:]:
        print(f"  {h.season_year}: revenue {usd(h.revenue_cents)}, owner money {usd(h.owner_cents)} "
              f"(figure {usd(h.figure_cents)} + cover {usd(h.cover_cents)}), "
              f"profit {usd(h.profit_cents)}, end cash {usd(h.end_cash_cents)}")


def table_winner(h) -> str | None:
    """The club top of Tier 1's table in a finished season (not the champion: BM.7a)."""
    key = next((k for k in h.tables if k.startswith("1 ")), None)
    return h.tables[key][0].club_id if key and h.tables[key] else None


def show_history(g: Game) -> None:
    if not g.history:
        print("No finished seasons yet.")
        return
    n = g.world.config["movement"]["title_playoff_clubs"]
    print(f"The Tier 1 title goes to the winner of a playoff among the top {n} of the table, "
          "so the champion is not always the club that finished first.")
    for h in g.history:
        champ = name(g, h.champion_id) if h.champion_id else "-"
        top = table_winner(h)
        place = (f"finished {h.position}/{h.league_size}" if h.position
                 else "in the Tier 4 pool (no league games)")
        marks = ((" (TITLE PLAYOFF CHAMPIONS)" if h.title else "")
                 + (" (TOP OF THE TABLE)" if top == g.club_id else ""))
        print(f"{h.season_year}: Tier {h.tier} {h.division}, {place}{marks}"
              f"{', ' + h.movement if h.movement else ''}; Tier 1 table winner "
              f"{name(g, top) if top else '-'}, title playoff champion {champ}; owner money "
              f"{usd(h.owner_cents)} (figure {usd(h.figure_cents)} + cover {usd(h.cover_cents)})")


def print_events(events) -> None:
    for e in events:
        if e.kind == "season_end":
            print(f"{e.day}  == {e.text} ==")
        else:
            print(f"{e.day}  {e.text}")


# --- commands -----------------------------------------------------------------------------------

def cmd_clubs(a) -> None:
    world = load_world(DATA, START_YEAR, np.random.default_rng(a.seed))
    for lg in sorted(world.leagues, key=lambda lg: (lg.tier, lg.division)):
        if a.tier and lg.tier != a.tier:
            continue
        print(f"Tier {lg.tier} {lg.division}")
        for cid in sorted(lg.club_ids, key=lambda c: world.clubs[c].identity.name):
            c = world.clubs[cid]
            print(f"  {cid:8} {c.identity.name[:34]:34} {c.market}, {c.state}  pop {c.metro_pop:>10,}"
                  f"  cash {usd(c.cash_cents):>12}  owner {c.owner.owner_type}")


def cmd_new(a, path: Path) -> None:
    g = new_game(DATA, a.seed, START_YEAR, a.club)
    store(g, path)
    show_status(g)


def parse_travel(args: list[str]) -> dict:
    if args == ["auto"]:
        return dict(AUTO)
    if len(args) != 4:
        sys.exit("travel needs: <bus_max_miles> <commercial|charter> <budget|standard|premium> "
                 "<day_before_miles>, or auto")
    return {"bus_max_miles": float(args[0]), "far_mode": args[1], "hotel": args[2],
            "day_before_miles": float(args[3])}


def parse_budget(args: list[str]) -> dict:
    if args == ["auto"]:
        return dict(AUTO)
    if len(args) != 1:
        sys.exit("budget needs one owner figure in dollars (+ invests, - takes a dividend), or auto")
    return {"owner_figure_usd": float(args[0])}


def cmd_forecast(a, g: Game) -> None:
    if a.what == "budget":
        fc = budget_forecast(g, resolve(g, "season_budget", parse_budget(a.args)))
        print(f"squad budget {usd(fc['squad_budget_cents'])}, owner money likely needed "
              f"{usd(fc['owner_money_cents'])}")
        if fc.get("targets"):
            print("target budgets: " + ", ".join(f"{k.replace('_', ' ')} {usd(v)}"
                                                 for k, v in fc["targets"].items()))
    else:
        choice = parse_travel(a.args)
        fc = travel_forecast(g, {} if choice == AUTO else choice)
        print(f"league away travel bill {usd(fc['travel_cents'])} over {fc['away_games']} trips, "
              f"average fatigue penalty {fc['avg_penalty']:.2f} ability points")


def parse_objective(args: list[str]) -> dict:
    if args == ["auto"]:
        return dict(AUTO)
    if len(args) != 1:
        sys.exit("objective needs one of title_or_promotion, top_half, survival, profit, or auto")
    return {"objective": args[0]}


def parse_fire(args: list[str]) -> dict:
    if args == ["auto"]:
        return dict(AUTO)
    if len(args) != 1 or args[0] not in ("yes", "no"):
        sys.exit("fire needs yes, no or auto")
    return {"fire": args[0] == "yes"}


DECIDE = {"budget": ("season_budget", parse_budget), "travel": ("travel_policy", parse_travel),
          "objective": ("season_objective", parse_objective),
          "fire_coach": ("fire_coach", parse_fire), "fire_gm": ("fire_gm", parse_fire)}


def cmd_decide(a, g: Game) -> None:
    decision, parse = DECIDE[a.what]
    choice = parse(a.args)
    try:
        decide(g, decision, choice)
    except ValueError as err:
        sys.exit(f"refused: {err}")
    print(f"{decision}: {'auto chose ' if choice == AUTO else ''}{describe_choice(g, decision)}.")


def describe_choice(g: Game, decision: str) -> str:
    """What a decision now stands at, in words (BM.7a: Auto says what it chose)."""
    c = g.world.clubs[g.club_id]
    if decision == "season_budget":
        return f"next season's owner figure {usd(next_figure_cents(g))}" + (
            "" if c.owner.chosen_cents is not None else " (your owner's stance)")
    if decision == "season_objective":
        return f"next season's objective {next_objective(g).replace('_', ' ')}" + (
            "" if c.owner.chosen_objective else " (your owner's own rule, as things stand)")
    if decision in ("fire_coach", "fire_gm"):
        kind = decision.removeprefix("fire_")
        due = c.owner.fire_on.get(kind)
        who = "head coach" if kind == "coach" else "general manager"
        return f"fire the {who} at the start of {due}" if due else f"keep the {who}"
    tp = c.travel_policy
    return ("travel policy Auto (tier default)" if tp is None else
            f"travel: bus up to {tp.bus_max_miles:.0f} mi, else {tp.far_mode}; {tp.hotel} hotel")


def next_figure_cents(g: Game) -> int:
    """Next season's owner figure as decided: your figure (capped at cash), or the stance."""
    chosen = g.world.clubs[g.club_id].owner.chosen_cents
    return _figure_cents(g, {} if chosen is None else {"owner_figure_usd": chosen / CENTS_PER_DOLLAR})


def next_objective(g: Game) -> str:
    """Next season's objective as decided: yours, or your owner's own rule as things stand."""
    owner = g.world.clubs[g.club_id].owner
    return owner.chosen_objective or objective_forecast(g, {})["owner_objective"] or "-"


def decided_this_june(g: Game) -> bool:
    """Season budget and objective decided for next season, not yet in effect."""
    waiting = {p.decision_id for p in g.pending}
    return ("season_budget" in g.season.raised and "season_budget" not in waiting
            and (g.preseason or g.season.started))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--game", type=Path, default=ROOT / "playtest" / "game.pkl")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("clubs"); p.add_argument("--seed", type=int, required=True)
    p.add_argument("--tier", type=int, default=0)
    p = sub.add_parser("new"); p.add_argument("--seed", type=int, required=True)
    p.add_argument("--club", required=True)
    for c in ("status", "table", "squad", "finances", "history", "events"):
        sub.add_parser(c)
    p = sub.add_parser("club"); p.add_argument("club_id")
    p = sub.add_parser("window"); p.add_argument("--mine", action="store_true")
    p.add_argument("--kind", choices=sorted(WINDOW_KINDS))
    p = sub.add_parser("advance"); p.add_argument("unit", choices=UNITS)
    for c in ("forecast", "decide"):
        p = sub.add_parser(c)
        p.add_argument("what", choices=["budget", "travel"] if c == "forecast" else list(DECIDE))
        p.add_argument("args", nargs="+")
    a = ap.parse_args()

    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        try:
            run(a)
        except SystemExit as stop:
            if stop.code not in (None, 0):
                print(stop.code)
        except (ValueError, KeyError, OSError, pickle.UnpicklingError) as err:
            print(f"error: {type(err).__name__}: {err}")
    text = out.getvalue()
    sys.stdout.write(text)
    log = a.game.with_suffix(".log.txt")
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open("a") as f:
        f.write(f"$ {' '.join(sys.argv[1:])}\n{text}\n")


def run(a) -> None:
    if a.cmd == "clubs":
        return cmd_clubs(a)
    if a.cmd == "new":
        return cmd_new(a, a.game)
    g = load(a.game)
    if a.cmd == "status":
        show_status(g)
    elif a.cmd == "table":
        show_table(g, g.club_id)
    elif a.cmd == "squad":
        show_squad(g, g.club_id)
    elif a.cmd == "club":
        show_club(g, a.club_id)
    elif a.cmd == "window":
        show_window(g, a.mine, a.kind)
    elif a.cmd == "finances":
        show_finances(g)
    elif a.cmd == "history":
        show_history(g)
    elif a.cmd == "events":
        print_events(getattr(g, "_last_events", []))
    elif a.cmd == "forecast":
        cmd_forecast(a, g)
    elif a.cmd == "decide":
        cmd_decide(a, g)
        store(g, a.game)
        show_status(g)
    elif a.cmd == "advance":
        events = advance(g, a.unit)
        g._last_events = events
        print_events(events)
        store(g, a.game)
        print()
        show_status(g)


if __name__ == "__main__":
    main()
