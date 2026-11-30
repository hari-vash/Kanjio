from contextlib import closing
from dataclasses import dataclass
from typing import Any

from dotenv import load_dotenv
from langchain_google_genai.chat_models import GoogleAPIError
from prompt_toolkit import PromptSession
from prompt_toolkit.completion import WordCompleter
from prompt_toolkit.formatted_text import HTML
from prompt_toolkit.history import FileHistory
from rich.console import Console
from rich.markdown import Markdown

from kanjio.agent import open_agent
from kanjio.paths import history_path
from kanjio.render import (
    render_card_panel,
    render_help,
    render_sessions_table,
    render_welcome,
)
from kanjio.schemas import Card
from kanjio.sessions import (
    AmbiguousSessionError,
    SessionNotFoundError,
    list_sessions,
    load_thread_id,
    new_thread_id,
    resolve_session_prefix,
    set_thread_id,
)
from kanjio.storage import connect, init_db

SLASH_COMMANDS = [
    "/new",
    "/sessions",
    "/resume",
    "/card",
    "/help",
    "/quit",
    "/exit",
]


@dataclass
class CommandOutcome:
    handled: bool
    thread_id: str
    should_exit: bool = False


def extract_text(msg: Any) -> str:
    if isinstance(msg.content, str):
        return msg.content
    parts: list[str] = []
    for block in msg.content:
        if isinstance(block, str):
            parts.append(block)
        elif isinstance(block, dict) and block.get("type") == "text":
            parts.append(block["text"])
    return "\n".join(parts)


def get_pending_card(agent: Any, thread_id: str) -> Card | None:
    snapshot = agent.get_state({"configurable": {"thread_id": thread_id}})
    raw = snapshot.values.get("pending_card") if snapshot and snapshot.values else None
    if not raw:
        return None
    return Card.model_validate(raw)


def print_pending_notice(agent: Any, thread_id: str, console: Console) -> None:
    pending = get_pending_card(agent, thread_id)
    if pending:
        console.print(
            f"[yellow]Resumed session — pending draft for '{pending.kanji}' "
            f"waiting for review (/card to view).[/yellow]\n"
        )


def build_session_rows(
    agent: Any, active_id: str, limit: int = 10
) -> list[tuple[str, int, str]]:
    tids = list_sessions(limit=limit)
    rows: list[tuple[str, int, str]] = []

    if active_id not in tids:
        rows.append((active_id, 0, "(new, empty)"))

    for tid in tids:
        snap = agent.get_state({"configurable": {"thread_id": tid}})
        msgs = snap.values.get("messages", []) if snap and snap.values else []
        preview = next(
            (
                extract_text(m).strip()
                for m in msgs
                if getattr(m, "type", None) == "human"
            ),
            "(empty)",
        )
        rows.append((tid, len(msgs), preview))

    return rows


def handle_command(
    user_text: str,
    agent: Any,
    thread_id: str,
    console: Console,
) -> CommandOutcome:
    lowered = user_text.lower()

    if lowered in {"quit", "exit", "/quit", "/exit"}:
        return CommandOutcome(handled=True, thread_id=thread_id, should_exit=True)

    if not user_text.startswith("/"):
        return CommandOutcome(handled=False, thread_id=thread_id)

    parts = user_text.split(maxsplit=1)
    cmd = parts[0].lower()
    arg = parts[1].strip() if len(parts) > 1 else ""

    if cmd == "/help":
        console.print()
        console.print(render_help())
        console.print()
        return CommandOutcome(handled=True, thread_id=thread_id)

    if cmd == "/new":
        new_id = new_thread_id()
        console.print(f"\n[cyan]Started new session ({new_id}).[/cyan]\n")
        return CommandOutcome(handled=True, thread_id=new_id)

    if cmd == "/sessions":
        rows = build_session_rows(agent, active_id=thread_id)
        console.print()
        console.print(render_sessions_table(rows, active_id=thread_id))
        console.print()
        return CommandOutcome(handled=True, thread_id=thread_id)

    if cmd == "/resume":
        if not arg:
            console.print("\n[yellow]Usage: /resume <session_id_prefix>[/yellow]\n")
            return CommandOutcome(handled=True, thread_id=thread_id)
        try:
            matched_id = resolve_session_prefix(arg)
        except AmbiguousSessionError as e:
            console.print(
                f"\n[yellow]Ambiguous prefix '{e.prefix}': {', '.join(e.matches)}[/yellow]\n"
            )
            return CommandOutcome(handled=True, thread_id=thread_id)
        except SessionNotFoundError as e:
            console.print(f"\n[yellow]{e}[/yellow]\n")
            return CommandOutcome(handled=True, thread_id=thread_id)

        set_thread_id(matched_id)
        console.print(f"\n[green]Switched to session {matched_id}.[/green]\n")
        print_pending_notice(agent, matched_id, console)
        return CommandOutcome(handled=True, thread_id=matched_id)

    if cmd == "/card":
        pending = get_pending_card(agent, thread_id)
        console.print()
        if pending:
            console.print(render_card_panel(pending, saved=False))
        else:
            console.print("[dim]No unsaved draft card in the current session.[/dim]")
        console.print()
        return CommandOutcome(handled=True, thread_id=thread_id)

    console.print(
        f"\n[yellow]Unknown command '{cmd}'. Type /help for available commands.[/yellow]\n"
    )
    return CommandOutcome(handled=True, thread_id=thread_id)


def display_turn_result(result: dict[str, Any], console: Console) -> None:
    card_rendered = False
    if result.get("drafted_this_turn") and result.get("pending_card"):
        card = Card.model_validate(result["pending_card"])
        console.print()
        console.print(render_card_panel(card, saved=False))
        card_rendered = True
    elif result.get("read_card"):
        card = Card.model_validate(result["read_card"])
        console.print()
        console.print(render_card_panel(card, saved=True))
        card_rendered = True

    messages = result.get("messages") or []
    reply = extract_text(messages[-1]).strip() if messages else ""
    if reply:
        console.print("\n[bold green]Tutor[/bold green]")
        console.print(Markdown(reply))
        console.print()
    elif card_rendered:
        console.print()


def main() -> None:
    load_dotenv()

    with closing(connect()) as conn:
        init_db(conn)

    console = Console()
    thread_id = load_thread_id()

    prompt_session = PromptSession(
        history=FileHistory(str(history_path())),
        completer=WordCompleter(SLASH_COMMANDS, sentence=True, ignore_case=True),
    )

    with open_agent() as agent:
        console.print()
        console.print(render_welcome(thread_id))
        console.print()
        print_pending_notice(agent, thread_id, console)

        while True:
            try:
                user_text = prompt_session.prompt(
                    HTML("<b><ansicyan>You › </ansicyan></b>")
                ).strip()
            except (EOFError, KeyboardInterrupt):
                console.print("\n[dim]Bye![/dim]")
                break

            if not user_text:
                continue

            outcome = handle_command(user_text, agent, thread_id, console)
            thread_id = outcome.thread_id
            if outcome.should_exit:
                console.print("[dim]Bye![/dim]")
                break
            if outcome.handled:
                continue

            config = {"configurable": {"thread_id": thread_id}}
            try:
                with console.status("[cyan]Thinking...[/cyan]", spinner="dots"):
                    result = agent.invoke(
                        {"messages": [{"role": "user", "content": user_text}]},
                        config=config,
                    )
            except KeyboardInterrupt:
                console.print("\n[yellow]Cancelled current request.[/yellow]\n")
                continue
            except GoogleAPIError as e:
                console.print(
                    f"\n[red]API unavailable — session preserved, try again in a moment.[/red]\n"
                    f"[dim]{e}[/dim]\n"
                )
                continue

            display_turn_result(result, console)


if __name__ == "__main__":
    main()