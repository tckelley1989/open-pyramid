"""Saves: many games in one SQLite file.

Spec: docs/phase_b_spec.md, section "Saves".
A save is a pickled Game (the numpy generator state included), so only load files you made.
A save file for download is signed with a server key, and upload checks the signature before
anything is unpickled.
"""

from __future__ import annotations

import hashlib
import hmac
import pickle
import sqlite3
import zlib
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pyramid.game import Game

SCHEMA = """
CREATE TABLE IF NOT EXISTS saves (
    save_id INTEGER PRIMARY KEY AUTOINCREMENT,
    label TEXT NOT NULL,
    created TEXT NOT NULL,
    seed INTEGER,
    club_id TEXT,
    season_year INTEGER NOT NULL,
    day TEXT NOT NULL,
    game BLOB NOT NULL
);
CREATE TABLE IF NOT EXISTS seasons (
    save_id INTEGER NOT NULL REFERENCES saves(save_id),
    season_year INTEGER NOT NULL,
    club_id TEXT NOT NULL,
    tier INTEGER NOT NULL,
    division TEXT NOT NULL,
    position INTEGER,
    points INTEGER,
    title INTEGER NOT NULL,
    movement TEXT,
    new_tier INTEGER NOT NULL,
    revenue_cents INTEGER NOT NULL,
    owner_cents INTEGER NOT NULL,
    profit_cents INTEGER NOT NULL,
    end_cash_cents INTEGER NOT NULL,
    PRIMARY KEY (save_id, season_year)
);
"""

SAVE_MAGIC = b"OPSAVE1\n"                    # file format tag, not a tunable
TAG_BYTES = hashlib.sha256().digest_size


@dataclass(frozen=True)
class SaveInfo:
    save_id: int
    label: str
    created: str          # local time, ISO format
    seed: int | None
    club_id: str | None
    season_year: int
    day: str              # the next day to run, ISO format


def _connect(path: Path) -> sqlite3.Connection:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path)
    con.executescript(SCHEMA)
    return con


def save_game(game: Game, path: Path, label: str) -> int:
    """Store the whole game, and a row per finished season; return the new save_id."""
    blob = pickle.dumps(game, protocol=pickle.HIGHEST_PROTOCOL)
    created = datetime.now().isoformat(timespec="seconds")
    con = _connect(path)
    try:
        with con:
            cur = con.execute(
                "INSERT INTO saves (label, created, seed, club_id, season_year, day, game) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (label, created, game.seed, game.club_id, game.world.season_year,
                 game.day.isoformat(), blob))
            save_id = int(cur.lastrowid)
            con.executemany(
                "INSERT INTO seasons VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                [(save_id, h.season_year, h.club_id, h.tier, h.division, h.position,
                  h.row.points if h.row else None, int(h.title), h.movement, h.new_tier,
                  h.revenue_cents, h.owner_cents, h.profit_cents, h.end_cash_cents)
                 for h in game.history])
    finally:
        con.close()
    return save_id


def autosave(game: Game, path: Path) -> int:
    """The season-end save."""
    return save_game(game, path, f"Auto: end of season {game.world.season_year - 1}")


def load_game(path: Path, save_id: int) -> Game:
    """The game exactly as it was saved."""
    if not Path(path).exists():
        raise FileNotFoundError(f"no save file at {path}")
    con = _connect(path)
    try:
        row = con.execute("SELECT game FROM saves WHERE save_id = ?", (save_id,)).fetchone()
    finally:
        con.close()
    if row is None:
        raise KeyError(f"no save {save_id} in {path}")
    return pickle.loads(row[0])


def list_saves(path: Path) -> list[SaveInfo]:
    """Every save in the file, newest first."""
    if not Path(path).exists():
        return []
    con = _connect(path)
    try:
        rows = con.execute("SELECT save_id, label, created, seed, club_id, season_year, day "
                           "FROM saves ORDER BY save_id DESC").fetchall()
    finally:
        con.close()
    return [SaveInfo(*r) for r in rows]


def season_rows(path: Path, save_id: int) -> list[dict]:
    """The seasons table rows stored with one save, oldest first."""
    con = _connect(path)
    try:
        con.row_factory = sqlite3.Row
        rows = con.execute("SELECT * FROM seasons WHERE save_id = ? ORDER BY season_year",
                           (save_id,)).fetchall()
    finally:
        con.close()
    return [dict(r) for r in rows]


def _tag(key: bytes, body: bytes) -> bytes:
    return hmac.new(key, SAVE_MAGIC + body, hashlib.sha256).digest()


def pack_game(game: Game, key: bytes) -> bytes:
    """The whole game as a signed save file for download."""
    if not key:
        raise ValueError("a save key is required")
    body = zlib.compress(pickle.dumps(game, protocol=pickle.HIGHEST_PROTOCOL))
    return SAVE_MAGIC + _tag(key, body) + body


def unpack_game(data: bytes, key: bytes) -> Game:
    """A game from a save file, refused unless this key signed it."""
    if not key:
        raise ValueError("a save key is required")
    if not data.startswith(SAVE_MAGIC) or len(data) <= len(SAVE_MAGIC) + TAG_BYTES:
        raise ValueError("not an Open Pyramid save file")
    tag = data[len(SAVE_MAGIC):len(SAVE_MAGIC) + TAG_BYTES]
    body = data[len(SAVE_MAGIC) + TAG_BYTES:]
    if not hmac.compare_digest(tag, _tag(key, body)):
        raise ValueError("this save was not made by this server")
    return pickle.loads(zlib.decompress(body))
