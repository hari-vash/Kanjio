import json
from pathlib import Path

import httpx
import pytest

from kanjio.dictionary import (
    DictionaryUnavailableError,
    KanjiNotFoundError,
    _fetch_facts,
    lookup_kanji
)

import sqlite3
from kanjio.paths import cached_db_path

FIXTURES = Path(__file__).parent / "fixtures"


def load_fixture(name):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def make_client(handler):
    return httpx.Client(transport=httpx.MockTransport(handler))


def ok_handler(calls):
    """A fake dictionary that answers with your saved 木 data and counts requests."""
    kanji_json = load_fixture("kanji_木.json")
    words_json = load_fixture("words_木_small.json")

    def handler(request):
        calls.append(request.url.path)
        if request.url.path.startswith("/v1/kanji/"):
            return httpx.Response(200, json=kanji_json)
        return httpx.Response(200, json=words_json)

    return handler


def test_fetch_builds_facts_with_two_requests():
    calls = []
    facts = _fetch_facts("木", make_client(ok_handler(calls)))
    assert facts.kanji == "木"
    assert len(calls) == 2            # one for the kanji, one for its words


def test_unknown_kanji_raises_not_found():
    client = make_client(lambda request: httpx.Response(404))
    with pytest.raises(KanjiNotFoundError):
        _fetch_facts("木", client)


def test_server_error_raises_unavailable():
    client = make_client(lambda request: httpx.Response(500))
    with pytest.raises(DictionaryUnavailableError):
        _fetch_facts("木", client)


def test_timeout_raises_unavailable():
    def handler(request):
        raise httpx.ConnectTimeout("too slow")
    with pytest.raises(DictionaryUnavailableError):
        _fetch_facts("木", make_client(handler))


def test_unreadable_reply_raises_unavailable():
    client = make_client(lambda request: httpx.Response(200, text="<html>oops</html>"))
    with pytest.raises(DictionaryUnavailableError):
        _fetch_facts("木", client)


def test_unexpected_shape_raises_unavailable():
    client = make_client(lambda request: httpx.Response(200, json={}))
    with pytest.raises(DictionaryUnavailableError):
        _fetch_facts("木", client)


def test_missing_word_list_gives_empty_words():
    kanji_json = load_fixture("kanji_木.json")

    def handler(request):
        if request.url.path.startswith("/v1/kanji/"):
            return httpx.Response(200, json=kanji_json)
        return httpx.Response(404)

    facts = _fetch_facts("木", make_client(handler))
    assert facts.onyomi_words == facts.kunyomi_words == facts.other_words == []


def test_word_list_failure_raises_unavailable():
    kanji_json = load_fixture("kanji_木.json")

    def handler(request):
        if request.url.path.startswith("/v1/kanji/"):
            return httpx.Response(200, json=kanji_json)
        return httpx.Response(500)

    with pytest.raises(DictionaryUnavailableError):
        _fetch_facts("木", make_client(handler))


def test_second_lookup_makes_no_requests():           # your original "done when"
    calls = []
    client = make_client(ok_handler(calls))
    lookup_kanji("木", client=client)
    assert len(calls) == 2
    lookup_kanji("木", client=client)
    assert len(calls) == 2                            # still 2: the cache answered


def test_cached_kanji_works_with_no_internet():
    lookup_kanji("木", client=make_client(ok_handler([])))

    def offline(request):
        raise httpx.ConnectError("no internet")

    facts = lookup_kanji("木", client=make_client(offline))
    assert facts.kanji == "木"


def test_not_found_is_not_cached():
    with pytest.raises(KanjiNotFoundError):
        lookup_kanji("木", client=make_client(lambda request: httpx.Response(404)))
    calls = []
    lookup_kanji("木", client=make_client(ok_handler(calls)))
    assert len(calls) == 2                            # it had to go to the web again


def test_server_error_is_not_cached():
    with pytest.raises(DictionaryUnavailableError):
        lookup_kanji("木", client=make_client(lambda request: httpx.Response(500)))
    calls = []
    lookup_kanji("木", client=make_client(ok_handler(calls)))
    assert len(calls) == 2


def test_half_a_result_is_not_cached():
    kanji_json = load_fixture("kanji_木.json")

    def words_fail(request):
        if request.url.path.startswith("/v1/kanji/"):
            return httpx.Response(200, json=kanji_json)
        return httpx.Response(500)

    with pytest.raises(DictionaryUnavailableError):
        lookup_kanji("木", client=make_client(words_fail))
    calls = []
    lookup_kanji("木", client=make_client(ok_handler(calls)))
    assert len(calls) == 2


def test_empty_word_list_is_cached_too():
    kanji_json = load_fixture("kanji_木.json")
    calls = []

    def no_words(request):
        calls.append(request.url.path)
        if request.url.path.startswith("/v1/kanji/"):
            return httpx.Response(200, json=kanji_json)
        return httpx.Response(404)

    client = make_client(no_words)
    lookup_kanji("木", client=client)
    lookup_kanji("木", client=client)
    assert len(calls) == 2


def test_whitespace_is_trimmed():
    assert lookup_kanji(" 木 ", client=make_client(ok_handler([]))).kanji == "木"


@pytest.mark.parametrize("bad", ["", "木林", "木 林"])
def test_not_exactly_one_character_is_rejected(bad):
    with pytest.raises(ValueError):
        lookup_kanji(bad, client=make_client(ok_handler([])))


def test_corrupt_cache_entry_is_fetched_again():
    calls = []
    client = make_client(ok_handler(calls))
    lookup_kanji("木", client=client)
    conn = sqlite3.connect(cached_db_path())
    conn.execute("UPDATE facts SET data = ? WHERE kanji = ?", ('{"broken": true}', "木"))
    conn.commit()
    conn.close()
    lookup_kanji("木", client=client)
    assert len(calls) == 4                            # 2 for the first fetch, 2 for the re-fetch