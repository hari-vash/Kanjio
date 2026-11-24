from kanjio.schemas import Card

LINE_WIDTH = 60
DOUBLE_RULE = "=" * LINE_WIDTH
SINGLE_RULE = "-" * LINE_WIDTH


def render_card(card: Card) -> str:
    lines = [
        DOUBLE_RULE,
        f"  PROPOSED FLASHCARD — FRONT:  {card.kanji}",
        DOUBLE_RULE,
        f"  Meanings     : {', '.join(card.meanings)}",
        f"  On'yomi      : {', '.join(card.onyomi) or '—'}",
        f"  Kun'yomi     : {', '.join(card.kunyomi) or '—'}",
    ]

    stats: list[str] = []
    if card.stroke_count is not None:
        stats.append(f"{card.stroke_count} strokes")
    if card.grade is not None:
        stats.append(f"Grade: {card.grade}")
    if card.jlpt is not None:
        stats.append(f"JLPT: N{card.jlpt}")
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