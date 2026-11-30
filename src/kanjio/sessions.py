from contextlib import closing
import sqlite3
import uuid

from kanjio.paths import session_path, checkpoints_path

def set_thread_id(tid: str) -> str:
    session_path().write_text(tid, encoding="utf-8")
    return tid


def new_thread_id() -> str:
    return set_thread_id(uuid.uuid4().hex[:12])


def load_thread_id() -> str:
    path = session_path()
    if path.exists():
        tid = path.read_text(encoding="utf-8").strip()
        if tid:
            return tid
    return new_thread_id()


def list_sessions(limit: int = 10) -> list[str]:
    path = checkpoints_path()
    if not path.exists():
        return []
    try:
        with closing(sqlite3.connect(path)) as conn:
            rows = conn.execute(
                """
                SELECT thread_id
                FROM checkpoints
                GROUP BY thread_id
                ORDER BY MAX(checkpoint_id) DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
    except sqlite3.OperationalError:
        return []
    return [row[0] for row in rows]


class SessionNotFoundError(Exception):
    """Raised when no saved session matches the given prefix."""


class AmbiguousSessionError(Exception):
    """Raised when multiple saved sessions match the given prefix."""

    def __init__(self, prefix: str, matches: list[str]) -> None:
        self.prefix = prefix
        self.matches = matches
        super().__init__(f"Ambiguous session prefix '{prefix}': {', '.join(matches)}")


def resolve_session_prefix(prefix: str, limit: int = 50) -> str:
    """Resolve a full session ID or unique prefix to a saved thread_id."""
    cleaned = prefix.strip()
    if not cleaned:
        raise SessionNotFoundError("Session prefix cannot be empty.")

    sessions = list_sessions(limit=limit)
    if cleaned in sessions:
        return cleaned

    matches = [tid for tid in sessions if tid.startswith(cleaned)]
    if len(matches) == 1:
        return matches[0]
    if len(matches) > 1:
        raise AmbiguousSessionError(cleaned, matches)
    raise SessionNotFoundError(f"No session found starting with '{cleaned}'.")