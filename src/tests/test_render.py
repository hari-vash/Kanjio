from io import StringIO

from rich.console import Console

from kanjio.render import (
    render_card,
    render_card_panel,
    render_help,
    render_sessions_table,
    render_welcome,
)


def _to_plain_text(renderable, width: int = 100) -> str:
    buf = StringIO()
    console = Console(file=buf, width=width, no_color=True, highlight=False)
    console.print(renderable)
    return buf.getvalue()


# --- Plain-text render_card ---


def test_render_card_includes_core_fields_and_furigana(sample_card):
    text = render_card(sample_card)

    assert f"PROPOSED FLASHCARD — FRONT:  {sample_card.kanji}" in text
    assert "Meanings     :" in text

    # Example words formatted as word[reading] - meaning
    first_example = (sample_card.onyomi_words or sample_card.kunyomi_words)[0]
    assert f"- {first_example.word}[{first_example.reading}] - {first_example.meaning}" in text

    # Conversation includes bracket furigana and English underneath
    first_turn = sample_card.conversation[0]
    assert f"{first_turn.speaker}: {first_turn.japanese}" in text
    assert f"({first_turn.english})" in text
    assert "[" in first_turn.japanese and "]" in first_turn.japanese


def test_render_card_saved_flag_changes_banner(sample_card):
    text = render_card(sample_card, saved=True)

    assert f"SAVED FLASHCARD — FRONT:  {sample_card.kanji}" in text
    assert "PROPOSED FLASHCARD" not in text


def test_render_card_omits_individual_missing_stats(sample_card):
    card = sample_card.model_copy(update={"grade": None, "jlpt": None})

    text = render_card(card)

    assert "Stats        :" in text
    assert "strokes" in text
    assert "Grade:" not in text
    assert "JLPT:" not in text
    assert "None" not in text


def test_render_card_omits_stats_line_when_all_stats_missing(sample_card):
    card = sample_card.model_copy(
        update={"stroke_count": None, "grade": None, "jlpt": None}
    )

    text = render_card(card)

    assert "Stats" not in text
    assert "None" not in text


def test_render_card_omits_empty_note(sample_card):
    card = sample_card.model_copy(update={"note": None})

    text = render_card(card)

    assert "Note" not in text
    assert "None" not in text


# --- Rich render_card_panel ---


def test_render_card_panel_draft_vs_saved_styling(sample_card):
    draft_panel = render_card_panel(sample_card, saved=False)
    saved_panel = render_card_panel(sample_card, saved=True)

    assert draft_panel.border_style == "yellow"
    assert saved_panel.border_style == "green"

    draft_text = _to_plain_text(draft_panel)
    saved_text = _to_plain_text(saved_panel)

    assert "DRAFT FLASHCARD" in draft_text
    assert "SAVED FLASHCARD" in saved_text
    assert sample_card.kanji in draft_text
    assert "木曜[もくよう]" in draft_text
    assert "庭木[にわき]" in draft_text


def test_render_card_panel_escapes_bracket_text_safely(sample_card):
    card = sample_card.model_copy(update={"note": "Seen in [bold]Yotsuba[/bold]"})

    text = _to_plain_text(render_card_panel(card))

    assert "Seen in [bold]Yotsuba[/bold]" in text


def test_render_card_panel_omits_missing_stats_and_note(sample_card):
    card = sample_card.model_copy(
        update={"stroke_count": None, "grade": None, "jlpt": None, "note": None}
    )

    text = _to_plain_text(render_card_panel(card))

    assert "Stats" not in text
    assert "Note" not in text
    assert "None" not in text


# --- Sessions table, welcome, and help ---


def test_render_sessions_table_marks_active_session():
    rows = [
        ("aa75b8833a8c", 14, "teach me 店"),
        ("b2f66a2b1530", 2, "do we have 水"),
    ]
    text = _to_plain_text(render_sessions_table(rows, active_id="aa75b8833a8c"))

    assert "aa75b8833a8c" in text
    assert "b2f66a2b1530" in text
    assert "teach me 店" in text
    assert "*" in text


def test_render_welcome_includes_session_id():
    text = _to_plain_text(render_welcome("aa75b8833a8c"))

    assert "Kanjio" in text
    assert "aa75b8833a8c" in text
    assert "/help" in text


def test_render_help_lists_all_slash_commands():
    text = _to_plain_text(render_help())

    for cmd in ("/new", "/sessions", "/resume", "/card", "/help", "/quit"):
        assert cmd in text