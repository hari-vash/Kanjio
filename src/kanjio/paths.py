import os
from pathlib import Path

from platformdirs import user_data_dir


def data_dir() -> Path:
    """Folder where all of Kanjio's files live. Created if missing."""
    override = os.environ.get("KANJIO_HOME")
    if override:
        path = Path(override)
    else:
        # appauthor=False stops Windows from making a doubled kanjio\kanjio folder
        path = Path(user_data_dir("kanjio", appauthor=False))
    path.mkdir(parents=True, exist_ok=True)
    return path


def db_path() -> Path:
    """The SQLite file holding the learner's cards."""
    return data_dir() / "kanjio.db"


def cached_db_path() -> Path:
    """The SQLite file holding the cached kanji data."""
    return data_dir() / "dictionary_cache.db"


def session_path() -> Path:
    """The file storing the active conversation thread ID."""
    return data_dir() / "session.txt"


def checkpoints_path() -> Path:
    """This SQLite stores per-thread conversation state/checkpoints"""
    return data_dir() / "checkpoints.db"


def history_path() -> Path:
    """The file storing terminal prompt history across sessions."""
    return data_dir() / "history.txt"


def config_path() -> Path:
    """The JSON file storing user configuration and API credentials."""
    return data_dir() / "config.json"