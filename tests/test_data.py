"""Data-shape checks on the input files. These pass now and guard every later edit."""
import csv
import tomllib
from collections import Counter


def rows(data_dir, name):
    with open(data_dir / name, newline="") as f:
        return list(csv.DictReader(f))


def test_pyramid_shape(data_dir):
    clubs = rows(data_dir, "clubs.csv")
    assert len(clubs) == 120
    assert len({c["club_id"] for c in clubs}) == 120
    by_league = Counter((c["tier"], c["division"]) for c in clubs)
    assert by_league[("1", "National")] == 20
    assert by_league[("2", "East")] == 18 and by_league[("2", "West")] == 18
    t3 = {k: v for k, v in by_league.items() if k[0] == "3"}
    assert len(t3) == 4 and all(v == 16 for v in t3.values())


def test_club_values_in_range(data_dir):
    cfg = tomllib.load(open(data_dir / "config.toml", "rb"))
    lo, hi = cfg["market"]["culture_min"], cfg["market"]["culture_max"]
    for c in rows(data_dir, "clubs.csv"):
        assert lo <= float(c["culture_seed"]) <= hi, c["club_id"]
        assert 0 < float(c["market_share"]) <= 1, c["club_id"]
        assert int(c["metro_pop"]) > 0
        assert 24 < float(c["lat"]) < 50 and -125 < float(c["lon"]) < -66, c["club_id"]


def test_every_state_has_divisions(data_dir):
    states = {r["state"]: r for r in rows(data_dir, "state_divisions.csv")}
    for c in rows(data_dir, "clubs.csv"):
        assert c["state"] in states, c["state"]
        if c["tier"] == "2":
            assert states[c["state"]]["tier2_conference"] == c["division"], c["club_id"]
        if c["tier"] == "3":
            assert states[c["state"]]["tier3_region"] == c["division"], c["club_id"]


def test_tiers_file(data_dir):
    tiers = rows(data_dir, "tiers.csv")
    assert [t["tier"] for t in tiers] == ["1", "2", "3"]
    for t in tiers:
        for line in ("attendance", "ticket_yield", "commercial", "other"):
            assert float(t[f"{line}_min_pct"]) < 1 < float(t[f"{line}_max_pct"])


def test_media_shares_sum_to_one(data_dir):
    m = tomllib.load(open(data_dir / "config.toml", "rb"))["media"]
    assert abs(sum(m["tier_shares"]) - 1) < 1e-9
    assert abs(sum(m["tier1_split"].values()) - 1) < 1e-9


def test_pool_clubs_file(data_dir):
    cfg = tomllib.load(open(data_dir / "config.toml", "rb"))
    pool = rows(data_dir, "pool_clubs.csv")
    assert len(pool) == cfg["tier4"]["generated_pool_clubs"]
    states = {r["state"] for r in rows(data_dir, "state_divisions.csv")}
    league_metros = {c["metro"] for c in rows(data_dir, "clubs.csv")}
    lo, hi = cfg["market"]["culture_min"], cfg["market"]["culture_max"]
    for c in pool:
        assert c["tier"] == str(cfg["tier4"]["tier"]) and c["division"] == cfg["tier4"]["division"]
        assert c["state"] in states and c["metro"] not in league_metros, c["club_id"]
        assert lo <= float(c["culture_seed"]) <= hi and int(c["metro_pop"]) > 0
        assert 24 < float(c["lat"]) < 50 and -125 < float(c["lon"]) < -66


def test_every_market_has_place_words(data_dir):
    names = tomllib.load(open(data_dir / "names.toml", "rb"))
    for c in rows(data_dir, "clubs.csv") + rows(data_dir, "pool_clubs.csv"):
        assert f'{c["market"]}|{c["state"]}' in names["places"], c["market"]


def test_metro_sports_covers_every_metro(data_dir):
    rows = {r["metro"]: r for r in csv.DictReader(open(data_dir / "metro_sports.csv"))}
    for c in csv.DictReader(open(data_dir / "clubs.csv")):
        assert c["metro"] in rows, c["metro"]
    for r in rows.values():
        for k in ("nfl", "mlb", "nba", "nhl"):
            assert 0 <= int(r[k]) <= 3, (r["metro"], k)
    ny = rows["New York-Newark-Jersey City"]
    assert sum(int(ny[k]) for k in ("nfl", "mlb", "nba", "nhl")) == 9
    for r in rows.values():
        names = [n for n in r["colleges"].split("; ") if n]
        assert int(r["p4_college"]) == len(names), r["metro"]
    assert rows["Austin-Round Rock-San Marcos"]["colleges"] == "Texas"


def test_player_name_lists():
    """BM.2: four non-empty name lists without repeats, and a real-player blocklist."""
    import tomllib
    from pathlib import Path
    names = tomllib.loads((Path(__file__).resolve().parent.parent / "data" / "names.toml").read_text())
    lists = names["player_names"]
    assert set(lists) == {"domestic_first", "domestic_last", "import_first", "import_last"}
    for key, words in lists.items():
        assert len(words) >= 50 and len(words) == len(set(words)), key
        assert all(isinstance(w, str) and w.strip() == w and w for w in words), key
    players = names["blocklist"]["players"]
    assert players and all(isinstance(n, str) and n for n in players)
