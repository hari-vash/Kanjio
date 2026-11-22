from kanjio.paths import data_dir, db_path, cached_db_path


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