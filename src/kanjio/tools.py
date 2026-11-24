import json
from contextlib import closing

from langchain.tools import tool

from kanjio.dictionary import KanjiNotFoundError, DictionaryUnavailableError, lookup_kanji
from kanjio.schemas import Card, KanjiFacts
from kanjio.storage import add_card, card_exists, connect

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


@tool(
    "save_card",
    description="Create and push a formatted Kanji flashcard to database. Call this once you have drafted all fields from lookup_kanji_facts."
)
def save_card(card: Card) -> str:
    with closing(connect()) as conn:
        add_card(conn, card)
        return "Flashcard was successfully saved in Database."


TOOLS = [
    find_kanji,
    lookup_kanji_facts,
    save_card,
]