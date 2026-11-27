import json
from contextlib import closing
from pydantic import ValidationError

from langchain.tools import tool, ToolRuntime
from langchain.messages import ToolMessage
from langgraph.types import Command

from kanjio.dictionary import KanjiNotFoundError, DictionaryUnavailableError, lookup_kanji
from kanjio.schemas import Card, KanjiFacts, CardDraft, KanjioState, DialogueTurn, CardOverrides
from kanjio.storage import add_card, card_exists, get_card, connect, DuplicateCardError
from kanjio.card_builder import InvalidDraftError, build_card as assemble_card


MAX_ONYOMI_WORDS = 10
MAX_KUNYOMI_WORDS = 10


def format_facts_for_agent(facts: KanjiFacts) -> str:
    data = facts.model_dump(exclude={"other_words"})
    data["onyomi_words"] = data["onyomi_words"][:MAX_ONYOMI_WORDS]
    data["kunyomi_words"] = data["kunyomi_words"][:MAX_KUNYOMI_WORDS]
    return json.dumps(data, ensure_ascii=False)


@tool(
    "find_kanji",
    description="Check whether a kanji exists in the database WITHOUT displaying its card. Call FIRST when starting a new kanji workflow, or when the learner only asks if a kanji is saved."
)
def find_kanji(kanji: str) -> str:
    kanji = kanji.strip()
    with closing(connect()) as conn:
        if card_exists(conn=conn, kanji=kanji):
            return (
                f"STATUS: EXISTS | Kanji '{kanji}' is already in the database.\n"
                "NEXT STEP: "
                "1) If the learner only asked whether it exists, simply tell them Yes—do NOT call read_card. "
                f"2) If the learner wants to study or view it, call read_card('{kanji}'). "
                "Never create a duplicate card. DO NOT CALL build_card or save_card"
            )

        return (
            f"STATUS: NOT_FOUND | Kanji '{kanji}' is NOT in the database.\n"
            "NEXT STEP: "
            "1) If the learner only asked whether it exists, simply tell them No—stop here. "
            f"2) If the learner wants to learn it or make a card, call lookup_kanji_facts('{kanji}')."
        )


@tool(
    "read_card",
    description="Load and display an existing flashcard in the app UI. Call when the learner asks to view, review, or show a saved card, or when find_kanji confirms a card exists during study."
)
def read_card(kanji: str, runtime: ToolRuntime[None, KanjioState]) -> Command:
    kanji = kanji.strip()

    with closing(connect()) as conn:
        card = get_card(conn=conn, kanji=kanji)

    if not card:
        return Command(
            update={
                "read_card": None,
                "messages": [
                    ToolMessage(
                        content=(
                            f"STATUS: NOT_FOUND | Kanji '{kanji}' does not exist in database. "
                            f"NEXT STEP: Proceed to call lookup_kanji_facts('{kanji}')."
                        ),
                        tool_call_id=runtime.tool_call_id
                    )
                ],
            }
        )

    return Command(
        update={
            "read_card": card.model_dump(),
            "messages": [
                ToolMessage(
                    content=(
                        f"STATUS: LOADED | Already saved card for kanji '{kanji}' is ready. "
                        f"CARD_DATA: {json.dumps(card.model_dump(), ensure_ascii=False)}\n"
                        "The app will display the read card automatically. "
                        "NEXT STEP: Do not repeat the card fields in chat and do not call build_card or save_card on this turn."
                        "Use CARD_DATA only to answer follow-up questions about this saved card."
                    ),
                    tool_call_id=runtime.tool_call_id
                )
            ],
        }
    )


@tool(
    "lookup_kanji_facts",
    description="Fetch verified On'yomi, Kun'yomi, meanings, stroke count, grade, and real dictionary vocabulary words for a single kanji character NOT yet in the database. Use ONLY data from this tool."
)
def lookup_kanji_facts(kanji: str, runtime: ToolRuntime[None, KanjioState]) -> Command | str:
    kanji = kanji.strip()

    try:
        facts = lookup_kanji(kanji)
    except ValueError as e:
        return (
            f"STATUS: INVALID_INPUT | Error: {e}\n"
            "NEXT STEP: If the user sent a multi-kanji word, pick the target single kanji and retry, "
            "or ask the learner which single kanji they want to study."
        )
    except KanjiNotFoundError:
        return (
            f"STATUS: NOT_IN_DICTIONARY | Kanji: '{kanji}'\n"
            "NEXT STEP: Do NOT guess or make up readings. Ask the learner to double-check the character."
        )
    except DictionaryUnavailableError as e:
        return (
            f"STATUS: DICTIONARY_ERROR | Error: {e}\n"
            "NEXT STEP: Tell the learner the dictionary is temporarily unavailable and pause card creation."
        )

    facts_json = format_facts_for_agent(facts)

    return Command(
        update={
            "kanji_facts": facts.model_dump(), 
            "read_card": None,
            "drafted_this_turn": False,
            "messages": [
                ToolMessage(
                    content=(
                        f"STATUS: FACTS_LOADED | Kanji: '{kanji}'\n"
                        f"VERIFIED_DATA: {facts_json}\n"
                        "RULES: Use ONLY readings, meanings, and vocabulary from VERIFIED_DATA—never invent words.\n"
                        "NEXT STEP: Call `build_card` using these verified facts (or explain the kanji concisely if the user only asked a question)."
                    ),
                    tool_call_id=runtime.tool_call_id
                )
            ]
        }
    )


@tool(
    "build_card",
    description="Validate and stage a kanji flashcard draft for display in the app. Does NOT save to the database.",
)
def build_card(
    kanji: str,
    onyomi_picks: list[str],
    kunyomi_picks: list[str],
    conversation: list[DialogueTurn],
    mnemonic: str,
    runtime: ToolRuntime[None, KanjioState],
    note: str | None = None,
    overrides: CardOverrides | None = None,
) -> Command | str:
    kanji = kanji.strip()

    try:
        draft = CardDraft(
            kanji=kanji,
            onyomi_picks=onyomi_picks,
            kunyomi_picks=kunyomi_picks,
            conversation=conversation,
            mnemonic=mnemonic,
            note=note,
            overrides=overrides,
        )
    except ValidationError as e:
        return (
            f"STATUS: SCHEMA_ERROR | Draft format invalid: {e}\n"
            "NEXT STEP: Fix the invalid field(s) and call build_card again."
        )

    with closing(connect()) as conn:
        if card_exists(conn, kanji):
            return (
                f"STATUS: ALREADY_EXISTS | Card for '{kanji}' already exists in the deck.\n"
                f"NEXT STEP: Do NOT call build_card or save_card. Call read_card('{kanji}') if the learner wants to view it."
            )

    raw_facts = runtime.state.get("kanji_facts")
    if not raw_facts or raw_facts.get("kanji") != kanji:
        return (
            f"STATUS: MISSING_FACTS | Verified dictionary facts for '{kanji}' are not loaded in state.\n"
            f"NEXT STEP: Call lookup_kanji_facts('{kanji}') FIRST, then call build_card using only its verified data."
        )

    facts = KanjiFacts.model_validate(raw_facts)

    try:
        card = assemble_card(facts, draft)
    except InvalidDraftError as e:
        return (
            f"STATUS: INVALID_DRAFT | Validation failed: {e}\n"
            "NEXT STEP: Fix ONLY the rejected fields using the verified data from lookup_kanji_facts and call build_card again."
        )

    return Command(
        update={
            "pending_card": card.model_dump(),
            "drafted_this_turn": True,
            "read_card": None,
            "messages": [
                ToolMessage(
                    content=(
                        f"STATUS: DRAFT_STAGED | Draft card for '{card.kanji}' is built and displayed in the app.\n"
                        "NEXT STEP: Ask the learner concisely if they want to save this card or edit anything. "
                        "Do NOT repeat the card fields in chat and do NOT call save_card on this turn."
                    ),
                    tool_call_id=runtime.tool_call_id,
                )
            ],
        }
    )


@tool(
    "save_card",
    description="Save the staged pending flashcard to the database. Call ONLY on a later turn after the learner explicitly approves the draft."
)
def save_card(kanji: str, runtime: ToolRuntime[None, KanjioState]) -> Command | str:
    kanji = kanji.strip()

    if runtime.state.get("drafted_this_turn"):
        return (
            f"STATUS: BLOCKED_SAME_TURN | Draft for '{kanji}' was just created on this turn.\n"
            "NEXT STEP: Stop calling tools now. Ask the learner to review the displayed draft and confirm before saving."
        )

    pending = runtime.state.get("pending_card")
    if not pending:
        return (
            f"STATUS: NO_PENDING_DRAFT | No staged draft found to save.\n"
            f"NEXT STEP: Check if '{kanji}' is already saved with find_kanji('{kanji}'), or build a draft first."
        )

    card = Card.model_validate(pending)
    if card.kanji != kanji:
        return (
            f"STATUS: KANJI_MISMATCH | Pending draft is for '{card.kanji}', not '{kanji}'.\n"
            f"NEXT STEP: Ask the learner if they meant to save '{card.kanji}', or start a new lookup for '{kanji}'."
        )

    try:
        with closing(connect()) as conn:
            add_card(conn, card)
    except DuplicateCardError:
        return Command(
            update={
                "pending_card": None,
                "kanji_facts": None,
                "messages": [
                    ToolMessage(
                        content=(
                            f"STATUS: ALREADY_EXISTS | Card for '{card.kanji}' is already in the deck. Nothing new was saved.\n"
                            "NEXT STEP: Let the learner know it was already saved and ask what kanji they want to study next."
                        ),
                        tool_call_id=runtime.tool_call_id
                    )
                ]
            }
        )

    return Command(
        update={
            "pending_card": None,
            "kanji_facts": None,
            "messages": [
                ToolMessage(
                    content=(
                        f"STATUS: SAVED | Card for '{card.kanji}' is now saved to the deck.\n"
                        "NEXT STEP: Briefly confirm it's saved and ask what they would like to study or review next."
                    ),
                    tool_call_id=runtime.tool_call_id
                )
            ]
        }
    )


@tool(
    "discard_card",
    description=(
        "Discard the staged pending flashcard without saving it. "
        "Call ONLY when the learner asks to cancel, skip, or throw away the draft "
        "(NOT when they ask to edit or revise the draft)."
    ),
)
def discard_card(kanji: str, runtime: ToolRuntime[None, KanjioState]) -> Command | str:
    pending = runtime.state.get("pending_card")
    if not pending:
        return (
            "STATUS: NO_PENDING_DRAFT | There is no staged card draft to discard.\n"
            "NEXT STEP: Let the learner know nothing was staged and ask what kanji they want to study next."
        )

    staged_kanji = pending.get("kanji", kanji.strip())

    return Command(
        update={
            "pending_card": None,
            "kanji_facts": None,
            "drafted_this_turn": False,
            "messages": [
                ToolMessage(
                    content=(
                        f"STATUS: DISCARDED | Discarded the pending draft for '{staged_kanji}'. Nothing was saved.\n"
                        "NEXT STEP: Briefly confirm the draft was discarded and ask what kanji they want to look up next."
                    ),
                    tool_call_id=runtime.tool_call_id
                )
            ]
        }
    )


TOOLS = [
    find_kanji,
    read_card,
    lookup_kanji_facts,
    build_card,
    save_card,
    discard_card
]