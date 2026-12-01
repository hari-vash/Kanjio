from kanjio.schemas import KanjiFacts, ExampleWord
import httpx
from urllib.parse import quote


import sqlite3
from contextlib import closing
from datetime import datetime, timezone

from kanjio.paths import cached_db_path

from importlib.metadata import PackageNotFoundError, version

try:
    _VERSION = version("kanjio")
except PackageNotFoundError:
    _VERSION = "0.1.0"

API_BASE = "https://kanjiapi.dev/v1"
USER_AGENT = f"kanjio/{_VERSION} (+https://github.com/hari-vash/Kanjio)"
REQUEST_TIMEOUT = 10  # seconds


class KanjiNotFoundError(Exception):
    """The dictionary has no entry for this kanji."""


class DictionaryUnavailableError(Exception):
    """Could not get a usable answer (no network, timeout, server error, odd reply)."""


def to_hiragana(text: str) -> str:
    return "".join(chr(ord(c) - 0x60) if "ァ" <= c <= "ヶ" else c for c in text)


def kun_stems(kunyomi: list[str]) -> list[str]:
    stems = (r.strip("-").split(".")[0] for r in kunyomi)
    return [s for s in stems if s]


def classify_word(written, reading, kanji, onyomi, kunyomi) -> str:
    """'on', 'kun' or 'unknown'. A rule of thumb, not a fact."""
    on_hit = any(to_hiragana(r).strip("-") in reading for r in onyomi)
    if written.startswith(kanji):
        kun_hit = any(reading.startswith(s) for s in kun_stems(kunyomi))
    elif written.endswith(kanji):
        kun_hit = any(reading.endswith(s) for s in kun_stems(kunyomi))
    else:
        kun_hit = False
    if on_hit and not kun_hit:
        return "on"
    if kun_hit and not on_hit:
        return "kun"
    return "unknown"


def parse_facts(kanji_json: dict, words_json: list[dict]) -> KanjiFacts:
    kanji = kanji_json["kanji"]
    onyomi = kanji_json.get("on_readings", [])
    kunyomi = kanji_json.get("kun_readings", [])

    seen: set[str] = set()
    buckets: dict[str, list[tuple[bool, int, ExampleWord]]] = {
        "on": [],
        "kun": [],
        "unknown": [],
    }

    for entry in words_json:
        meanings = entry.get("meanings", [])
        if not meanings or not meanings[0].get("glosses"):
            continue

        gloss = ", ".join(meanings[0]["glosses"][:2])

        for variant in entry.get("variants", []):
            written = variant.get("written", "")
            reading = variant.get("pronounced", "")

            if kanji not in written or written in seen:
                continue

            seen.add(written)
            is_common = bool(variant.get("priorities"))
            word = ExampleWord(word=written, reading=reading, meaning=gloss)
            kind = classify_word(written, reading, kanji, onyomi, kunyomi)
            buckets[kind].append((is_common, len(written), word))

    def rank(items: list[tuple[bool, int, ExampleWord]]) -> list[ExampleWord]:
        items.sort(key=lambda item: (not item[0], item[1]))
        return [word for _, _, word in items]

    return KanjiFacts(
        kanji=kanji,
        meanings=kanji_json.get("meanings", []),
        onyomi=onyomi,
        kunyomi=kunyomi,
        stroke_count=kanji_json.get("stroke_count"),
        grade=kanji_json.get("grade"),
        jlpt=kanji_json.get("jlpt"),
        onyomi_words=rank(buckets["on"]),
        kunyomi_words=rank(buckets["kun"]),
        other_words=rank(buckets["unknown"]),
    )


def _get_json(client: httpx.Client, path: str):
    """GET one page. Returns the parsed JSON, or None if the page does not exist (404)."""
    try:
        resp = client.get(f"{API_BASE}{path}")
    except httpx.HTTPError as e:          # no network, timeout, ...
        raise DictionaryUnavailableError(str(e)) from e
    if resp.status_code == 404:
        return None
    if resp.status_code >= 400:
        raise DictionaryUnavailableError(f"the dictionary answered {resp.status_code}")
    try:
        return resp.json()
    except ValueError as e:
        raise DictionaryUnavailableError("the dictionary sent an unreadable reply") from e


def _fetch_facts(kanji: str, client: httpx.Client) -> KanjiFacts:
    encoded = quote(kanji)                # makes the character safe to put in a web address
    kanji_json = _get_json(client, f"/kanji/{encoded}")
    if kanji_json is None:
        raise KanjiNotFoundError(kanji)
    words_json = _get_json(client, f"/words/{encoded}")
    if words_json is None:                # some rare characters have no word list at all
        words_json = []
    try:
        return parse_facts(kanji_json, words_json)
    except (KeyError, TypeError, ValueError) as e:     # the reply had an unexpected shape
        raise DictionaryUnavailableError("the dictionary reply looked different than expected") from e


CACHE_SCHEMA = """
CREATE TABLE IF NOT EXISTS facts (
    kanji      TEXT PRIMARY KEY,
    data       TEXT NOT NULL,     -- the KanjiFacts as JSON
    fetched_at TEXT NOT NULL      -- UTC, ISO format
);
"""


def _open_cache() -> sqlite3.Connection:
    conn = sqlite3.connect(cached_db_path())
    conn.execute(CACHE_SCHEMA)
    return conn


def _cache_get(conn: sqlite3.Connection, kanji: str) -> KanjiFacts | None:
    row = conn.execute("SELECT data FROM facts WHERE kanji = ?", (kanji,)).fetchone()
    if row is None:
        return None
    try:
        return KanjiFacts.model_validate_json(row[0])
    except ValueError:
        return None


def _cache_put(conn: sqlite3.Connection, facts: KanjiFacts) -> None:
    with conn:
        conn.execute(
            "INSERT OR REPLACE INTO facts (kanji, data, fetched_at) VALUES (?, ?, ?)",
            (facts.kanji, facts.model_dump_json(), datetime.now(timezone.utc).isoformat()),
        )


def lookup_kanji(kanji: str, client: httpx.Client | None = None) -> KanjiFacts:
    """Facts about one kanji. Asks the web the first time, then answers from the cache."""
    kanji = kanji.strip()
    if len(kanji) != 1:
        raise ValueError("lookup_kanji takes exactly one character")

    with closing(_open_cache()) as conn:
        cached = _cache_get(conn, kanji)
        if cached is not None:
            return cached

        own_client = client is None
        if client is None:
            client = httpx.Client(timeout=REQUEST_TIMEOUT, headers={"User-Agent": USER_AGENT})
        try:
            facts = _fetch_facts(kanji, client)
        finally:
            if own_client:
                client.close()

        _cache_put(conn, facts)
        return facts