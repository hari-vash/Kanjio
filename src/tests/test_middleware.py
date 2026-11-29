from dataclasses import dataclass
from types import SimpleNamespace
from typing import Any

import pytest
from langchain.messages import AIMessage, HumanMessage, ToolMessage
from langgraph.types import Command

from kanjio.middleware import (
    PENDING_ONLY_TOOLS,
    TurnGuardMiddleware,
    _get_tool_name,
)
from kanjio.schemas import KanjioState
from kanjio.tools import TOOLS


def _make_tool_request(
    name: str,
    state: dict[str, Any] | None = None,
    tool_call_id: str = "call_1",
    args: dict[str, Any] | None = None,
):
    return SimpleNamespace(
        tool_call={"name": name, "id": tool_call_id, "args": args or {}},
        state=state if state is not None else {},
    )


@dataclass
class _FakeModelRequest:
    state: dict[str, Any]
    tools: list[Any]
    overridden: bool = False

    def override(self, *, tools: list[Any]) -> "_FakeModelRequest":
        return _FakeModelRequest(state=self.state, tools=tools, overridden=True)


# --- Schema & helper ---


def test_middleware_declares_kanjio_state_schema():
    assert TurnGuardMiddleware.state_schema is KanjioState


@pytest.mark.parametrize(
    "tool_obj, expected",
    [
        (SimpleNamespace(name="save_card"), "save_card"),
        ({"name": "discard_card"}, "discard_card"),
        ({"type": "function", "function": {"name": "save_card"}}, "save_card"),
        ({"type": "function", "function": {}}, None),
        ({}, None),
        (object(), None),
    ],
)
def test_get_tool_name_handles_objects_and_dicts(tool_obj, expected):
    assert _get_tool_name(tool_obj) == expected


# --- before_agent ---


def test_before_agent_resets_only_turn_scoped_flags(sample_card, sample_facts, make_runtime):
    mw = TurnGuardMiddleware()
    state = {
        "messages": [],
        "drafted_this_turn": True,
        "read_card": sample_card.model_dump(),
        "pending_card": sample_card.model_dump(),
        "kanji_facts": sample_facts.model_dump(),
    }

    update = mw.before_agent(state, make_runtime())

    assert update == {
        "drafted_this_turn": False,
        "read_card": None,
    }
    assert "pending_card" not in update
    assert "kanji_facts" not in update


def test_before_agent_handles_fresh_empty_state(make_runtime):
    mw = TurnGuardMiddleware()

    assert mw.before_agent({"messages": []}, make_runtime()) == {
        "drafted_this_turn": False,
        "read_card": None,
    }


# --- wrap_tool_call ---


@pytest.mark.parametrize(
    "tool_name",
    ["find_kanji", "read_card", "lookup_kanji_facts", "build_card", "discard_card"],
)
def test_wrap_tool_call_forwards_non_save_tools_even_when_drafted(tool_name):
    mw = TurnGuardMiddleware()
    expected = Command(update={"pending_card": None})
    seen_requests = []

    def handler(req):
        seen_requests.append(req)
        return expected

    ai_msg = AIMessage(
        content="",
        tool_calls=[
            {"name": "build_card", "id": "c1", "args": {}},
            {"name": tool_name, "id": "c2", "args": {}},
        ],
    )
    req = _make_tool_request(
        name=tool_name,
        state={"messages": [ai_msg], "drafted_this_turn": True},
        tool_call_id="c2",
    )

    res = mw.wrap_tool_call(req, handler)

    assert res is expected
    assert seen_requests == [req]


def test_wrap_tool_call_blocks_save_card_when_drafted_this_turn():
    mw = TurnGuardMiddleware()
    called = False

    def handler(_req):
        nonlocal called
        called = True
        return ToolMessage(content="saved", tool_call_id="c_save")

    req = _make_tool_request(
        name="save_card",
        state={"messages": [], "drafted_this_turn": True},
        tool_call_id="c_save",
        args={"kanji": "木"},
    )

    res = mw.wrap_tool_call(req, handler)

    assert called is False
    assert isinstance(res, ToolMessage)
    assert res.tool_call_id == "c_save"
    assert "STATUS: BLOCKED_SAME_TURN" in res.content
    assert "NEXT STEP:" in res.content


def test_wrap_tool_call_blocks_save_card_in_same_batch_as_build_card():
    mw = TurnGuardMiddleware()
    called = False

    def handler(_req):
        nonlocal called
        called = True
        return ToolMessage(content="saved", tool_call_id="c_save")

    ai_msg = AIMessage(
        content="",
        tool_calls=[
            {"name": "build_card", "id": "c_build", "args": {}},
            {"name": "save_card", "id": "c_save", "args": {"kanji": "木"}},
        ],
    )
    req = _make_tool_request(
        name="save_card",
        state={"messages": [ai_msg], "drafted_this_turn": False},
        tool_call_id="c_save",
        args={"kanji": "木"},
    )

    res = mw.wrap_tool_call(req, handler)

    assert called is False
    assert isinstance(res, ToolMessage)
    assert res.tool_call_id == "c_save"
    assert "STATUS: BLOCKED_SAME_TURN" in res.content


def test_wrap_tool_call_allows_save_card_on_subsequent_turn():
    mw = TurnGuardMiddleware()
    expected = Command(update={"pending_card": None})
    called = False

    def handler(_req):
        nonlocal called
        called = True
        return expected

    prior_build = AIMessage(
        content="",
        tool_calls=[{"name": "build_card", "id": "c1", "args": {}}],
    )
    current_save = AIMessage(
        content="",
        tool_calls=[{"name": "save_card", "id": "c2", "args": {"kanji": "木"}}],
    )
    req = _make_tool_request(
        name="save_card",
        state={
            "messages": [
                prior_build,
                ToolMessage(content="STATUS: DRAFT_STAGED", tool_call_id="c1"),
                HumanMessage(content="looks good, save it"),
                current_save,
            ],
            "drafted_this_turn": False,
        },
        tool_call_id="c2",
        args={"kanji": "木"},
    )

    res = mw.wrap_tool_call(req, handler)

    assert called is True
    assert res is expected


@pytest.mark.parametrize(
    "state",
    [
        {},
        {"messages": None, "drafted_this_turn": False},
        {"messages": [], "drafted_this_turn": False},
        {"messages": [HumanMessage(content="save it")], "drafted_this_turn": False},
    ],
)
def test_wrap_tool_call_allows_save_card_with_empty_or_non_ai_messages(state):
    mw = TurnGuardMiddleware()
    expected = ToolMessage(content="STATUS: SAVED", tool_call_id="c3")

    req = _make_tool_request(name="save_card", state=state, tool_call_id="c3")

    res = mw.wrap_tool_call(req, lambda _r: expected)

    assert res is expected


# --- wrap_model_call ---


@pytest.mark.parametrize(
    "state",
    [
        {},
        {"pending_card": None, "drafted_this_turn": False},
    ],
)
def test_wrap_model_call_hides_pending_only_tools_when_no_pending_card(state):
    mw = TurnGuardMiddleware()
    original_tools = list(TOOLS)
    req = _FakeModelRequest(state=state, tools=original_tools)
    captured = {}

    def handler(modified_req):
        captured["req"] = modified_req
        return "model_response"

    res = mw.wrap_model_call(req, handler)

    assert res == "model_response"
    assert captured["req"].overridden is True
    exposed_names = {t.name for t in captured["req"].tools}
    assert exposed_names.isdisjoint(PENDING_ONLY_TOOLS)
    assert exposed_names == {
        "find_kanji",
        "read_card",
        "lookup_kanji_facts",
        "build_card",
    }
    # Original request tools list must not be mutated
    assert len(original_tools) == len(TOOLS)


def test_wrap_model_call_hides_pending_only_tools_when_drafted_this_turn(sample_card):
    mw = TurnGuardMiddleware()
    req = _FakeModelRequest(
        state={
            "pending_card": sample_card.model_dump(),
            "drafted_this_turn": True,
        },
        tools=list(TOOLS),
    )
    captured = {}

    def handler(modified_req):
        captured["req"] = modified_req
        return "model_response"

    mw.wrap_model_call(req, handler)

    exposed_names = {t.name for t in captured["req"].tools}
    assert exposed_names.isdisjoint(PENDING_ONLY_TOOLS)
    assert len(exposed_names) == len(TOOLS) - len(PENDING_ONLY_TOOLS)


def test_wrap_model_call_exposes_all_tools_when_pending_from_prior_turn(sample_card):
    mw = TurnGuardMiddleware()
    req = _FakeModelRequest(
        state={
            "pending_card": sample_card.model_dump(),
            "drafted_this_turn": False,
        },
        tools=list(TOOLS),
    )
    captured = {}

    def handler(passed_req):
        captured["req"] = passed_req
        return "model_response"

    res = mw.wrap_model_call(req, handler)

    assert res == "model_response"
    assert captured["req"] is req
    assert captured["req"].overridden is False
    assert {t.name for t in captured["req"].tools} == {t.name for t in TOOLS}


def test_wrap_model_call_filters_dict_tool_schemas():
    mw = TurnGuardMiddleware()
    dict_tools = [
        {"name": "find_kanji"},
        {"name": "save_card"},
        {"type": "function", "function": {"name": "discard_card"}},
        {"type": "function", "function": {"name": "build_card"}},
    ]
    req = _FakeModelRequest(state={"pending_card": None}, tools=dict_tools)
    captured = {}

    mw.wrap_model_call(req, lambda r: captured.setdefault("req", r))

    remaining = [_get_tool_name(t) for t in captured["req"].tools]
    assert remaining == ["find_kanji", "build_card"]