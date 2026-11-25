import json
import pytest

from kanjio.dictionary import DictionaryUnavailableError, KanjiNotFoundError, parse_facts
from kanjio.schemas import ExampleWord, KanjiFacts
from kanjio.tools import MAX_KUNYOMI_WORDS, MAX_ONYOMI_WORDS, format_facts_for_agent, lookup_kanji_facts, find_kanji, apply_decision, save_card
from kanjio.storage import add_card, card_exists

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


def test_apply_decision_approve_saves_card(conn, sample_card):
    result = apply_decision(sample_card, {"action": "approve"})

    assert card_exists(conn, sample_card.kanji) is True
    assert "saved" in result.lower()


def test_apply_decision_approve_handles_duplicate(conn, sample_card):
    add_card(conn, sample_card)

    result = apply_decision(sample_card, {"action": "approve"})

    assert "already exists" in result.lower()


def test_apply_decision_skip_does_not_save(conn, sample_card):
    result = apply_decision(sample_card, {"action": "skip"})

    assert card_exists(conn, sample_card.kanji) is False
    assert "skipped" in result.lower()


def test_apply_decision_talk_returns_feedback_without_saving(conn, sample_card):
    result = apply_decision(
        sample_card,
        {"action": "talk", "text": "Make the mnemonic shorter."},
    )

    assert card_exists(conn, sample_card.kanji) is False
    assert "Make the mnemonic shorter." in result


@pytest.mark.parametrize(
    "bad_decision",
    [
        None,
        "approve",
        {},
        {"action": "delete"},
        {"action": "talk"},
        {"action": "talk", "text": "   "},
    ],
)
def test_apply_decision_handles_malformed_input(conn, sample_card, bad_decision):
    result = apply_decision(sample_card, bad_decision)

    assert card_exists(conn, sample_card.kanji) is False
    assert "nothing was saved" in result.lower()


def test_save_card_rejects_invalid_draft_without_pausing(
    monkeypatch, kanji_json, words_json, sample_card
):
    facts = parse_facts(kanji_json, words_json)
    monkeypatch.setattr("kanjio.tools.lookup_kanji", lambda k: facts)

    def fail_if_called(_payload):
        raise AssertionError("interrupt() should not be called for an invalid draft")

    monkeypatch.setattr("kanjio.tools.interrupt", fail_if_called)

    result = save_card.invoke(
        {
            "kanji": "木",
            "onyomi_picks": ["木霊"],  # invalid word
            "kunyomi_picks": ["庭木"],
            "conversation": [t.model_dump() for t in sample_card.conversation],
            "mnemonic": "A tree.",
            "note": None,
            "overrides": None,
        }
    )

    assert "Draft rejected" in result
    assert "木曜" in result