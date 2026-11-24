import pytest

from kanjio.card_builder import InvalidDraftError, build_card
from kanjio.dictionary import parse_facts
from kanjio.schemas import CardDraft, CardOverrides


@pytest.fixture
def ki_facts(kanji_json, words_json):
    return parse_facts(kanji_json, words_json)


@pytest.fixture
def good_draft(sample_card):
    return CardDraft(
        kanji="木",
        onyomi_picks=["木曜", "木星"],
        kunyomi_picks=["庭木"],
        conversation=sample_card.conversation,
        mnemonic="A tree with branches spreading out and roots going down.",
        note=None,
        overrides=None,
    )


def test_good_draft_builds(ki_facts, good_draft):
    card = build_card(ki_facts, good_draft)

    assert card.kanji == "木"
    assert [w.word for w in card.onyomi_words] == ["木曜", "木星"]
    assert card.onyomi_words[0].reading == "もくよう"
    assert card.onyomi_words[0].meaning == "Thursday"
    assert [w.word for w in card.kunyomi_words] == ["庭木"]
    assert card.kunyomi_words[0].reading == "にわき"
    assert card.kunyomi_words[0].meaning == "garden tree"


def test_no_overrides_uses_dictionary_values(ki_facts, good_draft):
    card = build_card(ki_facts, good_draft)

    assert card.meanings == ["tree", "wood"]
    assert card.onyomi == ["ボク", "モク"]
    assert card.kunyomi == ["き", "こ-"]
    assert card.stroke_count == 4
    assert card.grade == 1
    assert card.jlpt == 5


def test_override_wins(ki_facts, good_draft):
    draft = good_draft.model_copy(
        update={"overrides": CardOverrides(meanings=["tree"], grade=2)}
    )

    card = build_card(ki_facts, draft)

    assert card.meanings == ["tree"]
    assert card.grade == 2
    assert card.stroke_count == 4
    assert card.onyomi == ["ボク", "モク"]


def test_word_not_in_list_is_refused_and_lists_valid_words(ki_facts, good_draft):
    draft = good_draft.model_copy(update={"onyomi_picks": ["木霊"]})

    with pytest.raises(InvalidDraftError) as exc_info:
        build_card(ki_facts, draft)

    msg = str(exc_info.value)
    for valid in ("木曜", "木星", "大木", "木通"):
        assert valid in msg


def test_kun_word_as_on_pick_is_refused(ki_facts, good_draft):
    draft = good_draft.model_copy(update={"onyomi_picks": ["庭木"]})

    with pytest.raises(InvalidDraftError):
        build_card(ki_facts, draft)


@pytest.mark.parametrize("picks", [[], ["木曜", "木星", "大木", "木通"]])
def test_invalid_pick_counts_are_refused(ki_facts, good_draft, picks):
    draft = good_draft.model_copy(update={"onyomi_picks": picks})

    with pytest.raises(InvalidDraftError):
        build_card(ki_facts, draft)


def test_zero_picks_allowed_when_dictionary_list_is_empty(ki_facts, good_draft):
    empty_kun_facts = ki_facts.model_copy(update={"kunyomi_words": []})
    draft = good_draft.model_copy(update={"kunyomi_picks": []})

    card = build_card(empty_kun_facts, draft)

    assert card.kunyomi_words == []


def test_duplicate_pick_is_refused(ki_facts, good_draft):
    draft = good_draft.model_copy(update={"onyomi_picks": ["木曜", "木曜"]})

    with pytest.raises(InvalidDraftError, match="Duplicate"):
        build_card(ki_facts, draft)


def test_mismatched_kanji_is_refused(ki_facts, good_draft):
    draft = good_draft.model_copy(update={"kanji": "火"})

    with pytest.raises(InvalidDraftError, match="does not match"):
        build_card(ki_facts, draft)


def test_conversation_without_kanji_is_refused(ki_facts, good_draft):
    no_kanji_conversation = [
        turn.model_copy(
            update={
                k: v.replace("木", "花")
                for k, v in turn.model_dump().items()
                if isinstance(v, str)
            }
        )
        for turn in good_draft.conversation
    ]
    draft = good_draft.model_copy(update={"conversation": no_kanji_conversation})

    with pytest.raises(InvalidDraftError):
        build_card(ki_facts, draft)