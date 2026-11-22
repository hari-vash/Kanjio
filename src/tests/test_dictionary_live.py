import pytest
from kanjio.dictionary import lookup_kanji


@pytest.mark.live
def test_real_api_returns_sensible_facts():
    facts = lookup_kanji("木")
    assert facts.kanji == "木"
    assert "tree" in facts.meanings
    assert facts.onyomi and facts.kunyomi
    assert facts.onyomi_words or facts.kunyomi_words