import pytest
import json
from pathlib import Path
from kanjio.schemas import Card,ExampleWord,DialogueTurn
from kanjio.storage import connect,init_db


@pytest.fixture(autouse=True)
def isolated_home(tmp_path, monkeypatch):
    monkeypatch.setenv("KANJIO_HOME", str(tmp_path / "kanjio-home"))


@pytest.fixture
def sample_card():
    return Card(
        kanji="木",
        meanings=["tree", "wood"],
        onyomi=["ボク", "モク"],
        kunyomi=["き", "こ-"],
        stroke_count=4,
        grade=1,
        onyomi_examples=[ExampleWord(word="木曜", reading="もくよう", meaning="Thursday")],
        kunyomi_examples=[ExampleWord(word="庭木", reading="にわき", meaning="garden tree")],
        conversation=[
            DialogueTurn(speaker="A", japanese="あの庭[にわ]にはどんな庭木[にわき]がありますか？", english="What kind of trees are in that garden?"),
            DialogueTurn(speaker="B", japanese="松[まつ]の木[き]がありますよ。", english="There are pine trees."),
        ],
        mnemonic="A trunk with branches above and roots below.",
    )


@pytest.fixture
def conn(tmp_path, monkeypatch):
    path = tmp_path / "test.db"
    monkeypatch.setattr("kanjio.storage.db_path", lambda: path)
    c = connect()
    init_db(c)
    yield c
    c.close()


FIXTURES = Path(__file__).parent / "fixtures"

@pytest.fixture
def kanji_json():
    return json.loads((FIXTURES / "kanji_木.json").read_text(encoding="utf-8"))


@pytest.fixture
def words_json():
    return json.loads((FIXTURES / "words_木_small.json").read_text(encoding="utf-8"))