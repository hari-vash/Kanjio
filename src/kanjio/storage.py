import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from kanjio.schemas import Card
from kanjio.paths import db_path

SCHEMA_VERSION = 1

SCHEMA = """
CREATE TABLE IF NOT EXISTS cards (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    kanji      TEXT NOT NULL UNIQUE,
    data       TEXT NOT NULL,   -- the whole card as JSON
    created_at TEXT NOT NULL    -- UTC, ISO format
);
"""


class DuplicateCardError(Exception):
    """A card for this kanji is already in the deck."""


def connect(path: Path | None = None) -> sqlite3.Connection:
    conn = sqlite3.connect(path or db_path())
    conn.row_factory = sqlite3.Row
    return conn


def init_db(conn: sqlite3.Connection) -> None:
    version = conn.execute("PRAGMA user_version").fetchone()[0]
    if version > SCHEMA_VERSION:
        raise RuntimeError("This deck was made by a newer version of Kanjio.")
    conn.executescript(SCHEMA)
    conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
    conn.commit()


def add_card(conn: sqlite3.Connection, card: Card) -> None:
    try:
        with conn:  # commits if it works, rolls back if it fails
            conn.execute(
                "INSERT INTO cards (kanji, data, created_at) VALUES (?, ?, ?)",
                (card.kanji, card.model_dump_json(),
                 datetime.now(timezone.utc).isoformat()),
            )
    except sqlite3.IntegrityError as e:
        raise DuplicateCardError(card.kanji) from e


def get_card(conn: sqlite3.Connection, kanji: str) -> Card | None:
    row = conn.execute("SELECT data FROM cards WHERE kanji = ?", (kanji,)).fetchone()
    return Card.model_validate_json(row["data"]) if row else None


def card_exists(conn: sqlite3.Connection, kanji: str) -> bool:
    row = conn.execute("SELECT 1 FROM cards WHERE kanji = ? LIMIT 1", (kanji,)).fetchone()
    return row is not None