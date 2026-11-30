from rich import box
from rich.console import Group, RenderableType
from rich.panel import Panel
from rich.rule import Rule
from rich.table import Table
from rich.text import Text

from kanjio.schemas import Card

LINE_WIDTH = 60
DOUBLE_RULE = "=" * LINE_WIDTH
SINGLE_RULE = "-" * LINE_WIDTH


def _format_stats(card: Card) -> list[str]:
    stats: list[str] = []
    if card.stroke_count is not None:
        stats.append(f"{card.stroke_count} strokes")
    if card.grade is not None:
        stats.append(f"Grade: {card.grade}")
    if card.jlpt is not None:
        stats.append(f"JLPT: N{card.jlpt}")
    return stats


def render_card(card: Card, *, saved: bool = False) -> str:
    label = "SAVED FLASHCARD" if saved else "PROPOSED FLASHCARD"
    lines = [
        DOUBLE_RULE,
        f"  {label} — FRONT:  {card.kanji}",
        DOUBLE_RULE,
        f"  Meanings     : {', '.join(card.meanings)}",
        f"  On'yomi      : {', '.join(card.onyomi) or '—'}",
        f"  Kun'yomi     : {', '.join(card.kunyomi) or '—'}",
    ]

    stats = _format_stats(card)
    if stats:
        lines.append(f"  Stats        : {' | '.join(stats)}")

    if card.onyomi_words or card.kunyomi_words:
        lines.append(SINGLE_RULE)
        if card.onyomi_words:
            lines.append("  On'yomi Examples:")
            for w in card.onyomi_words:
                lines.append(f"- {w.word}[{w.reading}] - {w.meaning}")
        if card.kunyomi_words:
            lines.append("  Kun'yomi Examples:")
            for w in card.kunyomi_words:
                lines.append(f"- {w.word}[{w.reading}] - {w.meaning}")

    lines.append(SINGLE_RULE)
    lines.append("  2-Turn Conversation:")
    for turn in card.conversation:
        lines.append(f"    {turn.speaker}: {turn.japanese}")
        lines.append(f"       ({turn.english})")

    if card.mnemonic or card.note:
        lines.append(SINGLE_RULE)
        if card.mnemonic:
            lines.append(f"  Mnemonic     : {card.mnemonic}")
        if card.note:
            lines.append(f"  Note         : {card.note}")

    lines.append(DOUBLE_RULE)
    return "\n".join(lines)


def render_card_panel(card: Card, *, saved: bool = False) -> Panel:
    parts: list[RenderableType] = []

    meta = Table.grid(padding=(0, 2))
    meta.add_column(style="dim", no_wrap=True)
    meta.add_column()
    meta.add_row("Kanji", Text(card.kanji, style="bold cyan"))
    meta.add_row("Meanings", Text(", ".join(card.meanings), style="bold"))
    meta.add_row("On'yomi", Text(", ".join(card.onyomi) or "—"))
    meta.add_row("Kun'yomi", Text(", ".join(card.kunyomi) or "—"))

    stats = _format_stats(card)
    if stats:
        meta.add_row("Stats", Text(" | ".join(stats), style="dim"))

    parts.append(meta)

    if card.onyomi_words or card.kunyomi_words:
        parts.append(Rule(style="dim"))
        if card.onyomi_words:
            parts.append(Text("On'yomi Examples", style="bold"))
            for w in card.onyomi_words:
                parts.append(
                    Text.assemble(
                        ("  • ", "dim"),
                        (w.word, "bold"),
                        (f"[{w.reading}]", "cyan"),
                        (f" — {w.meaning}", ""),
                    )
                )
        if card.kunyomi_words:
            parts.append(Text("Kun'yomi Examples", style="bold"))
            for w in card.kunyomi_words:
                parts.append(
                    Text.assemble(
                        ("  • ", "dim"),
                        (w.word, "bold"),
                        (f"[{w.reading}]", "cyan"),
                        (f" — {w.meaning}", ""),
                    )
                )

    parts.append(Rule(style="dim"))
    parts.append(Text("2-Turn Conversation", style="bold"))
    for turn in card.conversation:
        parts.append(
            Text.assemble(
                ("  ", ""),
                (f"{turn.speaker}: ", "bold cyan"),
                (turn.japanese, ""),
            )
        )
        parts.append(Text(f"     ({turn.english})", style="dim italic"))

    if card.mnemonic or card.note:
        parts.append(Rule(style="dim"))
        footer = Table.grid(padding=(0, 2))
        footer.add_column(style="dim", no_wrap=True)
        footer.add_column()
        if card.mnemonic:
            footer.add_row("Mnemonic", Text(card.mnemonic))
        if card.note:
            footer.add_row("Note", Text(card.note))
        parts.append(footer)

    border_style = "green" if saved else "yellow"
    title = Text(
        "SAVED FLASHCARD" if saved else "DRAFT FLASHCARD",
        style=f"bold {border_style}",
    )

    return Panel(
        Group(*parts),
        title=title,
        title_align="left",
        border_style=border_style,
        box=box.ROUNDED,
        padding=(1, 2),
        expand=False,
    )


def render_sessions_table(
    rows: list[tuple[str, int, str]],
    active_id: str,
) -> Table:
    table = Table(
        title="Recent Sessions",
        title_justify="left",
        box=box.ROUNDED,
        border_style="dim",
        header_style="bold",
    )
    table.add_column("", width=1, justify="center")
    table.add_column("Session", style="cyan", no_wrap=True)
    table.add_column("Msgs", justify="right", style="dim", no_wrap=True)
    table.add_column("Preview", overflow="ellipsis", max_width=50)

    for tid, msg_count, preview in rows:
        is_active = tid == active_id
        marker = Text("*", style="bold green") if is_active else Text("")
        table.add_row(marker, Text(tid), str(msg_count), Text(preview))

    return table


def render_welcome(thread_id: str) -> Panel:
    body = Text.assemble(
        ("Kanjio", "bold cyan"),
        ("  —  Japanese Kanji Tutor\n", "dim"),
        ("Session: ", "dim"),
        (thread_id, "cyan"),
        ("\nType a kanji to study, ", "dim"),
        ("/help", "bold"),
        (" for commands, or ", "dim"),
        ("quit", "bold"),
        (" to leave.", "dim"),
    )
    return Panel(
        body,
        border_style="cyan",
        box=box.ROUNDED,
        padding=(0, 2),
        expand=False,
    )


def render_help() -> Panel:
    table = Table.grid(padding=(0, 2))
    table.add_column(style="bold cyan", no_wrap=True)
    table.add_column()

    commands = [
        ("/new", "Start a fresh conversation session"),
        ("/sessions", "List recent saved sessions"),
        ("/resume <id>", "Switch to a previous session by ID or prefix"),
        ("/card", "Re-display the current unsaved draft card"),
        ("/help", "Show this command list"),
        ("/quit, /exit", "Leave Kanjio (plain quit/exit also work)"),
    ]
    for cmd, desc in commands:
        table.add_row(cmd, desc)

    return Panel(
        table,
        title=Text("Commands", style="bold"),
        title_align="left",
        border_style="dim",
        box=box.ROUNDED,
        padding=(0, 2),
        expand=False,
    )