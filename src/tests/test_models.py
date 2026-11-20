import pytest
from pydantic import ValidationError

from kanjio.models import Card, DialogueTurn, ExampleWord


@pytest.mark.parametrize("model", [Card, ExampleWord, DialogueTurn])
def test_every_field_has_a_description(model):
    for name, field in model.model_fields.items():
        assert field.description, f"{model.__name__}.{name} has no description"


def test_sample_card_builds(sample_card):
    assert sample_card.kanji == "木"
    assert len(sample_card.conversation) == 2


def test_two_character_kanji_is_rejected(sample_card):
    data = sample_card.model_dump()
    data["kanji"] = "木林"

    with pytest.raises(ValidationError):
        Card(**data)


def test_one_turn_conversation_is_rejected(sample_card):
    data = sample_card.model_dump()
    data["conversation"] = data["conversation"][:1]

    with pytest.raises(ValidationError):
        Card(**data)


def test_speakers_in_reversed_order_is_rejected(sample_card):
    data = sample_card.model_dump()
    data["conversation"] = list(reversed(data["conversation"]))

    with pytest.raises(ValidationError):
        Card(**data)


def test_conversation_without_target_kanji_is_rejected(sample_card):
    data = sample_card.model_dump()
    data["conversation"] = [
        {"speaker": "A", "japanese": "こんにちは。", "english": "Hello."},
        {"speaker": "B", "japanese": "元気ですか？", "english": "How are you?"},
    ]

    with pytest.raises(ValidationError):
        Card(**data)


def test_json_round_trip(sample_card):
    assert Card.model_validate_json(sample_card.model_dump_json()) == sample_card


def test_japanese_and_brackets_stays_readable_in_json(sample_card):
    raw = sample_card.model_dump_json()

    assert "庭[にわ]" in raw
    assert "庭木[にわき]" in raw