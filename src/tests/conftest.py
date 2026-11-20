import pytest

@pytest.fixture(autouse=True)
def isolated_home(tmp_path, monkeypatch):
    monkeypatch.setenv("KANJIO_HOME", str(tmp_path / "kanjio-home"))