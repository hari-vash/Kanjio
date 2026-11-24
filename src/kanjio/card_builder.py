from pydantic import ValidationError

from kanjio.schemas import Card, CardDraft, CardOverrides, ExampleWord, KanjiFacts

MIN_PICKS = 1
MAX_PICKS = 3


class InvalidDraftError(Exception):
    """The agent's draft is invalid and must be revised."""


def _resolve_picks(picks: list[str],available_words: list[ExampleWord],label: str) -> list[ExampleWord]:
    if not available_words:
        if picks:
            raise InvalidDraftError(
                f"{label} must be empty because the dictionary has no words in that list."
            )
        return []

    by_word = {w.word: w for w in available_words}
    valid_list = ", ".join(by_word)

    if not (MIN_PICKS <= len(picks) <= MAX_PICKS):
        raise InvalidDraftError(
            f"{label} must have {MIN_PICKS} to {MAX_PICKS} words (got {len(picks)}). "
            f"Valid choices: {valid_list}"
        )

    seen: set[str] = set()
    resolved: list[ExampleWord] = []
    for pick in picks:
        if pick not in by_word:
            raise InvalidDraftError(
                f"'{pick}' is not in the allowed {label} list. "
                f"Valid choices: {valid_list}"
            )
        if pick in seen:
            raise InvalidDraftError(
                f"Duplicate word '{pick}' in {label}. Pick distinct words."
            )
        seen.add(pick)
        resolved.append(by_word[pick])

    return resolved


def _override(value, fallback):
    return fallback if value is None else value


def build_card(facts: KanjiFacts, draft: CardDraft) -> Card:
    if draft.kanji != facts.kanji:
        raise InvalidDraftError(
            f"Draft kanji '{draft.kanji}' does not match looked-up kanji '{facts.kanji}'."
        )

    onyomi_words = _resolve_picks(draft.onyomi_picks, facts.onyomi_words, "onyomi_picks")
    kunyomi_words = _resolve_picks(draft.kunyomi_picks, facts.kunyomi_words, "kunyomi_picks")

    ov = draft.overrides or CardOverrides()

    try:
        return Card(
            kanji=facts.kanji,
            meanings=_override(ov.meanings, facts.meanings),
            onyomi=_override(ov.onyomi, facts.onyomi),
            kunyomi=_override(ov.kunyomi, facts.kunyomi),
            stroke_count=_override(ov.stroke_count, facts.stroke_count),
            grade=_override(ov.grade, facts.grade),
            jlpt=_override(ov.jlpt, facts.jlpt),
            onyomi_words=onyomi_words,
            kunyomi_words=kunyomi_words,
            conversation=draft.conversation,
            mnemonic=draft.mnemonic,
            note=draft.note,
        )
    except ValidationError as e:
        raise InvalidDraftError(str(e)) from e