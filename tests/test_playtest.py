"""The playtest CLI's output (tools/playtest.py), from playtest round 3 (BM.7a)."""
import copy
import importlib.util
from argparse import Namespace
from pathlib import Path

import numpy as np
import pytest

from pyramid.game import new_game
from pyramid.world import load_world

SEED = 31


def _load_playtest():
    path = Path(__file__).resolve().parent.parent / "tools" / "playtest.py"
    spec = importlib.util.spec_from_file_location("playtest", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


playtest = _load_playtest()


@pytest.fixture(scope="module")
def june(data_dir):
    """A new game on June 1, season 1's budget and objective waiting."""
    world = load_world(data_dir, 2030, np.random.default_rng(SEED))
    cid = next(lg.club_ids[0] for lg in world.leagues if lg.tier == 2)
    return new_game(data_dir, SEED, 2030, cid)


def _line(kind, frm, to, fee=0):
    return {"kind": kind, "player_id": "p1", "name": "A Player", "position": "MF", "age": 25,
            "ability": 90, "from": frm, "to": to, "fee_cents": fee, "wage_cents": 100_000_00,
            "reason": "money"}


def test_window_labels_from_your_side(june, capsys):
    """A sale to your club is your buy; a sale from it is your sale; others' are transfers."""
    g = copy.deepcopy(june)
    other = next(c for c in g.world.clubs if c != g.club_id)
    g.world.last_window = {"detail": [_line("sale", other, g.club_id, 5),
                                      _line("sale", g.club_id, other, 7),
                                      _line("sale", other, other, 9)]}
    playtest.show_window(g, mine=False, kind=None)
    moves = [row.split()[0] for row in capsys.readouterr().out.splitlines()[2:5]]
    assert moves == ["buy", "sale", "transfer"]


def test_decide_auto_says_what_it_chose(june, capsys):
    g = copy.deepcopy(june)
    playtest.cmd_decide(Namespace(what="budget", args=["auto"]), g)
    playtest.cmd_decide(Namespace(what="objective", args=["auto"]), g)
    out = capsys.readouterr().out
    assert "season_budget: auto chose next season's owner figure $" in out
    assert "season_objective: auto chose next season's objective " in out


def test_status_shows_the_decided_figure_and_objective_at_once(june, capsys):
    g = copy.deepcopy(june)
    playtest.cmd_decide(Namespace(what="budget", args=["1000000"]), g)
    playtest.cmd_decide(Namespace(what="objective", args=["survival"]), g)
    capsys.readouterr()
    playtest.show_status(g)
    assert "Decided for season 1: owner figure $1,000,000, objective survival" in \
        capsys.readouterr().out


@pytest.fixture(scope="module")
def one_season(june):
    from pyramid.decisions import AUTO
    from pyramid.game import advance, decide
    g = copy.deepcopy(june)
    while not g.history:
        for p in list(g.pending):
            decide(g, p.decision_id, dict(AUTO))
        advance(g, "season")
    return g


def test_history_champion_is_the_title_playoff_winner(one_season, capsys):
    """The champion column is the title playoff's winner (it was: the testers saw the table
    winner differ from it), and both are labelled so neither is mistaken for the other."""
    g = one_season
    (h,) = g.history
    final = h.title_rounds[-1]                           # the final: one tie
    assert h.champion_id == final[0][2]
    t1 = h.tables[next(k for k in h.tables if k.startswith("1 "))]
    playtest.show_history(g)
    out = capsys.readouterr().out
    assert "winner of a playoff among the top" in out
    assert (f"Tier 1 table winner {playtest.name(g, t1[0].club_id)}, title playoff champion "
            f"{playtest.name(g, h.champion_id)}") in out
