import json
from contextlib import closing

from langchain.tools import tool

from kanjio.dictionary import KanjiNotFoundError, DictionaryUnavailableError, lookup_kanji
from kanjio.schemas import Card, KanjiFacts, CardDraft
from kanjio.storage import add_card, card_exists, connect, DuplicateCardError
from langgraph.types import interrupt
from kanjio.card_builder import InvalidDraftError, build_card
from kanjio.render import render_card


MAX_ONYOMI_WORDS = 10
MAX_KUNYOMI_WORDS = 10


def format_facts_for_agent(facts: KanjiFacts) -> str:
    data = facts.model_dump(exclude={"other_words"})
    data["onyomi_words"] = data["onyomi_words"][:MAX_ONYOMI_WORDS]
    data["kunyomi_words"] = data["kunyomi_words"][:MAX_KUNYOMI_WORDS]
    return json.dumps(data, ensure_ascii=False)


@tool(
    "find_kanji",
    description="Search Database to check if a flashcard for this single kanji exists. Always call this tool FIRST for the active kanji"
)
def find_kanji(kanji: str) -> str:
    kanji = kanji.strip()
    with closing(connect()) as conn:
        if card_exists(conn, kanji):
            return f"Card for '{kanji}' already exists in the database. Do not create a new card."
        return f"Kanji '{kanji}' does NOT exist in database. Proceed to call lookup_kanji_facts('{kanji}')."


@tool(
    "lookup_kanji_facts",
    description="Fetch verified On'yomi, Kun'yomi, meanings, stroke count, grade, and real dictionary vocabulary words for a single kanji character. Use ONLY data from this tool."
)
def lookup_kanji_facts(kanji: str) -> str:
    try:
        facts = lookup_kanji(kanji)
    except ValueError as e:
        return f"Invalid input: {e}. Pass a single kanji character."
    except KanjiNotFoundError:
        return f"No dictionary entry found for '{kanji}'. Ask the learner to double-check the character."
    except DictionaryUnavailableError as e:
        return f"Dictionary lookup failed: {e}. Tell the learner the dictionary is temporarily unavailable."
    return format_facts_for_agent(facts)


def apply_decision(card: Card, decision: object) -> str:
    if not isinstance(decision, dict):
        return "Malformed decision received; nothing was saved."

    action = decision.get("action")

    if action == "approve":
        try:
            with closing(connect()) as conn:
                add_card(conn, card)
        except DuplicateCardError:
            return f"Card for '{card.kanji}' already exists in the deck. Nothing new was saved."
        return f"Card for '{card.kanji}' was saved to the deck."

    if action == "skip":
        return f"The learner skipped '{card.kanji}'. Nothing was saved."

    if action == "talk":
        text = decision.get("text")
        if not isinstance(text, str) or not text.strip():
            return "Malformed 'talk' decision (missing learner text); nothing was saved."
        return (
            f"The learner said: {text.strip()}\n"
            "Answer their question or revise the draft, then call save_card again when ready."
        )

    return f"Unknown decision action '{action}'; nothing was saved."


@tool(
    "save_card",
    args_schema=CardDraft,
    description=(
        "Build a kanji flashcard from your draft, show it to the learner for approval, "
        "and save it if they approve. Only call this after find_kanji confirms the card "
        "does not exist and lookup_kanji_facts has been called."
    ),
)
def save_card(**kwargs) -> str:
    draft = CardDraft.model_validate(kwargs)

    try:
        facts = lookup_kanji(draft.kanji)
    except ValueError as e:
        return f"Invalid input: {e}. Pass a single kanji character."
    except KanjiNotFoundError:
        return f"No dictionary entry found for '{draft.kanji}'. Ask the learner to double-check the character."
    except DictionaryUnavailableError as e:
        return f"Dictionary lookup failed: {e}. Tell the learner the dictionary is temporarily unavailable."

    try:
        card = build_card(facts, draft)
    except InvalidDraftError as e:
        return f"Draft rejected: {e} Fix the draft and call save_card again."

    with closing(connect()) as conn:
        if card_exists(conn, draft.kanji):
            return f"Card for '{draft.kanji}' already exists in the deck. Do not create a new card."

    decision = interrupt(render_card(card))
    return apply_decision(card, decision)


TOOLS = [
    find_kanji,
    lookup_kanji_facts,
    save_card,
]