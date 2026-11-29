import json

import pytest
from langchain.messages import ToolMessage
from langgraph.types import Command

from kanjio.dictionary import DictionaryUnavailableError, KanjiNotFoundError
from kanjio.schemas import ExampleWord, KanjiFacts
from kanjio.storage import add_card, card_exists
from kanjio.tools import (
    MAX_KUNYOMI_WORDS,
    MAX_ONYOMI_WORDS,
    TOOLS,
    build_card,
    discard_card,
    find_kanji,
    format_facts_for_agent,
    lookup_kanji_facts,
    read_card,
    save_card,
)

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
        other_words=_make_words(2, "もっ"),
    )


def _single_tool_message(cmd: Command, expected_call_id: str) -> ToolMessage:
    assert isinstance(cmd, Command)
    msgs = cmd.update["messages"]
    assert len(msgs) == 1
    msg = msgs[0]
    assert isinstance(msg, ToolMessage)
    assert msg.tool_call_id == expected_call_id
    return msg


# --- Registry & formatting ---


def test_tools_registry_contains_all_six_tools():
    names = {t.name for t in TOOLS}
    assert names == {
        "find_kanji",
        "read_card",
        "lookup_kanji_facts",
        "build_card",
        "save_card",
        "discard_card",
    }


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


# --- find_kanji ---


def test_find_kanji_when_card_exists(conn, sample_card):
    add_card(conn, sample_card)

    result = find_kanji.invoke({"kanji": f" {sample_card.kanji} "})

    assert "STATUS: EXISTS" in result
    assert f"read_card('{sample_card.kanji}')" in result


def test_find_kanji_when_card_does_not_exist(conn):
    result = find_kanji.invoke({"kanji": "水"})

    assert "STATUS: NOT_FOUND" in result
    assert "lookup_kanji_facts('水')" in result


# --- read_card ---


def test_read_card_loads_existing_card_into_state_and_message(conn, sample_card, make_runtime):
    add_card(conn, sample_card)
    rt = make_runtime(tool_call_id="call_read_1")

    res = read_card.func(kanji=f" {sample_card.kanji} ", runtime=rt)
    msg = _single_tool_message(res, "call_read_1")

    assert isinstance(res.update["read_card"], dict)
    assert res.update["read_card"] == sample_card.model_dump()
    assert "STATUS: LOADED" in msg.content

    card_data_line = msg.content.split("CARD_DATA: ", 1)[1].splitlines()[0]
    assert json.loads(card_data_line) == sample_card.model_dump()


def test_read_card_when_card_does_not_exist(conn, make_runtime):
    rt = make_runtime(state={"read_card": {"kanji": "木"}}, tool_call_id="call_read_2")

    res = read_card.func(kanji="水", runtime=rt)
    msg = _single_tool_message(res, "call_read_2")

    assert res.update["read_card"] is None
    assert "STATUS: NOT_FOUND" in msg.content
    assert "lookup_kanji_facts('水')" in msg.content


# --- lookup_kanji_facts ---


def test_lookup_kanji_facts_stores_full_facts_and_formats_verified_data(
    monkeypatch, bulky_facts, make_runtime
):
    monkeypatch.setattr("kanjio.tools.lookup_kanji", lambda k: bulky_facts)
    rt = make_runtime(
        state={"read_card": {"kanji": "水"}, "drafted_this_turn": True},
        tool_call_id="call_lookup_1",
    )

    res = lookup_kanji_facts.func(kanji=" 木 ", runtime=rt)
    msg = _single_tool_message(res, "call_lookup_1")

    assert res.update["kanji_facts"] == bulky_facts.model_dump()
    assert res.update["read_card"] is None
    assert res.update["drafted_this_turn"] is False
    assert "STATUS: FACTS_LOADED" in msg.content

    verified_line = next(
        line for line in msg.content.splitlines() if line.startswith("VERIFIED_DATA: ")
    )
    parsed = json.loads(verified_line.removeprefix("VERIFIED_DATA: "))
    assert parsed["kanji"] == "木"
    assert "other_words" not in parsed
    assert len(parsed["onyomi_words"]) == MAX_ONYOMI_WORDS
    assert len(parsed["kunyomi_words"]) == MAX_KUNYOMI_WORDS


@pytest.mark.parametrize(
    "exc, expected_status",
    [
        (ValueError("not a kanji"), "STATUS: INVALID_INPUT"),
        (KanjiNotFoundError("木"), "STATUS: NOT_IN_DICTIONARY"),
        (DictionaryUnavailableError("timeout"), "STATUS: DICTIONARY_ERROR"),
    ],
)
def test_lookup_kanji_facts_handles_errors(monkeypatch, make_runtime, exc, expected_status):
    def fake_lookup(_kanji):
        raise exc

    monkeypatch.setattr("kanjio.tools.lookup_kanji", fake_lookup)

    res = lookup_kanji_facts.func(kanji="木", runtime=make_runtime())

    assert isinstance(res, str)
    assert expected_status in res


# --- build_card ---


def test_build_card_stages_pending_card_without_saving(
    conn, sample_facts, sample_draft, make_runtime
):
    rt = make_runtime(
        state={"kanji_facts": sample_facts.model_dump(), "read_card": {"kanji": "水"}},
        tool_call_id="call_build_1",
    )

    res = build_card.func(
        kanji=f" {sample_draft.kanji} ",
        onyomi_picks=sample_draft.onyomi_picks,
        kunyomi_picks=sample_draft.kunyomi_picks,
        conversation=sample_draft.conversation,
        mnemonic=sample_draft.mnemonic,
        runtime=rt,
        note="Yotsuba vol. 3",
    )
    msg = _single_tool_message(res, "call_build_1")

    assert res.update["drafted_this_turn"] is True
    assert res.update["read_card"] is None
    assert res.update["pending_card"]["kanji"] == "木"
    assert res.update["pending_card"]["note"] == "Yotsuba vol. 3"
    assert "STATUS: DRAFT_STAGED" in msg.content
    assert card_exists(conn, "木") is False


def test_build_card_rejects_schema_error(conn, sample_facts, sample_draft, make_runtime):
    rt = make_runtime(state={"kanji_facts": sample_facts.model_dump()})

    res = build_card.func(
        kanji=sample_draft.kanji,
        onyomi_picks=sample_draft.onyomi_picks,
        kunyomi_picks=sample_draft.kunyomi_picks,
        conversation="not-a-dialogue-list",
        mnemonic=sample_draft.mnemonic,
        runtime=rt,
    )

    assert isinstance(res, str)
    assert "STATUS: SCHEMA_ERROR" in res


def test_build_card_rejects_already_existing_card(
    conn, sample_card, sample_facts, sample_draft, make_runtime
):
    add_card(conn, sample_card)
    rt = make_runtime(state={"kanji_facts": sample_facts.model_dump()})

    res = build_card.func(
        kanji=sample_draft.kanji,
        onyomi_picks=sample_draft.onyomi_picks,
        kunyomi_picks=sample_draft.kunyomi_picks,
        conversation=sample_draft.conversation,
        mnemonic=sample_draft.mnemonic,
        runtime=rt,
    )

    assert isinstance(res, str)
    assert "STATUS: ALREADY_EXISTS" in res
    assert "read_card('木')" in res


@pytest.mark.parametrize(
    "state",
    [
        {},
        {"kanji_facts": None},
        {"kanji_facts": {"kanji": "水"}},
    ],
)
def test_build_card_requires_matching_kanji_facts_in_state(
    conn, sample_draft, make_runtime, state
):
    res = build_card.func(
        kanji=sample_draft.kanji,
        onyomi_picks=sample_draft.onyomi_picks,
        kunyomi_picks=sample_draft.kunyomi_picks,
        conversation=sample_draft.conversation,
        mnemonic=sample_draft.mnemonic,
        runtime=make_runtime(state=state),
    )

    assert isinstance(res, str)
    assert "STATUS: MISSING_FACTS" in res
    assert "lookup_kanji_facts('木')" in res


def test_build_card_rejects_invalid_draft(conn, sample_facts, sample_draft, make_runtime):
    rt = make_runtime(state={"kanji_facts": sample_facts.model_dump()})

    res = build_card.func(
        kanji="木",
        onyomi_picks=["木霊"],  # not in sample_facts
        kunyomi_picks=sample_draft.kunyomi_picks,
        conversation=sample_draft.conversation,
        mnemonic=sample_draft.mnemonic,
        runtime=rt,
    )

    assert isinstance(res, str)
    assert "STATUS: INVALID_DRAFT" in res
    assert "木曜" in res
    assert card_exists(conn, "木") is False


# --- save_card ---


def test_save_card_persists_pending_card_and_clears_state(
    conn, sample_card, sample_facts, make_runtime
):
    rt = make_runtime(
        state={
            "pending_card": sample_card.model_dump(),
            "kanji_facts": sample_facts.model_dump(),
            "drafted_this_turn": False,
        },
        tool_call_id="call_save_1",
    )

    res = save_card.func(kanji=f" {sample_card.kanji} ", runtime=rt)
    msg = _single_tool_message(res, "call_save_1")

    assert res.update["pending_card"] is None
    assert res.update["kanji_facts"] is None
    assert "STATUS: SAVED" in msg.content
    assert card_exists(conn, sample_card.kanji) is True


def test_save_card_blocks_same_turn_save(conn, sample_card, make_runtime):
    rt = make_runtime(
        state={
            "pending_card": sample_card.model_dump(),
            "drafted_this_turn": True,
        }
    )

    res = save_card.func(kanji=sample_card.kanji, runtime=rt)

    assert isinstance(res, str)
    assert "STATUS: BLOCKED_SAME_TURN" in res
    assert card_exists(conn, sample_card.kanji) is False


def test_save_card_requires_pending_draft(conn, make_runtime):
    rt = make_runtime(state={"pending_card": None, "drafted_this_turn": False})

    res = save_card.func(kanji="木", runtime=rt)

    assert isinstance(res, str)
    assert "STATUS: NO_PENDING_DRAFT" in res
    assert card_exists(conn, "木") is False


def test_save_card_rejects_kanji_mismatch(conn, sample_card, make_runtime):
    rt = make_runtime(
        state={
            "pending_card": sample_card.model_dump(),
            "drafted_this_turn": False,
        }
    )

    res = save_card.func(kanji="水", runtime=rt)

    assert isinstance(res, str)
    assert "STATUS: KANJI_MISMATCH" in res
    assert card_exists(conn, sample_card.kanji) is False


def test_save_card_handles_duplicate_and_clears_state(
    conn, sample_card, sample_facts, make_runtime
):
    add_card(conn, sample_card)
    rt = make_runtime(
        state={
            "pending_card": sample_card.model_dump(),
            "kanji_facts": sample_facts.model_dump(),
            "drafted_this_turn": False,
        },
        tool_call_id="call_save_dup",
    )

    res = save_card.func(kanji=sample_card.kanji, runtime=rt)
    msg = _single_tool_message(res, "call_save_dup")

    assert res.update["pending_card"] is None
    assert res.update["kanji_facts"] is None
    assert "STATUS: ALREADY_EXISTS" in msg.content


# --- discard_card ---


def test_discard_card_clears_state_without_saving(
    conn, sample_card, sample_facts, make_runtime
):
    rt = make_runtime(
        state={
            "pending_card": sample_card.model_dump(),
            "kanji_facts": sample_facts.model_dump(),
            "drafted_this_turn": True,
        },
        tool_call_id="call_discard_1",
    )

    res = discard_card.func(kanji=sample_card.kanji, runtime=rt)
    msg = _single_tool_message(res, "call_discard_1")

    assert res.update["pending_card"] is None
    assert res.update["kanji_facts"] is None
    assert res.update["drafted_this_turn"] is False
    assert "STATUS: DISCARDED" in msg.content
    assert sample_card.kanji in msg.content
    assert card_exists(conn, sample_card.kanji) is False


def test_discard_card_when_no_pending_draft(make_runtime):
    rt = make_runtime(state={"pending_card": None})

    res = discard_card.func(kanji="木", runtime=rt)

    assert isinstance(res, str)
    assert "STATUS: NO_PENDING_DRAFT" in res