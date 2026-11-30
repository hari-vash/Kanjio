from io import StringIO
from types import SimpleNamespace

import pytest
from langchain.messages import AIMessage, HumanMessage
from rich.console import Console

from kanjio.cli import (
    display_turn_result,
    extract_text,
    handle_command,
)
from kanjio.sessions import load_thread_id, set_thread_id


class _FakeAgent:
    def __init__(self, states: dict[str, dict] | None = None) -> None:
        self._states = states or {}

    def get_state(self, config: dict):
        tid = config["configurable"]["thread_id"]
        return SimpleNamespace(values=self._states.get(tid, {}))


def _make_console() -> tuple[Console, StringIO]:
    buf = StringIO()
    console = Console(file=buf, width=100, no_color=True, highlight=False)
    return console, buf


# --- extract_text ---


def test_extract_text_handles_string_and_mixed_content_blocks():
    assert extract_text(AIMessage(content="hello")) == "hello"

    mixed = AIMessage(
        content=[
            {"type": "thinking", "thinking": "internal thoughts"},
            {"type": "text", "text": "Visible line 1"},
            "Visible line 2",
        ]
    )
    assert extract_text(mixed) == "Visible line 1\nVisible line 2"


# --- handle_command ---


@pytest.mark.parametrize("text", ["quit", "EXIT", "/quit", "/exit"])
def test_handle_command_exits_on_quit_aliases(text):
    console, _ = _make_console()
    outcome = handle_command(text, _FakeAgent(), "sess-1", console)

    assert outcome.handled is True
    assert outcome.should_exit is True
    assert outcome.thread_id == "sess-1"


def test_handle_command_passes_regular_chat_through():
    console, buf = _make_console()
    outcome = handle_command("teach me 木", _FakeAgent(), "sess-1", console)

    assert outcome.handled is False
    assert outcome.should_exit is False
    assert buf.getvalue() == ""


def test_handle_command_help_prints_commands():
    console, buf = _make_console()
    outcome = handle_command("/help", _FakeAgent(), "sess-1", console)

    assert outcome.handled is True
    output = buf.getvalue()
    assert "/new" in output
    assert "/sessions" in output
    assert "/card" in output


def test_handle_command_new_creates_and_persists_session():
    console, buf = _make_console()
    set_thread_id("old-session")

    outcome = handle_command("/new", _FakeAgent(), "old-session", console)

    assert outcome.handled is True
    assert outcome.thread_id != "old-session"
    assert load_thread_id() == outcome.thread_id
    assert outcome.thread_id in buf.getvalue()


def test_handle_command_sessions_renders_table_including_empty_current(monkeypatch):
    monkeypatch.setattr("kanjio.cli.list_sessions", lambda limit=10: ["aa75b8833a8c"])
    agent = _FakeAgent(
        {
            "aa75b8833a8c": {
                "messages": [HumanMessage(content="teach me 店")],
            }
        }
    )
    console, buf = _make_console()

    outcome = handle_command("/sessions", agent, "fresh-id", console)

    assert outcome.handled is True
    output = buf.getvalue()
    assert "fresh-id" in output
    assert "(new, empty)" in output
    assert "aa75b8833a8c" in output
    assert "teach me 店" in output


def test_handle_command_resume_switches_session_and_shows_pending_notice(
    monkeypatch, sample_card
):
    monkeypatch.setattr(
        "kanjio.cli.resolve_session_prefix",
        lambda prefix: "aa75b8833a8c",
    )
    agent = _FakeAgent(
        {"aa75b8833a8c": {"pending_card": sample_card.model_dump()}}
    )
    console, buf = _make_console()

    outcome = handle_command("/resume aa75", agent, "old-id", console)

    assert outcome.handled is True
    assert outcome.thread_id == "aa75b8833a8c"
    assert load_thread_id() == "aa75b8833a8c"
    output = buf.getvalue()
    assert "Switched to session aa75b8833a8c" in output
    assert "pending draft for '木'" in output


def test_handle_command_resume_requires_argument():
    console, buf = _make_console()
    outcome = handle_command("/resume", _FakeAgent(), "sess-1", console)

    assert outcome.handled is True
    assert outcome.thread_id == "sess-1"
    assert "Usage: /resume" in buf.getvalue()


def test_handle_command_card_renders_pending_draft_or_empty_notice(sample_card):
    console, buf = _make_console()
    agent_with_draft = _FakeAgent(
        {"sess-1": {"pending_card": sample_card.model_dump()}}
    )
    handle_command("/card", agent_with_draft, "sess-1", console)
    assert "DRAFT FLASHCARD" in buf.getvalue()
    assert sample_card.kanji in buf.getvalue()

    console2, buf2 = _make_console()
    handle_command("/card", _FakeAgent(), "sess-1", console2)
    assert "No unsaved draft card" in buf2.getvalue()


def test_handle_command_rejects_unknown_slash_command():
    console, buf = _make_console()
    outcome = handle_command("/sesions", _FakeAgent(), "sess-1", console)

    assert outcome.handled is True
    assert outcome.should_exit is False
    assert "Unknown command '/sesions'" in buf.getvalue()


# --- display_turn_result ---


def test_display_turn_result_renders_draft_panel_and_reply(sample_card):
    console, buf = _make_console()
    result = {
        "drafted_this_turn": True,
        "pending_card": sample_card.model_dump(),
        "messages": [AIMessage(content="Want me to save it?")],
    }

    display_turn_result(result, console)
    output = buf.getvalue()

    assert "DRAFT FLASHCARD" in output
    assert sample_card.kanji in output
    assert "Tutor" in output
    assert "Want me to save it?" in output


def test_display_turn_result_renders_saved_panel_on_read_card(sample_card):
    console, buf = _make_console()
    result = {
        "drafted_this_turn": False,
        "read_card": sample_card.model_dump(),
        "messages": [AIMessage(content="Here is your saved card.")],
    }

    display_turn_result(result, console)
    output = buf.getvalue()

    assert "SAVED FLASHCARD" in output
    assert "DRAFT FLASHCARD" not in output
    assert "Here is your saved card." in output