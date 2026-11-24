import pytest
from pydantic import ValidationError

from kanjio.schemas import Card, DialogueTurn, ExampleWord, KanjiFacts, CardOverrides, CardDraft


@pytest.mark.parametrize("schema", [Card, ExampleWord, DialogueTurn, KanjiFacts, CardOverrides, CardDraft])
def test_every_field_has_a_description(schema):
    for name, field in schema.model_fields.items():
        assert field.description, f"{schema.__name__}.{name} has no description"


def test_sample_card_builds(sample_card):
    assert sample_card.kanji == "木"
    assert len(sample_card.conversation) == 2


def test_two_character_kanji_is_rejected(sample_card):
    data = sample_card.model_dump()
    data["kanji"] = "木林"

    with pytest.raises(ValidationError,match="at most 1 character"):
        Card(**data)


def test_one_turn_conversation_is_rejected(sample_card):
    data = sample_card.model_dump()
    data["conversation"] = data["conversation"][:1]

    with pytest.raises(ValidationError,match="at least 2 items"):
        Card(**data)


def test_speakers_in_reversed_order_is_rejected(sample_card):
    data = sample_card.model_dump()
    data["conversation"] = list(reversed(data["conversation"]))

    with pytest.raises(ValidationError,match="speaker A, then speaker B"):
        Card(**data)


def test_conversation_without_target_kanji_is_rejected(sample_card):
    data = sample_card.model_dump()
    data["conversation"] = [
        {"speaker": "A", "japanese": "こんにちは。", "english": "Hello."},
        {"speaker": "B", "japanese": "元気ですか？", "english": "How are you?"},
    ]

    with pytest.raises(ValidationError,match="must use the card's kanji"):
        Card(**data)


def test_json_round_trip(sample_card):
    assert Card.model_validate_json(sample_card.model_dump_json()) == sample_card


def test_japanese_and_brackets_stays_readable_in_json(sample_card):
    raw = sample_card.model_dump_json()

    assert "庭[にわ]" in raw
    assert "庭木[にわき]" in raw


def test_speaker_C_is_rejected(sample_card):
    data = sample_card.model_dump()
    data["conversation"][0]["speaker"] = "C"

    with pytest.raises(ValidationError, match="Input should be 'A' or 'B'"):
        Card(**data)


def test_empty_meanings_are_rejected(sample_card):
    data = sample_card.model_dump()
    data["meanings"] = []

    with pytest.raises(ValidationError,match="at least 1 item"):
        Card(**data)


def test_empty_onyomi_kunyomi_are_accepted(sample_card):
    data = sample_card.model_dump()
    data["onyomi"] = []
    data["kunyomi"] = []

    card = Card(**data)

    assert card.onyomi == []
    assert card.kunyomi == []


def test_stats_to_none_builds(sample_card):
    data = sample_card.model_dump()
    data["stroke_count"] = None
    data["jlpt"] = None
    data["grade"] = None

    card = Card(**data)

    assert card.stroke_count is None
    assert card.jlpt is None
    assert card.grade is None


def test_kanji_appearing_in_second_turn_is_accepted(sample_card):
    data = sample_card.model_dump()
    data["conversation"][0]["japanese"] = "こんにちは。"

    card = Card(**data)

    assert "木" not in card.conversation[0].japanese
    assert "木" in card.conversation[1].japanese