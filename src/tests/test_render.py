from kanjio.render import render_card


def test_render_card_includes_core_fields_and_furigana(sample_card):
    text = render_card(sample_card)

    assert f"FRONT:  {sample_card.kanji}" in text
    assert "Meanings     :" in text

    # Example words formatted as word[reading] - meaning
    first_example = (sample_card.onyomi_words or sample_card.kunyomi_words)[0]
    assert f"- {first_example.word}[{first_example.reading}] - {first_example.meaning}" in text

    # Conversation includes bracket furigana and English underneath
    first_turn = sample_card.conversation[0]
    assert f"{first_turn.speaker}: {first_turn.japanese}" in text
    assert f"({first_turn.english})" in text
    assert "[" in first_turn.japanese and "]" in first_turn.japanese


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