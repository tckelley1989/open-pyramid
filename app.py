"""The Open Pyramid interface: `streamlit run app.py`.

Saves go to [app].save_file, or to $OPEN_PYRAMID_SAVE_FILE if set. Hosted play: with a save key
in Streamlit secrets (save_key) or $OPEN_PYRAMID_SAVE_KEY, each visitor's game lives in their
browser session and saves are signed files they download and upload; no shared save file.

Spec: docs/phase_b_spec.md, section "The Streamlit interface".
Constants: config.toml [app].
"""

from __future__ import annotations

import os
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st

from pyramid.decisions import AUTO, REGISTRY
from pyramid.finance import Cat, TravelPolicy
from pyramid.game import Game, advance, decide, new_game, owner_money_cents
from pyramid.players import POSITIONS, best_xi, squad_budget_cents, squad_of, squad_roles
from pyramid.report import REVENUE_CATS, season_of
from pyramid.staff import band as gm_band
from pyramid.staff import coach_band
from pyramid.saves import autosave, list_saves, load_game, pack_game, save_game, unpack_game
from pyramid.world import CENTS_PER_DOLLAR, load_config, load_world

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
CFG = load_config(DATA)
APP = CFG["app"]
SAVE_FILE = Path(os.environ.get("OPEN_PYRAMID_SAVE_FILE", ROOT / APP["save_file"]))
BYTES_PER_MB = 1024 * 1024


def _save_key() -> bytes | None:
    """The hosted-play signing key, or None for local play."""
    key = os.environ.get("OPEN_PYRAMID_SAVE_KEY")
    if not key:
        try:
            key = st.secrets.get("save_key")
        except Exception:        # no secrets file: local play
            key = None
    if not key:
        return None
    if len(key) < APP["min_save_key_chars"]:
        raise RuntimeError(f"save_key must be at least {APP['min_save_key_chars']} characters")
    return key.encode()


SAVE_KEY = _save_key()
HOSTED = SAVE_KEY is not None
SCREENS = ["Home", "Decisions", "League", "Club", "Window", "Finances", "History"]
TRAVEL_FIELDS = ("bus_max_miles", "far_mode", "hotel", "day_before_miles")


# --- helpers --------------------------------------------------------------------------------------

def dollars(cents: int) -> str:
    return f"${cents / CENTS_PER_DOLLAR:,.0f}"


def game() -> Game | None:
    return st.session_state.get("game")


def name(g: Game, cid: str) -> str:
    identity = g.world.clubs[cid].identity
    return identity.name if identity else cid


def in_league(g: Game, cid: str) -> bool:
    return any(cid in lg.club_ids for lg in g.world.leagues)


def table_frame(g: Game, rows: list) -> pd.DataFrame:
    return pd.DataFrame(
        [{"Pos": i + 1, "Club": name(g, r.club_id), "P": r.played, "W": r.won, "D": r.drawn,
          "L": r.lost, "GF": r.goals_for, "GA": r.goals_against,
          "GD": r.goals_for - r.goals_against, "Pts": r.points} for i, r in enumerate(rows)],
        index=[r.club_id for r in rows])


def live_tables(g: Game) -> dict[str, list]:
    """This season's tables so far (the gate table's order: points, GD, goals, club id)."""
    st_ = g.season
    if not st_.started:
        return {}
    out = {}
    for (tier, division), ids in st_.gate.leagues.items():
        rows = [st_.gate.rows[c] for c in ids]
        rows.sort(key=lambda r: (-r.points, -(r.goals_for - r.goals_against), -r.goals_for,
                                 r.club_id))
        out[f"{tier} {division}"] = rows
    return out


def my_position(g: Game) -> tuple[str, str]:
    """(label, value) for the Home screen's table metric."""
    for key, rows in live_tables(g).items():
        for i, r in enumerate(rows):
            if r.club_id == g.club_id:
                return f"Table (Tier {key})", f"{i + 1} of {len(rows)}"
    if g.history and g.history[-1].position:
        h = g.history[-1]
        return f"Finished {h.season_year} (Tier {h.tier} {h.division})", f"{h.position} of {h.league_size}"
    return "Table", "No league" if not in_league(g, g.club_id) else "Not started"


def view_club(cid: str) -> None:
    st.session_state["view_club"] = cid
    st.session_state["screen"] = "Club"


def say(kind: str, text: str) -> None:
    st.session_state.setdefault("messages", []).append((kind, text))


# --- actions (callbacks run before the script draws the page) -------------------------------------

def act_advance(unit: str) -> None:
    g = game()
    events = advance(g, unit)
    _after_advance(g, events)


def act_auto_seasons() -> None:
    g, n = game(), int(st.session_state["auto_seasons"])
    events, done = [], 0
    while done < n:
        for point in list(g.pending):
            decide(g, point.decision_id, dict(AUTO))
        batch = advance(g, "season")
        events += batch
        done += sum(e.kind == "season_end" for e in batch)
        if not HOSTED and any(e.kind == "season_end" for e in batch):
            autosave(g, SAVE_FILE)
    _after_advance(g, events, saved=True)


def _after_advance(g: Game, events: list, saved: bool = False) -> None:
    if not saved and any(e.kind == "season_end" for e in events):
        if HOSTED:
            say("info", "Season over. Download a save from the sidebar to keep your game.")
        else:
            autosave(g, SAVE_FILE)
            say("info", "Season over: auto-saved.")
    st.session_state["events"] = (events + st.session_state.get("events", []))[:APP["recent_events"]]


def act_decide(decision_id: str, choice: dict) -> None:
    try:
        decide(game(), decision_id, choice)
        say("success", f"{decision_id}: saved.")
    except ValueError as err:
        say("error", f"{decision_id}: {err}")


def act_new_game() -> None:
    seed, year = int(st.session_state["new_seed"]), int(st.session_state["new_year"])
    cid = st.session_state["new_club"]
    st.session_state["game"] = new_game(DATA, seed, year, cid)
    st.session_state["events"] = []
    st.session_state["view_club"] = cid
    st.session_state["screen"] = "Home"


def act_save() -> None:
    label = st.session_state.get("save_label") or "Manual save"
    save_id = save_game(game(), SAVE_FILE, label)
    say("success", f"Saved as #{save_id}.")


def act_load() -> None:
    save_id = st.session_state.get("load_id")
    if save_id is None:
        return
    g = load_game(SAVE_FILE, int(save_id))
    st.session_state["game"] = g
    st.session_state["events"] = []
    st.session_state["view_club"] = g.club_id
    say("success", f"Loaded save #{save_id}.")


def act_upload() -> None:
    upload = st.session_state.get("upload_save")
    if upload is None:
        return
    data = upload.getvalue()
    if len(data) > APP["max_upload_mb"] * BYTES_PER_MB:
        say("error", f"That file is over {APP['max_upload_mb']} MB.")
        return
    try:
        g = unpack_game(data, SAVE_KEY)
    except ValueError as err:
        say("error", f"Could not load: {err}.")
        return
    st.session_state["game"] = g
    st.session_state["events"] = []
    st.session_state["view_club"] = g.club_id
    say("success", "Loaded your save.")


def save_filename(g: Game) -> str:
    return f"open-pyramid-{name(g, g.club_id)}-{g.day.isoformat()}.opsave".replace(" ", "-")


def act_pick_row(key: str, ids: list[str]) -> None:
    rows = st.session_state[key]["selection"]["rows"]
    if rows:
        view_club(ids[rows[0]])


# --- sidebar --------------------------------------------------------------------------------------

@st.cache_resource(show_spinner="Building the world...")
def club_choices(seed: int, year: int) -> list[tuple[str, str]]:
    """(club_id, label) for every league club in a new world from this seed."""
    world = load_world(DATA, year, np.random.default_rng(seed))
    out = []
    for lg in sorted(world.leagues, key=lambda lg: (lg.tier, lg.division)):
        for cid in sorted(lg.club_ids, key=lambda c: world.clubs[c].identity.name):
            out.append((cid, f"{world.clubs[cid].identity.name} (Tier {lg.tier} {lg.division})"))
    return out


def sidebar() -> None:
    sb = st.sidebar
    g = game()
    if g:
        sb.markdown(f"**{name(g, g.club_id)}**  \n{g.day:%A %d %B %Y}")
    with sb.expander("New game", expanded=g is None):
        st.number_input("Seed", min_value=0, step=1, value=APP["default_seed"], key="new_seed")
        st.number_input("Start year", step=1,
                        value=CFG["world"]["default_start_year"], key="new_year")
        choices = club_choices(int(st.session_state["new_seed"]), int(st.session_state["new_year"]))
        labels = dict(choices)
        st.selectbox("Your club", [c for c, _ in choices], format_func=labels.get, key="new_club")
        st.button("Start", on_click=act_new_game, type="primary")
    if HOSTED:
        if g:
            with sb.expander("Save"):
                st.caption("Your game lives in this browser tab. Download a save to keep it.")
                st.download_button("Download save", data=pack_game(g, SAVE_KEY),
                                   file_name=save_filename(g), mime="application/octet-stream")
        with sb.expander("Load"):
            st.file_uploader("Save file", type=["opsave"], key="upload_save")
            st.button("Load game", on_click=act_upload)
        return
    if g:
        with sb.expander("Save"):
            st.text_input("Label", key="save_label")
            st.button("Save game", on_click=act_save)
    saves = list_saves(SAVE_FILE)
    if saves:
        with sb.expander("Load"):
            labels = {s.save_id: f"#{s.save_id} {s.label} - {s.club_id}, {s.day}" for s in saves}
            st.selectbox("Save", list(labels), format_func=labels.get, key="load_id")
            st.button("Load game", on_click=act_load)


# --- screens --------------------------------------------------------------------------------------

def screen_home(g: Game) -> None:
    club = g.world.clubs[g.club_id]
    cols = st.columns(4)
    cols[0].metric("Date", f"{g.day:%d %b %Y}")
    cols[1].metric("Cash", dollars(club.cash_cents))
    cols[2].metric("Squad budget",
                   dollars(squad_budget_cents(club, g.world)) if in_league(g, g.club_id) else "-")
    cols[3].metric(*my_position(g))
    if g.preseason:
        st.info("The June before season 1: decide its budget and objective on the Decisions "
                "screen. Season 1's squad is already signed; the season starts on July 1.")
    figure, cover = owner_money_cents(g)
    st.write(f"Owner money this season: figure {dollars(figure)} + cover {dollars(cover)} = "
             f"{dollars(figure + cover)}")

    upcoming = sorted((f for fs in g.season.fixtures_left.values() for f in fs
                       if g.club_id in (f.home_id, f.away_id)), key=lambda f: f.date)
    if upcoming:
        f = upcoming[0]
        st.write(f"**Next:** {f.date:%a %d %b} - {name(g, f.home_id)} v {name(g, f.away_id)}")
    played = [f for f in (g.season.result.fixtures if g.season.started else [])
              if g.club_id in (f.home_id, f.away_id)]
    if played:
        f = played[-1]
        st.write(f"**Last:** {f.date:%a %d %b} - {name(g, f.home_id)} {f.home_goals}-"
                 f"{f.away_goals} {name(g, f.away_id)}")

    if g.pending:
        for p in g.pending:
            blocked = " - the clock is waiting" if p.due <= g.day else ""
            st.warning(f"Decision: **{p.decision_id}**, due {p.due:%d %b}{blocked}")

    cols = st.columns(5)
    cols[0].button("Next decision", on_click=act_advance, args=("decision",))
    cols[1].button("A week", on_click=act_advance, args=("week",))
    cols[2].button("A month", on_click=act_advance, args=("month",))
    cols[3].button("End of season", on_click=act_advance, args=("season",))
    with cols[4]:
        st.number_input("Seasons on Auto", min_value=1, max_value=APP["max_auto_seasons"],
                        value=1, key="auto_seasons")
        st.button("Run", on_click=act_auto_seasons)

    events = st.session_state.get("events", [])
    if events:
        st.subheader("Recent")
        for e in events:
            st.write(f"{e.day:%d %b %Y} - {e.text}")


def _budget_widget(g: Game, point) -> None:
    ctx = point.context
    lo, hi = ctx["range_usd"]
    owner = ctx["owner"]
    st.write(f"Owner: {owner['type'].replace('_', ' ')}, wealth {dollars(owner['wealth_cents'])}. "
             f"Its usual stance: {dollars(ctx['stance_figure_cents'])} "
             "(+ invests, - takes a dividend).")
    figure = st.number_input("Owner figure for next season ($)", min_value=float(lo),
                             max_value=float(hi),
                             value=min(max(ctx["stance_figure_cents"] / CENTS_PER_DOLLAR, lo), hi),
                             step=100_000.0, key="owner_figure")
    f = REGISTRY["season_budget"].forecast(g, {"owner_figure_usd": figure})
    c1, c2 = st.columns(2)
    c1.metric("Squad budget next season", dollars(f["squad_budget_cents"]))
    c2.metric("Owner money likely needed", dollars(f["owner_money_cents"]))
    w = f["window_cents"]
    st.caption(f"Of which automatic cover {dollars(f['cover_cents'])}. The July window is paid "
               f"before any revenue: release buyouts {dollars(w.get('buyouts', 0))}, net fees "
               f"{dollars(w.get('fees', 0))} (your last window's), and up to "
               f"{dollars(w.get('overspend', 0))} of wages beyond budget (overspend tolerance).")
    if f["targets"]:
        st.write("Target budgets: " + ", ".join(
            f"{k.replace('_', ' ')} {dollars(v)}" for k, v in f["targets"].items()))
    b1, b2 = st.columns(2)
    b1.button("Confirm", on_click=act_decide, args=("season_budget", {"owner_figure_usd": figure}),
              type="primary", key="confirm_budget")
    b2.button("Auto (owner's stance)", on_click=act_decide, args=("season_budget", dict(AUTO)),
              key="auto_budget")


def _travel_widget(g: Game) -> None:
    club = g.world.clubs[g.club_id]
    p = club.travel_policy
    tier = g.world.tiers[club.tier]
    st.write("Current: " + ("Auto (tier default)" if p is None else
                            f"bus under {p.bus_max_miles:,.0f} mi, else {p.far_mode}; "
                            f"{p.hotel} hotel; night before beyond {p.day_before_miles:,.0f} mi"))
    auto = st.checkbox("Auto (follow the tier default)", value=p is None, key="travel_auto")
    base = p or TravelPolicy(tier.default_bus_max_miles, tier.default_far_mode,
                             tier.default_hotel, tier.default_day_before_miles)
    modes = CFG["decisions"]["far_modes"]
    hotels = list(CFG["travel"]["hotel_prices"])
    choice = {
        "bus_max_miles": st.number_input("Bus up to (miles)", min_value=0.0,
                                         value=float(base.bus_max_miles), disabled=auto,
                                         key="t_bus"),
        "far_mode": st.selectbox("Beyond that", modes,
                                 index=modes.index(base.far_mode) if base.far_mode in modes else 0,
                                 disabled=auto, key="t_mode"),
        "hotel": st.selectbox("Hotel", hotels, index=hotels.index(base.hotel), disabled=auto,
                              key="t_hotel"),
        "day_before_miles": st.number_input("Night before beyond (miles)", min_value=0.0,
                                            value=float(base.day_before_miles), disabled=auto,
                                            key="t_night"),
    }
    chosen = dict(AUTO) if auto else choice
    f = REGISTRY["travel_policy"].forecast(g, {} if auto else choice)
    c1, c2 = st.columns(2)
    c1.metric("League away travel bill", dollars(f["travel_cents"]))
    c2.metric("Average fatigue penalty", f"{f['avg_penalty']:.2f} ability pts")
    st.button("Confirm travel policy", on_click=act_decide, args=("travel_policy", chosen),
              type="primary", key="confirm_travel")


def screen_decisions(g: Game) -> None:
    if not g.pending:
        st.info("No decisions waiting.")
    for p in g.pending:
        st.subheader(f"{p.decision_id.replace('_', ' ').title()} - due {p.due:%d %b %Y}")
        if p.decision_id == "season_budget":
            _budget_widget(g, p)
        else:
            st.json(p.context)
            st.button("Auto", on_click=act_decide, args=(p.decision_id, dict(AUTO)),
                      key=f"auto_{p.decision_id}")
    st.divider()
    st.subheader("Standing decisions")
    for decision_id, dtype in REGISTRY.items():
        if dtype.standing and decision_id == "travel_policy":
            st.markdown("**Travel policy**")
            if in_league(g, g.club_id):
                _travel_widget(g)
            else:
                st.write("Your club is in the Tier 4 pool and plays no league away games.")


def _show_table(g: Game, title: str, rows: list, key: str) -> None:
    st.markdown(f"**{title}**")
    frame = table_frame(g, rows)
    ids = list(frame.index)
    st.dataframe(frame, hide_index=True, on_select=lambda: act_pick_row(key, ids),
                 selection_mode="single-row", key=key)


def screen_league(g: Game) -> None:
    tables = live_tables(g)
    if tables:
        st.subheader(f"Season {g.season.season_year} so far")
        for key, rows in tables.items():
            _show_table(g, f"Tier {key}", rows, f"live_{key}")
    else:
        st.info(f"Season {g.season.season_year} starts {g.day:%d %b %Y}.")
    if g.history:
        h = g.history[-1]
        st.subheader(f"Season {h.season_year} final")
        for key, rows in h.tables.items():
            _show_table(g, f"Tier {key}", rows, f"final_{h.season_year}_{key}")
        for label, rounds in (("Title playoff", h.title_rounds),
                              ("Promotion playoffs", h.promotion_rounds)):
            st.markdown(f"**{label}**")
            for n, rnd in enumerate(rounds, 1):
                st.write(f"Round {n}: " + ", ".join(
                    f"{name(g, a)} v {name(g, b)} -> {name(g, w)}" for a, b, w in rnd))
        for kind, moves in h.moves.items():
            st.markdown(f"**{kind.title()}**")
            st.write(", ".join(f"{name(g, c)} (Tier {t} {d})" for c, t, d in moves))


def screen_club(g: Game) -> None:
    ids = sorted(g.world.clubs, key=lambda c: name(g, c))
    current = st.session_state.get("view_club") or g.club_id
    cid = st.selectbox("Club", ids, index=ids.index(current), format_func=lambda c: name(g, c))
    st.session_state["view_club"] = cid
    club = g.world.clubs[cid]
    i = club.identity
    st.subheader(i.name if i else cid)
    if i:
        st.write(f"{i.nickname} - founded {i.founded} - {i.ground} - colors {i.colors[0]} and "
                 f"{i.colors[1]}")
    st.write(f"{club.market}, {club.state} - Tier {club.tier} {club.division}")
    cols = st.columns(5)
    cols[0].metric("Attack", f"{club.attack:.1f}")
    cols[1].metric("Defense", f"{club.defense:.1f}")
    cols[2].metric("Edge", f"{club.edge:+.1f}")
    cols[3].metric("Morale", f"{club.morale:+.2f}")
    cols[4].metric("Cash", dollars(club.cash_cents))
    cfg, o = g.world.config, club.owner
    if o:
        cols = st.columns(5)
        cols[0].metric("Owner", o.owner_type.replace("_", " "))
        cols[1].metric("Wealth", dollars(o.wealth_cents))
        cols[2].metric("Confidence", f"{o.confidence:.2f}")
        cols[3].metric("Head coach", coach_band(club.coach.quality, cfg) if club.coach else "-")
        cols[4].metric("General manager", gm_band(club.gm.s, cfg) if club.gm else "-")
    if in_league(g, cid):
        st.write(f"Squad budget {dollars(squad_budget_cents(club, g.world))}; owner's figure this "
                 f"season {dollars(o.figure_cents)}; objective "
                 f"{(o.objective or '-').replace('_', ' ')}")
    staff = [(label, x) for label, x in (("Head coach", club.coach), ("General manager", club.gm)) if x]
    if staff:
        st.write("; ".join(f"{label}: {dollars(x.wage_cents)} a season to {x.contract_end}"
                           for label, x in staff if x.contract_end is not None))
    squad = squad_of(cid, g.world)
    if squad:
        xi = {p.player_id for p in best_xi(club, g.world)} if in_league(g, cid) else set()
        roles = squad_roles(squad, g.world)
        st.dataframe(pd.DataFrame(
            [{"XI": "*" if p.player_id in xi else "", "Player": p.name or p.player_id,
              "Role": roles[p.player_id], "Pos": p.position, "Age": p.age, "Ability": p.ability,
              "Home": (p.home_metro or "abroad").split("-")[0], "Home-grown": p.home_grown,
              "Wage": dollars(p.wage_cents), "Contract to": p.contract_end} for p in
             sorted(squad, key=lambda p: (POSITIONS.index(p.position),
                                          -p.ability))]),
            hide_index=True)
    else:
        st.write("No players: the club is in the Tier 4 pool.")


KIND_LABELS = {"signing": "Signing", "sale": "Sale", "fill": "Signing (fill)",
               "release": "Release", "abroad": "Left for abroad"}


def screen_window(g: Game) -> None:
    window = g.world.last_window or {}
    lines = window.get("detail", [])
    st.subheader(f"Transfer window, July {g.world.season_year}")
    if not lines:
        st.write("No window yet: the first runs at the end of this season.")
        return
    counts = {k: sum(x["kind"] == k for x in lines) for k in KIND_LABELS}
    cols = st.columns(len(KIND_LABELS))
    for col, (k, label) in zip(cols, KIND_LABELS.items()):
        col.metric(label, counts[k])
    mine = st.checkbox("Only my club", key="window_mine", value=False)
    kinds = st.multiselect("Moves", list(KIND_LABELS), default=list(KIND_LABELS),
                           format_func=KIND_LABELS.get, key="window_kinds")
    where = lambda c, gone: name(g, c) if c else gone
    label = lambda x: ({"to": "Buy", "from": "Sale"}.get(
        "to" if x["to"] == g.club_id else "from" if x["from"] == g.club_id else "", "Transfer")
        if x["kind"] == "sale" else KIND_LABELS[x["kind"]])          # your club's side (BM.7a)
    rows = [x for x in lines if x["kind"] in kinds
            and (not mine or g.club_id in (x["from"], x["to"]))]
    st.dataframe(pd.DataFrame(
        [{"Move": label(x), "Player": x["name"], "Pos": x["position"],
          "Age": x["age"], "Ability": x["ability"], "From": where(x["from"], "free agent"),
          "To": where(x["to"], "abroad" if x["kind"] == "abroad" else "free agent"),
          "Fee": dollars(x["fee_cents"]) if x["fee_cents"] else "",
          "Wage": dollars(x["wage_cents"]), "Top reason": x["reason"]} for x in rows]),
        hide_index=True)
    st.caption("Fee: the transfer fee for a sale or a departure abroad, the buyout for a "
               "release. Top reason: where the move he made beat his next-best alternative most "
               "(money, playing time, market or home).")


def screen_finances(g: Game) -> None:
    year = g.world.season_year
    money: dict[str, int] = {}
    for e in g.ledger:
        if e.account == g.club_id and season_of(e.day, g.world) == year:
            money[e.cat.value] = money.get(e.cat.value, 0) + e.cents
    revenue = sum(v for k, v in money.items() if Cat(k) in REVENUE_CATS and v > 0)
    owner_cats = {Cat.OWNER_EQUITY.value, Cat.OWNER_DIVIDEND.value}
    owner = sum(v for k, v in money.items() if k in owner_cats)
    costs = -sum(v for k, v in money.items() if v < 0 and k not in owner_cats)
    figure, cover = owner_money_cents(g)
    st.subheader(f"Season {year} so far")
    cols = st.columns(5)
    cols[0].metric("Revenue", dollars(revenue))
    cols[1].metric("Costs", dollars(costs))
    cols[2].metric("Owner money", dollars(owner))
    cols[3].metric("Owner figure", dollars(figure))
    cols[4].metric("Owner cover", dollars(cover))
    if money:
        st.dataframe(pd.DataFrame([{"Category": k, "Amount": dollars(v)}
                                   for k, v in sorted(money.items())]), hide_index=True)
    past = g.history[-APP["finance_seasons"]:]
    if past:
        st.subheader("Past seasons")
        st.dataframe(pd.DataFrame([{
            "Season": h.season_year, "Tier": h.tier, "Revenue": dollars(h.revenue_cents),
            "Costs": dollars(-sum(v for v in h.money.values() if v < 0)),
            "Profit": dollars(h.profit_cents), "Owner money": dollars(h.owner_cents),
            "Figure": dollars(h.figure_cents), "Cover": dollars(h.cover_cents),
            "End cash": dollars(h.end_cash_cents)} for h in reversed(past)]), hide_index=True)


def _table_winner(h) -> str | None:
    """The club top of Tier 1's table in a finished season (not the champion: BM.7a)."""
    key = next((k for k in h.tables if k.startswith("1 ")), None)
    return h.tables[key][0].club_id if key and h.tables[key] else None


def screen_history(g: Game) -> None:
    if not g.history:
        st.info("No finished seasons yet.")
        return
    st.caption(f"The Tier 1 title goes to the winner of a playoff among the top "
               f"{g.world.config['movement']['title_playoff_clubs']} of the table, so the "
               "champion is not always the club that finished first.")
    titles = sum(h.title for h in g.history)
    cols = st.columns(3)
    cols[0].metric("Seasons", len(g.history))
    cols[1].metric("Titles (playoff)", titles)
    cols[2].metric("Best finish in Tier 1",
                   min((h.position for h in g.history if h.tier == 1), default="-"))
    st.dataframe(pd.DataFrame([{
        "Season": h.season_year, "Tier": h.tier, "Division": h.division,
        "Finish": h.position, "Points": h.row.points if h.row else None,
        "Tier 1 table winner": name(g, top) if (top := _table_winner(h)) else "",
        "Title playoff champion": name(g, h.champion_id) if h.champion_id else "",
        "Your title": "playoff champions" if h.title else "", "Moved": h.movement or "",
        "Owner money": dollars(h.owner_cents), "Figure": dollars(h.figure_cents),
        "Cover": dollars(h.cover_cents)} for h in g.history]),
        hide_index=True)
    st.markdown("**Tier path** (1 is the top)")
    st.line_chart(pd.DataFrame({"Tier": [h.tier for h in g.history] + [g.world.clubs[g.club_id].tier]},
                               index=[h.season_year for h in g.history] + [g.world.season_year]))


# --- page -----------------------------------------------------------------------------------------

def main() -> None:
    st.set_page_config(page_title="Open Pyramid", layout="wide")
    sidebar()
    for kind, text in st.session_state.pop("messages", []):
        getattr(st, kind)(text)
    g = game()
    if g is None:
        st.title("Open Pyramid")
        st.write("Start a new game or load a save from the sidebar.")
        return
    st.session_state.setdefault("screen", "Home")
    screen = st.radio("Screen", SCREENS, horizontal=True, key="screen",
                      label_visibility="collapsed")
    {"Home": screen_home, "Decisions": screen_decisions, "League": screen_league,
     "Club": screen_club, "Window": screen_window, "Finances": screen_finances,
     "History": screen_history}[screen](g)


main()
