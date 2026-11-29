import json
import pytest
from pydantic import ValidationError

from kanjio.schemas import Card, CardDraft, CardOverrides, DialogueTurn, ExampleWord, KanjiFacts, KanjioState

ALL_SCHEMAS = [ExampleWord, DialogueTurn, Card, KanjiFacts, CardOverrides, CardDraft]

PLACEHOLDERS = {"", "...", "…", "todo", "tbd"}


def turn(speaker="A", japanese="木[き]です。", english="It is a tree."):
    return {"speaker": speaker, "japanese": japanese, "english": english}


def two_turns():
    return [turn("A"), turn("B")]


# Descriptions: the agent reads these, so they must be real sentences

@pytest.mark.parametrize("schema", ALL_SCHEMAS)
def test_every_field_has_a_real_description(schema):
    for name, field in schema.model_fields.items():
        description = (field.description or "").strip()
        assert description.lower() not in PLACEHOLDERS, (
            f"{schema.__name__}.{name} has no real description (got {description!r})"
        )


def test_draft_json_schema_describes_every_property_the_agent_sees():
    schema = CardDraft.model_json_schema()
    places = [schema["properties"]] + [d["properties"] for d in schema["$defs"].values()]
    for properties in places:
        for name, prop in properties.items():
            has_text = "description" in prop or any(
                "description" in option for option in prop.get("anyOf", [])
            )
            assert has_text, f"the model would see {name!r} with no description"


# ExampleWord and DialogueTurn

@pytest.mark.parametrize("missing", ["word", "reading", "meaning"])
def test_example_word_requires_every_field(missing):
    data = {"word": "木曜", "reading": "もくよう", "meaning": "Thursday"}
    del data[missing]

    with pytest.raises(ValidationError, match=missing):
        ExampleWord(**data)


@pytest.mark.parametrize("speaker", ["C", "a", "", "Kohei"])
def test_dialogue_turn_only_accepts_speaker_a_or_b(speaker):
    with pytest.raises(ValidationError, match="Input should be 'A' or 'B'"):
        DialogueTurn(**turn(speaker))


@pytest.mark.parametrize("missing", ["japanese", "english"])
def test_dialogue_turn_requires_both_languages(missing):
    data = turn()
    del data[missing]

    with pytest.raises(ValidationError, match=missing):
        DialogueTurn(**data)


# Card: the finished flashcard

def test_sample_card_builds(sample_card):
    assert sample_card.kanji == "木"
    assert len(sample_card.conversation) == 2


def test_two_character_kanji_is_rejected(sample_card):
    data = sample_card.model_dump()
    data["kanji"] = "木林"

    with pytest.raises(ValidationError, match="at most 1 character"):
        Card(**data)


def test_empty_kanji_is_rejected(sample_card):
    data = sample_card.model_dump()
    data["kanji"] = ""

    with pytest.raises(ValidationError, match="at least 1 character"):
        Card(**data)


def test_one_turn_conversation_is_rejected(sample_card):
    data = sample_card.model_dump()
    data["conversation"] = data["conversation"][:1]

    with pytest.raises(ValidationError, match="at least 2 items"):
        Card(**data)


def test_three_turn_conversation_is_rejected(sample_card):
    data = sample_card.model_dump()
    data["conversation"] = data["conversation"] + [turn("A")]

    with pytest.raises(ValidationError, match="at most 2 items"):
        Card(**data)


def test_speakers_in_reversed_order_is_rejected(sample_card):
    data = sample_card.model_dump()
    data["conversation"] = list(reversed(data["conversation"]))

    with pytest.raises(ValidationError, match="speaker A, then speaker B"):
        Card(**data)


def test_conversation_without_target_kanji_is_rejected(sample_card):
    data = sample_card.model_dump()
    data["conversation"] = [
        turn("A", "こんにちは。", "Hello."),
        turn("B", "元気ですか？", "How are you?"),
    ]

    with pytest.raises(ValidationError, match="must use the card's kanji"):
        Card(**data)


def test_kanji_appearing_only_in_second_turn_is_accepted(sample_card):
    data = sample_card.model_dump()
    data["conversation"][0]["japanese"] = "こんにちは。"

    card = Card(**data)

    assert "木" not in card.conversation[0].japanese
    assert "木" in card.conversation[1].japanese


def test_speaker_c_is_rejected(sample_card):
    data = sample_card.model_dump()
    data["conversation"][0]["speaker"] = "C"

    with pytest.raises(ValidationError, match="Input should be 'A' or 'B'"):
        Card(**data)


def test_empty_meanings_are_rejected(sample_card):
    data = sample_card.model_dump()
    data["meanings"] = []

    with pytest.raises(ValidationError, match="at least 1 item"):
        Card(**data)


def test_empty_onyomi_and_kunyomi_are_accepted(sample_card):
    data = sample_card.model_dump()
    data["onyomi"] = []
    data["kunyomi"] = []

    card = Card(**data)

    assert card.onyomi == []
    assert card.kunyomi == []


def test_missing_stats_build(sample_card):
    data = sample_card.model_dump()
    data["stroke_count"] = data["jlpt"] = data["grade"] = None

    card = Card(**data)

    assert card.stroke_count is None
    assert card.jlpt is None
    assert card.grade is None


def test_card_without_example_words_builds(sample_card):
    """A kanji whose dictionary lists are empty has no example words to pick."""
    data = sample_card.model_dump()
    data["onyomi_words"] = []
    data["kunyomi_words"] = []

    card = Card(**data)

    assert card.onyomi_words == []
    assert card.kunyomi_words == []


def test_note_defaults_to_none_and_accepts_text(sample_card):
    assert sample_card.note is None

    data = sample_card.model_dump()
    data["note"] = "Yotsuba vol. 3"

    assert Card(**data).note == "Yotsuba vol. 3"


def test_mnemonic_defaults_to_empty(sample_card):
    data = sample_card.model_dump()
    del data["mnemonic"]

    assert Card(**data).mnemonic == ""


# how a card travels: JSON in the database, dicts in the agent's state

def test_json_round_trip(sample_card):
    assert Card.model_validate_json(sample_card.model_dump_json()) == sample_card


def test_json_round_trip_keeps_example_words_as_objects(sample_card):
    reloaded = Card.model_validate_json(sample_card.model_dump_json())

    assert isinstance(reloaded.onyomi_words[0], ExampleWord)
    assert reloaded.onyomi_words[0].word == "木曜"


def test_japanese_and_brackets_stay_readable_in_json(sample_card):
    raw = sample_card.model_dump_json()

    assert "庭[にわ]" in raw
    assert "庭木[にわき]" in raw


def test_card_survives_a_round_trip_through_a_plain_dict(sample_card):
    """The agent's state stores cards as dicts (pending_card)."""
    assert Card.model_validate(sample_card.model_dump()) == sample_card


def test_card_dump_can_be_written_as_plain_json(sample_card):
    """read_card puts json.dumps(card.model_dump()) into a tool message."""
    text = json.dumps(sample_card.model_dump(), ensure_ascii=False)

    assert Card.model_validate(json.loads(text)) == sample_card


# KanjiFacts: what the dictionary returns

def test_sample_facts_come_from_the_fixtures(sample_facts):
    assert sample_facts.kanji == "木"
    assert sample_facts.meanings == ["tree", "wood"]
    assert sample_facts.onyomi_words
    assert sample_facts.kunyomi_words


def test_facts_only_need_kanji_meanings_and_readings():
    facts = KanjiFacts(kanji="木", meanings=[], onyomi=[], kunyomi=[])

    assert facts.stroke_count is None
    assert facts.grade is None
    assert facts.jlpt is None
    assert facts.onyomi_words == []
    assert facts.kunyomi_words == []
    assert facts.other_words == []


def test_facts_allow_empty_meanings_for_rare_kanji():
    """Unlike Card, KanjiFacts must accept what the dictionary really returns."""
    assert KanjiFacts(kanji="𠀋", meanings=[], onyomi=[], kunyomi=[]).meanings == []


def test_facts_two_character_kanji_is_rejected():
    with pytest.raises(ValidationError, match="at most 1 character"):
        KanjiFacts(kanji="木林", meanings=[], onyomi=[], kunyomi=[])


@pytest.mark.parametrize("missing", ["meanings", "onyomi", "kunyomi"])
def test_facts_require_meanings_and_readings(missing):
    data = {"kanji": "木", "meanings": [], "onyomi": [], "kunyomi": []}
    del data[missing]

    with pytest.raises(ValidationError, match=missing):
        KanjiFacts(**data)


def test_facts_json_round_trip(sample_facts):
    assert KanjiFacts.model_validate_json(sample_facts.model_dump_json()) == sample_facts


def test_facts_survive_a_round_trip_through_a_plain_dict(sample_facts):
    """The agent's state stores facts as a dict (kanji_facts)."""
    assert KanjiFacts.model_validate(sample_facts.model_dump()) == sample_facts


def test_facts_field_names_are_a_contract():
    """The cache, the lookup tool and build_card all depend on these names."""
    assert set(KanjiFacts.model_fields) == {
        "kanji", "meanings", "onyomi", "kunyomi",
        "stroke_count", "grade", "jlpt",
        "onyomi_words", "kunyomi_words", "other_words",
    }


def test_agent_view_of_facts_can_leave_out_other_words(sample_facts):
    data = sample_facts.model_dump(exclude={"other_words"})

    assert "other_words" not in data
    assert data["onyomi_words"]


# CardOverrides: changes to dictionary facts, only on the learner's request

def test_overrides_default_to_no_changes():
    overrides = CardOverrides()

    assert overrides.model_dump(exclude_none=True) == {}


def test_only_the_given_override_survives():
    overrides = CardOverrides(meanings=["myself"])

    assert overrides.model_dump(exclude_none=True) == {"meanings": ["myself"]}


def test_an_empty_list_override_is_kept_not_dropped():
    """[] means 'I want no meanings'; None means 'no change'. The builder must see the difference."""
    overrides = CardOverrides(meanings=[])

    assert overrides.model_dump(exclude_none=True) == {"meanings": []}


def test_override_with_the_wrong_type_is_rejected():
    with pytest.raises(ValidationError, match="stroke_count"):
        CardOverrides(stroke_count="many")


# CardDraft: what the agent writes

def test_sample_draft_builds(sample_draft):
    assert sample_draft.kanji == "木"
    assert sample_draft.onyomi_picks == ["木曜"]
    assert sample_draft.kunyomi_picks == ["庭木"]


def test_minimal_draft_fills_in_the_defaults():
    draft = CardDraft(kanji="木", conversation=two_turns(), mnemonic="A tree.")

    assert draft.onyomi_picks == []
    assert draft.kunyomi_picks == []
    assert draft.note is None
    assert draft.overrides is None


@pytest.mark.parametrize("missing", ["kanji", "conversation", "mnemonic"])
def test_draft_requires_kanji_conversation_and_mnemonic(missing):
    data = {"kanji": "木", "conversation": two_turns(), "mnemonic": "A tree."}
    del data[missing]

    with pytest.raises(ValidationError, match=missing):
        CardDraft(**data)


def test_draft_json_schema_marks_only_the_essentials_as_required():
    """This is what the model sees: everything else it may leave out."""
    assert set(CardDraft.model_json_schema()["required"]) == {"kanji", "conversation", "mnemonic"}


def test_draft_two_character_kanji_is_rejected():
    with pytest.raises(ValidationError, match="at most 1 character"):
        CardDraft(kanji="木林", conversation=two_turns(), mnemonic="A tree.")


@pytest.mark.parametrize("count, message", [(1, "at least 2 items"), (3, "at most 2 items")])
def test_draft_conversation_must_have_exactly_two_turns(count, message):
    with pytest.raises(ValidationError, match=message):
        CardDraft(kanji="木", conversation=[turn()] * count, mnemonic="A tree.")


def test_draft_rejects_an_unknown_speaker():
    with pytest.raises(ValidationError, match="Input should be 'A' or 'B'"):
        CardDraft(kanji="木", conversation=[turn("A"), turn("C")], mnemonic="A tree.")


def test_draft_note_can_be_text_or_none(sample_draft):
    data = sample_draft.model_dump()

    data["note"] = "saw it on a train sign"
    assert CardDraft(**data).note == "saw it on a train sign"

    data["note"] = None
    assert CardDraft(**data).note is None


def test_draft_accepts_overrides_as_a_plain_dict(sample_draft):
    """Tool arguments arrive as JSON, so overrides come in as a dict."""
    data = sample_draft.model_dump()
    data["overrides"] = {"meanings": ["myself"]}

    draft = CardDraft(**data)

    assert isinstance(draft.overrides, CardOverrides)
    assert draft.overrides.meanings == ["myself"]
    assert draft.overrides.onyomi is None


def test_draft_json_round_trip(sample_draft):
    assert CardDraft.model_validate_json(sample_draft.model_dump_json()) == sample_draft


# KanjioState: the agent's memory between tool calls

def test_state_declares_the_four_optional_keys():
    expected = {"kanji_facts", "pending_card", "drafted_this_turn", "read_card"}

    assert expected <= KanjioState.__optional_keys__


def test_state_can_hold_dumped_models(sample_card, sample_facts):
    state = KanjioState(
        messages=[],
        kanji_facts=sample_facts.model_dump(),
        pending_card=sample_card.model_dump(),
        drafted_this_turn=True,
        read_card=None,
    )

    assert KanjiFacts.model_validate(state["kanji_facts"]) == sample_facts
    assert Card.model_validate(state["pending_card"]) == sample_card