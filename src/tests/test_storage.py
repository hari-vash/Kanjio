import pytest
from datetime import datetime

from kanjio.storage import DuplicateCardError, connect, init_db, add_card, get_card, card_exists


def test_add_card(conn,sample_card):
    add_card(conn,sample_card)

    assert get_card(conn,sample_card.kanji) == sample_card


def test_get_card(conn):
    assert get_card(conn,"水") is None


def test_card_exists(conn,sample_card):
    assert not card_exists(conn, sample_card.kanji)

    add_card(conn,sample_card)

    assert card_exists(conn, sample_card.kanji)


def test_duplicate_card_error(conn,sample_card):
    add_card(conn,sample_card)

    with pytest.raises(DuplicateCardError):
        add_card(conn,sample_card)

    assert conn.execute("SELECT COUNT(*) FROM cards").fetchone()[0] == 1


def test_card_survival(tmp_path,sample_card):
    path = tmp_path / "persist.db"

    c1 = connect(path)
    init_db(c1)
    add_card(c1,sample_card)
    c1.close()

    c2 = connect(path)
    assert get_card(c2,sample_card.kanji) == sample_card
    c2.close()


def test_data_column_contains_japanese_unescaped(conn,sample_card):
    add_card(conn,sample_card)

    row = conn.execute("SELECT data FROM cards WHERE kanji = ?",(sample_card.kanji,)).fetchone()

    assert "庭木[にわき]" in row["data"]


def test_card_creation_time(conn,sample_card):
    add_card(conn,sample_card)

    row = conn.execute("SELECT created_at FROM cards WHERE kanji = ?",(sample_card.kanji,)).fetchone()
    ts = datetime.fromisoformat(row["created_at"])

    assert ts.tzinfo is not None


def test_calling_init_db_twice(conn,sample_card):
    add_card(conn,sample_card)
    init_db(conn)

    assert get_card(conn, sample_card.kanji) == sample_card


def test_pragma_user_version(conn):
    assert conn.execute("PRAGMA user_version").fetchone()[0] == 1


def test_different_version_throw_error(conn):
    conn.execute("PRAGMA user_version = 99")

    with pytest.raises(RuntimeError,match="newer version"):
        init_db(conn)