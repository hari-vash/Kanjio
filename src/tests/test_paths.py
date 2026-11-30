from kanjio.paths import data_dir, db_path, cached_db_path, checkpoints_path, session_path, history_path, config_path

def test_data_dir_uses_and_creates_kanjio_home(tmp_path, monkeypatch):
    target = tmp_path / "nested" / "kanjio-home"
    monkeypatch.setenv("KANJIO_HOME", str(target))

    assert not target.exists()

    result = data_dir()

    assert result == target
    assert result.is_dir()


def test_db_path():
    result_data_dir = data_dir()
    result_db_path = db_path()

    assert result_db_path.name == "kanjio.db"
    assert result_db_path.parent == result_data_dir


def test_cached_db_path():
    result_data_dir = data_dir()
    result_cached_db_path = cached_db_path()

    assert result_cached_db_path.name == "dictionary_cache.db"
    assert result_cached_db_path.parent == result_data_dir


def test_default_path(tmp_path, monkeypatch):
    monkeypatch.delenv("KANJIO_HOME", raising=False)
    monkeypatch.setattr(
        "kanjio.paths.user_data_dir",
        lambda *a, **k: str(tmp_path / "fake-default" / a[0]),
    )

    result = data_dir()

    assert result.name == "kanjio"
    assert result.parent == tmp_path / "fake-default"
    assert result.is_dir()


def test_checkpoints_path_lives_in_data_dir():
    path = checkpoints_path()
    assert path == data_dir() / "checkpoints.db"
    assert path.parent.exists()


def test_session_path_lives_in_data_dir():
    path = session_path()
    assert path == data_dir() / "session.txt"
    assert path.parent.exists()


def test_checkpoints_db_is_separate_from_cards_db():
    assert checkpoints_path() != db_path()


def test_history_path_lives_in_data_dir():
    path = history_path()
    assert path == data_dir() / "history.txt"
    assert path.parent.exists()


def test_config_path_lives_in_data_dir():
    path = config_path()
    assert path == data_dir() / "config.json"
    assert path.parent.exists()