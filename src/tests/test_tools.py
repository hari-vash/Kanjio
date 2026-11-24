import json
import pytest

from kanjio.dictionary import DictionaryUnavailableError, KanjiNotFoundError
from kanjio.schemas import ExampleWord, KanjiFacts
from kanjio.tools import MAX_KUNYOMI_WORDS, MAX_ONYOMI_WORDS, format_facts_for_agent, lookup_kanji_facts, find_kanji
from kanjio.storage import add_card, connect, init_db

KANA = "あいうえおかきくけこさしすせそたちつてと"


def _make_words(count: int, prefix: str) -> list[ExampleWord]:
    return [
        ExampleWord(word=f"木{KANA[i]}", reading=f"{prefix}{KANA[i]}", meaning=f"gloss {i}")
        for i in range(count)
    ]


@pytest.fixture
def bulky_facts() -> KanjiFacts:
    return KanjiFacts(
        kanji="木",
        meanings=["tree", "wood"],
        onyomi=["ボク", "モク"],
        kunyomi=["き", "こ-"],
        stroke_count=4,
        grade=1,
        jlpt=5,
        onyomi_words=_make_words(MAX_ONYOMI_WORDS + 3, "もく"),
        kunyomi_words=_make_words(MAX_KUNYOMI_WORDS + 3, "き"),
        other_words=_make_words(2, "もっ")
    )


def test_format_facts_excludes_other_words_and_parses_as_json(bulky_facts):
    raw = format_facts_for_agent(bulky_facts)
    parsed = json.loads(raw)

    assert parsed["kanji"] == "木"
    assert "other_words" not in parsed


def test_format_facts_trims_word_lists_to_constants(bulky_facts):
    parsed = json.loads(format_facts_for_agent(bulky_facts))

    assert len(parsed["onyomi_words"]) == MAX_ONYOMI_WORDS
    assert len(parsed["kunyomi_words"]) == MAX_KUNYOMI_WORDS


def test_format_facts_does_not_escape_japanese(bulky_facts):
    raw = format_facts_for_agent(bulky_facts)

    assert "木" in raw
    assert "もく" in raw
    assert "\\u" not in raw


def test_lookup_kanji_facts_returns_formatted_json(monkeypatch, bulky_facts):
    monkeypatch.setattr("kanjio.tools.lookup_kanji", lambda k: bulky_facts)

    result = lookup_kanji_facts.invoke({"kanji": "木"})
    parsed = json.loads(result)

    assert parsed["kanji"] == "木"
    assert "other_words" not in parsed
    assert len(parsed["onyomi_words"]) == MAX_ONYOMI_WORDS


@pytest.mark.parametrize(
    "exc, expected_text",
    [
        (ValueError("not a kanji"), "Invalid"),
        (KanjiNotFoundError("木"), "No dictionary entry"),
        (DictionaryUnavailableError("timeout"), "Dictionary lookup failed"),
    ]
)
def test_lookup_kanji_facts_handles_errors(monkeypatch, exc, expected_text):
    def fake_lookup(_kanji):
        raise exc

    monkeypatch.setattr("kanjio.tools.lookup_kanji", fake_lookup)

    result = lookup_kanji_facts.invoke({"kanji": "木"})

    assert expected_text in result


def test_find_kanji_when_card_exists(conn, sample_card):
    add_card(conn, sample_card)

    result = find_kanji.invoke({"kanji": sample_card.kanji})

    assert sample_card.kanji in result
    assert "Do not create a new card" in result


def test_find_kanji_when_card_does_not_exist(conn):
    result = find_kanji.invoke({"kanji": "水"})

    assert "水" in result
    assert "does NOT exist" in result