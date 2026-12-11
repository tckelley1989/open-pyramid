"""Step B0.4: the Streamlit interface, driven headless with streamlit's AppTest."""
import copy
from datetime import date
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402

from conftest import skip_preseason
from pyramid.decisions import AUTO  # noqa: E402
from pyramid.game import advance, decide, new_game  # noqa: E402
from pyramid.saves import list_saves, save_game  # noqa: E402
from pyramid.world import load_world  # noqa: E402

APP = str(Path(__file__).resolve().parent.parent / "app.py")
SEED = 42
TIMEOUT = 180


@pytest.fixture(autouse=True)
def save_file(tmp_path, monkeypatch):
    path = tmp_path / "saves.sqlite"
    monkeypatch.setenv("OPEN_PYRAMID_SAVE_FILE", str(path))
    return path


@pytest.fixture(scope="module")
def base_game(data_dir):
    world = load_world(data_dir, 2030, np.random.default_rng(SEED))
    cid = next(lg.club_ids[0] for lg in world.leagues if lg.tier == 2)
    return skip_preseason(new_game(data_dir, SEED, 2030, cid))     # from season 1's July 1


@pytest.fixture(scope="module")
def point_game(base_game):
    g = copy.deepcopy(base_game)
    while not any(p.decision_id == "season_budget" for p in g.pending):
        for p in list(g.pending):                     # BM.5: a firing suggestion, on Auto
            decide(g, p.decision_id, dict(AUTO))
        advance(g, "decision")
    for p in list(g.pending):                         # BM.5: the objective, and a firing
        if p.decision_id != "season_budget":          # suggestion after the season's end
            decide(g, p.decision_id, dict(AUTO))
    return g


def app_with(game=None):
    at = AppTest.from_file(APP, default_timeout=TIMEOUT)
    if game is not None:
        at.session_state["game"] = copy.deepcopy(game)
    at.run()
    assert not at.exception, at.exception
    return at


def go(at, screen):
    at.radio(key="screen").set_value(screen).run()
    assert not at.exception, at.exception
    return at


def test_start_screen_and_new_game(base_game):
    at = app_with()
    assert at.title[0].value == "Open Pyramid"
    at.selectbox(key="new_club").set_value(base_game.club_id)
    at.button[0].click().run()          # Start
    assert not at.exception, at.exception
    g = at.session_state["game"]
    assert g.club_id == base_game.club_id and g.seed == SEED and g.day == date(2030, 6, 1)  # BM.7a
    assert [m.label for m in at.metric][:2] == ["Date", "Cash"]


@pytest.mark.parametrize("screen", ["Home", "Decisions", "League", "Club", "Window", "Finances",
                                    "History"])
def test_every_screen_renders(base_game, screen):
    at = app_with(base_game)
    go(at, screen)


def test_screens_after_a_season(point_game):
    g = copy.deepcopy(point_game)
    decide(g, "season_budget", dict(AUTO))
    advance(g, "season")
    advance(g, "month")
    at = go(app_with(g), "League")
    assert any("Season 2030 final" == s.value for s in at.subheader)
    assert any("so far" in s.value for s in at.subheader)
    for screen in ("Club", "Finances", "History"):
        go(at, screen)
    assert at.metric[0].label == "Seasons" and at.metric[0].value == "1"


def test_advance_buttons(base_game):
    at = app_with(base_game)
    next(b for b in at.button if b.label == "A month").click().run()
    assert not at.exception, at.exception
    assert at.session_state["game"].day == date(2030, 8, 1)
    assert any("Next:" in m.value for m in at.markdown)


def test_budget_decision(point_game):
    at = go(app_with(point_game), "Decisions")
    at.number_input(key="owner_figure").set_value(250_000.0).run()
    at.button(key="confirm_budget").click().run()
    assert not at.exception, at.exception
    g = at.session_state["game"]
    assert g.pending == [] and g.decisions["season_budget"] == {"owner_figure_usd": 250_000.0}
    assert g.world.clubs[g.club_id].owner.chosen_cents == 25_000_000


def test_travel_policy_decision(base_game):
    at = go(app_with(base_game), "Decisions")
    at.checkbox(key="travel_auto").uncheck().run()
    at.selectbox(key="t_mode").set_value("charter").run()
    at.selectbox(key="t_hotel").set_value("premium").run()
    at.button(key="confirm_travel").click().run()
    assert not at.exception, at.exception
    g = at.session_state["game"]
    p = g.world.clubs[g.club_id].travel_policy
    assert (p.far_mode, p.hotel) == ("charter", "premium")
    at.checkbox(key="travel_auto").check().run()
    at.button(key="confirm_travel").click().run()
    assert at.session_state["game"].world.clubs[g.club_id].travel_policy is None


def test_save_and_load(base_game, save_file):
    at = app_with(base_game)
    at.text_input(key="save_label").input("before July")
    next(b for b in at.button if b.label == "Save game").click().run()
    assert not at.exception, at.exception
    (info,) = list_saves(save_file)
    assert info.label == "before July" and info.club_id == base_game.club_id
    next(b for b in at.button if b.label == "A week").click().run()
    assert at.session_state["game"].day == date(2030, 7, 8)
    at.selectbox(key="load_id").set_value(info.save_id)
    next(b for b in at.button if b.label == "Load game").click().run()
    assert not at.exception, at.exception
    assert at.session_state["game"].day == date(2030, 7, 1)


def test_season_end_autosaves(point_game, save_file):
    g = copy.deepcopy(point_game)
    decide(g, "season_budget", dict(AUTO))
    at = app_with(g)
    next(b for b in at.button if b.label == "End of season").click().run()
    assert not at.exception, at.exception
    assert at.session_state["game"].world.season_year == 2031
    assert [s.label for s in list_saves(save_file)] == ["Auto: end of season 2030"]


def test_blocked_decision_shows(point_game):
    g = copy.deepcopy(point_game)
    advance(g, "season")                 # runs to June 15, then waits
    at = app_with(g)
    assert any("the clock is waiting" in w.value for w in at.warning)


def test_existing_save_file_lists(base_game, save_file):
    save_game(base_game, save_file, "earlier")
    at = app_with()
    assert at.selectbox(key="load_id").value == 1


# --- hosted play --------------------------------------------------------------------------------

@pytest.fixture
def hosted(monkeypatch):
    monkeypatch.setenv("OPEN_PYRAMID_SAVE_KEY", "k" * 32)


def test_hosted_never_writes_a_save_file(point_game, save_file, hosted):
    g = copy.deepcopy(point_game)
    decide(g, "season_budget", dict(AUTO))
    at = app_with(g)
    assert not any(b.label == "Save game" for b in at.button)
    next(b for b in at.button if b.label == "End of season").click().run()
    assert not at.exception, at.exception
    assert at.session_state["game"].world.season_year == 2031
    assert not save_file.exists()
    assert any("Download a save" in i.value for i in at.info)


def test_hosted_ignores_an_existing_save_file(base_game, save_file, hosted):
    save_game(base_game, save_file, "someone else's")
    at = app_with()
    assert not any(s.key == "load_id" for s in at.selectbox)


def test_short_save_key_is_refused(monkeypatch):
    monkeypatch.setenv("OPEN_PYRAMID_SAVE_KEY", "short")
    at = AppTest.from_file(APP, default_timeout=TIMEOUT)
    at.run()
    assert at.exception


def test_club_screen_shows_player_names(base_game):
    from pyramid.players import squad_of
    at = go(app_with(base_game), "Club")
    shown = set(at.dataframe[0].value["Player"])
    assert shown == {p.name for p in squad_of(base_game.club_id, base_game.world)}


def test_club_screen_shows_general_manager_band(base_game):
    from pyramid.staff import band
    at = go(app_with(base_game), "Club")
    gm = base_game.world.clubs[base_game.club_id].gm
    shown = {m.label: m.value for m in at.metric}
    assert shown["General manager"] == band(gm.s, base_game.world.config)


def test_window_screen_lists_moves(base_game):
    at = go(app_with(base_game), "Window")
    lines = base_game.world.last_window["detail"]
    assert len(at.dataframe[0].value) == len(lines)
    at.checkbox(key="window_mine").check().run()
    assert not at.exception, at.exception
    mine = [x for x in lines if base_game.club_id in (x["from"], x["to"])]
    assert len(at.dataframe[0].value) == len(mine)


def test_club_screen_shows_owner_staff_and_roles(base_game):
    at = go(app_with(base_game), "Club")
    labels = [m.label for m in at.metric]
    assert {"Owner", "Wealth", "Confidence", "Head coach", "General manager"} <= set(labels)
    table = at.dataframe[0].value
    assert set(table["Role"]) <= {"starter", "rotation", "bench"} and "Wage" in table and \
        "Contract to" in table


def test_window_screen_labels_from_your_side(base_game):
    """BM.7a: a sale to your club shows as your buy."""
    g = copy.deepcopy(base_game)
    other = next(c for c in g.world.clubs if c != g.club_id)
    line = {"kind": "sale", "player_id": "p1", "name": "A Player", "position": "MF", "age": 25,
            "ability": 90, "from": other, "to": g.club_id, "fee_cents": 5, "wage_cents": 9,
            "reason": "money"}
    g.world.last_window = {"detail": [line, {**line, "from": g.club_id, "to": other}]}
    at = go(app_with(g), "Window")
    assert list(at.dataframe[0].value["Move"]) == ["Buy", "Sale"]


def test_history_labels_table_winner_and_playoff_champion(point_game):
    g = copy.deepcopy(point_game)
    decide(g, "season_budget", dict(AUTO))
    while not g.history:
        for p in list(g.pending):
            decide(g, p.decision_id, dict(AUTO))
        advance(g, "season")
    at = go(app_with(g), "History")
    table = at.dataframe[0].value
    assert {"Tier 1 table winner", "Title playoff champion"} <= set(table.columns)
    assert any("playoff among the top" in c.value for c in at.caption)
