"""Step B0.3: season summaries, the trimmed ledger and SQLite saves."""
import copy
from datetime import date

import numpy as np
import pytest

from pyramid.decisions import AUTO
from pyramid.finance import Cat
from pyramid.game import advance, decide, new_game
from pyramid.report import season_of
from pyramid.saves import autosave, list_saves, load_game, save_game, season_rows
from pyramid.world import load_world

SEED = 12


@pytest.fixture(scope="module")
def after_one(data_dir):
    """A game owning a Tier 3 club, one season played on Auto."""
    world = load_world(data_dir, 2030, np.random.default_rng(SEED))
    cid = next(lg.club_ids[0] for lg in world.leagues if lg.tier == 3)
    game = new_game(data_dir, SEED, 2030, cid)
    while not game.history:
        advance(game, "season")
        for p in list(game.pending):
            decide(game, p.decision_id, dict(AUTO))
    return game


def test_new_game_records_seed(after_one):
    assert after_one.seed == SEED


def test_ledger_keeps_only_the_new_season(after_one):
    g = after_one
    assert g.world.season_year == 2031 and g.day == date(2031, 7, 1)
    assert g.ledger and all(season_of(e.day, g.world) == 2031 for e in g.ledger)
    assert {e.cat for e in g.ledger} <= {Cat.TRANSFER, Cat.OWNER_EQUITY, Cat.OWNER_DIVIDEND}
    assert all(e.cat == Cat.TRANSFER or e.memo in ("owner investment", "owner dividend")
               for e in g.ledger)            # only the rollover so far: figures (BM.7a), window


def test_season_summary(after_one):
    g = after_one
    (h,) = g.history
    assert h.season_year == 2030 and h.club_id == g.club_id
    assert h.tier == 3 and h.league_size == 16 and 1 <= h.position <= 16
    assert h.row.club_id == g.club_id and h.row.played == 30
    assert h.tables[f"{h.tier} {h.division}"][h.position - 1] == h.row
    assert h.title is False and h.champion_id
    assert (h.new_tier, h.new_division) == (g.world.clubs[g.club_id].tier,
                                            g.world.clubs[g.club_id].division)
    if h.position == 1:
        assert h.movement == "promoted" and h.new_tier == 2
    elif h.position == h.league_size:
        assert h.movement == "relegated"
    else:
        assert h.movement is None
    assert h.profit_cents + h.owner_cents == sum(h.money.values())
    assert h.revenue_cents > 0       # owner money can be negative: dividends
    assert len(h.title_rounds) == 3 and len(h.promotion_rounds) == 4
    assert len(h.moves["promoted"]) == len(h.moves["relegated"])


def test_save_and_load(after_one, tmp_path):
    path = tmp_path / "games.sqlite"
    assert list_saves(path) == []
    first = save_game(after_one, path, "first")
    g2 = copy.deepcopy(after_one)
    advance(g2, "week")
    second = save_game(g2, path, "second")
    saves = list_saves(path)
    assert [s.save_id for s in saves] == [second, first]
    assert (saves[0].seed, saves[0].club_id, saves[0].season_year, saves[0].day) == \
        (SEED, after_one.club_id, 2031, "2031-07-08")
    loaded = load_game(path, first)
    assert loaded.day == after_one.day and loaded.history == after_one.history
    assert loaded.rng.bit_generator.state == after_one.rng.bit_generator.state
    assert load_game(path, second).day == date(2031, 7, 8)


def test_seasons_table(after_one, tmp_path):
    path = tmp_path / "games.sqlite"
    save_id = save_game(after_one, path, "x")
    (row,) = season_rows(path, save_id)
    h = after_one.history[0]
    assert (row["season_year"], row["tier"], row["position"], row["points"], row["title"]) == \
        (2030, h.tier, h.position, h.row.points, 0)
    assert row["profit_cents"] == h.profit_cents


def test_autosave_label(after_one, tmp_path):
    path = tmp_path / "games.sqlite"
    autosave(after_one, path)
    assert list_saves(path)[0].label == "Auto: end of season 2030"


def test_missing_save(after_one, tmp_path):
    with pytest.raises(FileNotFoundError):
        load_game(tmp_path / "none.sqlite", 1)
    path = tmp_path / "games.sqlite"
    save_game(after_one, path, "x")
    with pytest.raises(KeyError):
        load_game(path, 99)


# --- signed save files for hosted play ---------------------------------------------------------

KEY = b"k" * 32


def test_packed_save_continues_like_the_original(after_one):
    from pyramid.saves import pack_game, unpack_game
    original, loaded = copy.deepcopy(after_one), unpack_game(pack_game(after_one, KEY), KEY)
    for g in (original, loaded):
        advance(g, "month")
    assert loaded.day == original.day
    assert [(e.day, e.account, e.cat, e.cents) for e in loaded.ledger] == \
        [(e.day, e.account, e.cat, e.cents) for e in original.ledger]


def test_packed_save_refuses_other_keys_and_edits(after_one):
    from pyramid.saves import pack_game, unpack_game
    data = pack_game(after_one, KEY)
    with pytest.raises(ValueError, match="not made by this server"):
        unpack_game(data, b"x" * 32)
    edited = data[:-1] + bytes([data[-1] ^ 1])
    with pytest.raises(ValueError, match="not made by this server"):
        unpack_game(edited, KEY)
    with pytest.raises(ValueError, match="not an Open Pyramid save"):
        unpack_game(b"garbage", KEY)
    with pytest.raises(ValueError, match="save key is required"):
        unpack_game(data, b"")


def test_season_summaries_reconcile(data_dir):
    """Bug 4: end cash was taken after the rollover, so it included next July's window and
    seasons did not add up. Over three seasons: start cash + profit + owner money = end
    cash, to the cent, where start cash is the previous season's end cash (or opening cash)."""
    world = load_world(data_dir, 2030, np.random.default_rng(SEED + 1))
    cid = next(lg.club_ids[3] for lg in world.leagues if lg.tier == 3)   # a star there goes abroad
    game = new_game(data_dir, SEED + 1, 2030, cid)
    start = game.world.clubs[cid].cash_cents
    star = max((p for p in game.world.players.values() if p.club_id == cid and p.home_grown),
               key=lambda p: p.ability)
    star.ability = star.potential = 200        # sold abroad at the first rollover: a July fee
    while len(game.history) < 3:
        advance(game, "season")
        for p in list(game.pending):
            decide(game, p.decision_id, dict(AUTO))
    window_fees = 0
    for h in game.history:
        assert start + h.profit_cents + h.owner_cents == h.end_cash_cents, h.season_year
        window_fees += h.money.get(Cat.TRANSFER.value, 0) != 0
        start = h.end_cash_cents
    assert window_fees            # a July window moved this club's cash, so the check bites
