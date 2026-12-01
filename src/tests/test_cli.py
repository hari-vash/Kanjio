from io import StringIO
from types import SimpleNamespace
import os

import pytest
from langchain.messages import AIMessage, HumanMessage
from rich.console import Console

from kanjio.cli import (
    display_turn_result,
    extract_text,
    handle_command,
    build_parser,
    ensure_api_key,
    extract_text,
    run_config_command
)
from kanjio.sessions import load_thread_id, set_thread_id
from kanjio.config import API_KEY_ENV_VAR, KanjioConfig, load_config, save_config
from kanjio.paths import config_path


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


# --- Argument parser ---


def test_build_parser_parses_flags_and_config_subcommands():
    parser = build_parser()

    assert parser.parse_args([]).command is None
    assert parser.parse_args(["--new"]).new is True
    assert parser.parse_args(["--resume", "aa75"]).resume == "aa75"

    cfg_args = parser.parse_args(["config"])
    assert cfg_args.command == "config"
    assert cfg_args.set_key is False
    assert cfg_args.clear_key is False

    assert parser.parse_args(["config", "--set-key"]).set_key is True
    assert parser.parse_args(["config", "--clear-key"]).clear_key is True


def test_build_parser_rejects_mutually_exclusive_flags():
    parser = build_parser()

    with pytest.raises(SystemExit):
        parser.parse_args(["--new", "--resume", "aa75"])

    with pytest.raises(SystemExit):
        parser.parse_args(["config", "--set-key", "--clear-key"])


# --- First-run onboarding (ensure_api_key) ---


def test_ensure_api_key_skips_prompt_when_env_set(monkeypatch):
    monkeypatch.setenv(API_KEY_ENV_VAR, "env-key-123456")
    console, _ = _make_console()

    def fail_if_prompted(_label):
        raise AssertionError("Should not prompt when GOOGLE_API_KEY is already set")

    cfg = ensure_api_key(console, prompt_fn=fail_if_prompted)

    assert cfg is not None


def test_ensure_api_key_exports_saved_config_key_without_prompt(monkeypatch):
    monkeypatch.delenv(API_KEY_ENV_VAR, raising=False)
    save_config(KanjioConfig(google_api_key="saved-key-123456"))
    console, _ = _make_console()

    def fail_if_prompted(_label):
        raise AssertionError("Should not prompt when config.json already has a key")

    cfg = ensure_api_key(console, prompt_fn=fail_if_prompted)

    assert cfg is not None
    assert os.environ.get(API_KEY_ENV_VAR) == "saved-key-123456"


def test_ensure_api_key_onboards_and_persists_key(monkeypatch):
    monkeypatch.delenv(API_KEY_ENV_VAR, raising=False)
    console, buf = _make_console()
    answers = iter(["   ", "AIzaOnboardedKey9876"])

    cfg = ensure_api_key(console, prompt_fn=lambda _label: next(answers))

    assert cfg is not None
    assert cfg.google_api_key == "AIzaOnboardedKey9876"
    assert load_config().google_api_key == "AIzaOnboardedKey9876"
    assert os.environ.get(API_KEY_ENV_VAR) == "AIzaOnboardedKey9876"
    assert "First-Time Setup" in buf.getvalue()
    assert "AIza••••••9876" in buf.getvalue()


def test_ensure_api_key_returns_none_on_cancel(monkeypatch):
    monkeypatch.delenv(API_KEY_ENV_VAR, raising=False)
    console, buf = _make_console()

    def cancel(_label):
        raise KeyboardInterrupt

    assert ensure_api_key(console, prompt_fn=cancel) is None
    assert "Setup cancelled" in buf.getvalue()


# --- kanjio config subcommand ---


def test_run_config_command_displays_masked_key_and_models(monkeypatch):
    monkeypatch.delenv(API_KEY_ENV_VAR, raising=False)
    save_config(
        KanjioConfig(google_api_key="AIzaVisibleCheck1234", primary_model="custom-gemma")
    )
    console, buf = _make_console()
    args = build_parser().parse_args(["config"])

    code = run_config_command(args, console)
    output = buf.getvalue()

    assert code == 0
    assert "AIza••••••1234" in output
    assert "AIzaVisibleCheck1234" not in output
    assert "custom-gemma" in output


def test_run_config_command_set_and_clear_key(monkeypatch):
    monkeypatch.delenv(API_KEY_ENV_VAR, raising=False)
    console, buf = _make_console()

    set_args = build_parser().parse_args(["config", "--set-key"])
    assert run_config_command(set_args, console, prompt_fn=lambda _: "AIzaNewKey4321") == 0
    assert load_config().google_api_key == "AIzaNewKey4321"
    assert "AIza••••••4321" in buf.getvalue()

    clear_args = build_parser().parse_args(["config", "--clear-key"])
    assert run_config_command(clear_args, console) == 0
    assert load_config().google_api_key is None


def test_run_config_command_reports_corrupt_config():
    config_path().write_text("{broken json", encoding="utf-8")
    console, buf = _make_console()
    args = build_parser().parse_args(["config"])

    assert run_config_command(args, console) == 1
    assert "Invalid config file" in buf.getvalue()