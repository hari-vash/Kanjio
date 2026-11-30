from contextlib import closing
import sqlite3

import pytest

from kanjio.paths import checkpoints_path, session_path
from kanjio.sessions import (
    AmbiguousSessionError,
    SessionNotFoundError,
    list_sessions,
    load_thread_id,
    new_thread_id,
    resolve_session_prefix,
    set_thread_id,
)


def _seed_checkpoints(rows: list[tuple[str, str]]) -> None:
    """Create a minimal checkpoints table matching SqliteSaver's queried columns."""
    with closing(sqlite3.connect(checkpoints_path())) as conn:
        conn.execute(
            "CREATE TABLE IF NOT EXISTS checkpoints (thread_id TEXT, checkpoint_id TEXT)"
        )
        conn.executemany(
            "INSERT INTO checkpoints (thread_id, checkpoint_id) VALUES (?, ?)",
            rows,
        )
        conn.commit()


# --- Thread ID persistence ---


def test_load_thread_id_creates_and_persists_when_missing():
    assert not session_path().exists()

    tid = load_thread_id()

    assert len(tid) == 12
    assert session_path().read_text(encoding="utf-8") == tid
    assert load_thread_id() == tid


def test_load_thread_id_reads_existing_and_strips_whitespace():
    session_path().write_text("  aa75b8833a8c \n", encoding="utf-8")

    assert load_thread_id() == "aa75b8833a8c"


def test_load_thread_id_regenerates_when_file_is_blank():
    session_path().write_text("   \n", encoding="utf-8")

    tid = load_thread_id()

    assert tid != ""
    assert session_path().read_text(encoding="utf-8") == tid


def test_set_and_new_thread_id_update_session_file():
    assert set_thread_id("custom-123") == "custom-123"
    assert load_thread_id() == "custom-123"

    fresh = new_thread_id()
    assert fresh != "custom-123"
    assert load_thread_id() == fresh


# --- Listing sessions ---


def test_list_sessions_returns_empty_when_db_missing():
    assert list_sessions() == []


def test_list_sessions_returns_empty_when_checkpoints_table_missing():
    with closing(sqlite3.connect(checkpoints_path())) as conn:
        conn.execute("CREATE TABLE other (id INTEGER)")

    assert list_sessions() == []


def test_list_sessions_orders_by_latest_checkpoint_and_respects_limit():
    _seed_checkpoints(
        [
            ("sess_old", "0001"),
            ("sess_mid", "0002"),
            ("sess_old", "0005"),  # bumped to newest by later checkpoint
            ("sess_new", "0004"),
        ]
    )

    assert list_sessions() == ["sess_old", "sess_new", "sess_mid"]
    assert list_sessions(limit=2) == ["sess_old", "sess_new"]


# --- Prefix resolution ---


def test_resolve_session_prefix_matches_unique_prefix_and_exact_id():
    _seed_checkpoints(
        [
            ("aa75b8833a8c", "0001"),
            ("b2f66a2b1530", "0002"),
        ]
    )

    assert resolve_session_prefix("aa75") == "aa75b8833a8c"
    assert resolve_session_prefix("  b2f66a2b1530  ") == "b2f66a2b1530"


def test_resolve_session_prefix_prefers_exact_match_over_longer_id():
    _seed_checkpoints(
        [
            ("abc", "0001"),
            ("abcdef", "0002"),
        ]
    )

    assert resolve_session_prefix("abc") == "abc"


@pytest.mark.parametrize("bad_prefix", ["", "   ", "zzzz"])
def test_resolve_session_prefix_raises_not_found(bad_prefix):
    _seed_checkpoints([("aa75b8833a8c", "0001")])

    with pytest.raises(SessionNotFoundError):
        resolve_session_prefix(bad_prefix)


def test_resolve_session_prefix_raises_ambiguous_with_matches():
    _seed_checkpoints(
        [
            ("aa1111111111", "0001"),
            ("aa2222222222", "0002"),
            ("bb3333333333", "0003"),
        ]
    )

    with pytest.raises(AmbiguousSessionError) as exc_info:
        resolve_session_prefix("aa")

    assert exc_info.value.prefix == "aa"
    assert exc_info.value.matches == ["aa2222222222", "aa1111111111"]