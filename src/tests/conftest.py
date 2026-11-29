import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from kanjio.dictionary import parse_facts
from kanjio.schemas import Card, CardDraft, DialogueTurn, ExampleWord
from kanjio.storage import connect, init_db

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(autouse=True)
def isolated_home(tmp_path, monkeypatch):
    """Every test gets its own empty data folder, so no test can touch real files."""
    monkeypatch.setenv("KANJIO_HOME", str(tmp_path / "kanjio-home"))


@pytest.fixture
def kanji_json():
    return json.loads((FIXTURES / "kanji_木.json").read_text(encoding="utf-8"))


@pytest.fixture
def words_json():
    return json.loads((FIXTURES / "words_木_small.json").read_text(encoding="utf-8"))


def make_conversation() -> list[DialogueTurn]:
    return [
        DialogueTurn(
            speaker="A",
            japanese="あの庭[にわ]にはどんな庭木[にわき]がありますか？",
            english="What kind of trees are in that garden?",
        ),
        DialogueTurn(
            speaker="B",
            japanese="松[まつ]の木[き]がありますよ。",
            english="There are pine trees.",
        ),
    ]


@pytest.fixture
def sample_facts(kanji_json, words_json):
    """What the dictionary says about 木 (built from the saved test data)."""
    return parse_facts(kanji_json, words_json)


@pytest.fixture
def sample_draft():
    """What the agent writes for 木. Its picks exist in sample_facts."""
    return CardDraft(
        kanji="木",
        onyomi_picks=["木曜"],
        kunyomi_picks=["庭木"],
        conversation=make_conversation(),
        mnemonic="A trunk with branches above and roots below.",
    )


@pytest.fixture
def sample_card():
    """The finished card for 木, consistent with sample_facts and sample_draft."""
    return Card(
        kanji="木",
        meanings=["tree", "wood"],
        onyomi=["ボク", "モク"],
        kunyomi=["き", "こ-"],
        stroke_count=4,
        grade=1,
        onyomi_words=[ExampleWord(word="木曜", reading="もくよう", meaning="Thursday")],
        kunyomi_words=[ExampleWord(word="庭木", reading="にわき", meaning="garden tree")],
        conversation=make_conversation(),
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


@pytest.fixture
def make_runtime():
    """Factory for lightweight ToolRuntime stubs used in tool unit tests."""
    def _make(state: dict | None = None, tool_call_id: str = "call_test"):
        return SimpleNamespace(state=state or {}, tool_call_id=tool_call_id)

    return _make