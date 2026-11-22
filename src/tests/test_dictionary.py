import pytest
from kanjio.dictionary import to_hiragana, kun_stems, classify_word, parse_facts


def test_to_hiragana():
    result = to_hiragana("ボク")
    assert result == "ぼく"


def test_kun_stems():
    result = kun_stems(["き", "こ-", "つと.める"])
    assert result == ["き", "こ", "つと"]


@pytest.mark.parametrize(
    "written, reading, expected",
    [
        ("木曜", "もくよう", "on"),
        ("木星", "もくせい", "on"),
        ("大木", "たいぼく", "on"),
        ("庭木", "にわき", "kun"),
        ("木々", "きぎ", "kun"),
        ("木琴", "もっきん", "unknown"),
    ],
)
def test_classify_word(written, reading, expected):
    result = classify_word(written, reading, "木", ["ボク", "モク"], ["き", "こ-"])
    assert result == expected


def test_field_maps_correctly(kanji_json,words_json):
    facts = parse_facts(kanji_json,words_json)

    assert facts.kanji == "木"
    assert facts.meanings == ["tree", "wood"]
    assert facts.onyomi == ["ボク", "モク"]
    assert facts.kunyomi == ["き", "こ-"]
    assert facts.stroke_count == 4
    assert facts.grade == 1
    assert facts.jlpt == 5


def test_words_land_in_right_buckets(kanji_json,words_json):
    facts = parse_facts(kanji_json,words_json)

    assert [w.word for w in facts.onyomi_words] == ["木曜", "木星", "大木", "木通"]
    assert [w.word for w in facts.kunyomi_words] == ["庭木", "木々"]
    assert [w.word for w in facts.other_words] == ["木工", "木琴"]
    assert facts.kunyomi_words[1].meaning == "(many) trees, every tree"


def test_common_words_come_before_uncommon(kanji_json,words_json):
    facts = parse_facts(kanji_json,words_json)

    assert [w.word for w in facts.other_words] == ["木工", "木琴"]
    assert facts.onyomi_words[-1].word == "木通"


def test_skips_duplicates_meaningless_and_wrong_kanji(kanji_json):
    words = [
        # Valid entry (should be kept)
        {
            "variants": [{"written": "木曜", "pronounced": "もくよう", "priorities": ["ichi1"]}],
            "meanings": [{"glosses": ["Thursday"]}],
        },
        # Duplicate of 木曜 (should be skipped)
        {
            "variants": [{"written": "木曜", "pronounced": "もくよう", "priorities": []}],
            "meanings": [{"glosses": ["Thursday again"]}],
        },
        # No meanings at all (should be skipped)
        {
            "variants": [{"written": "木陰", "pronounced": "こかげ", "priorities": []}],
            "meanings": [],
        },
        # Meaning with empty glosses (should be skipped)
        {
            "variants": [{"written": "木霊", "pronounced": "こだま", "priorities": []}],
            "meanings": [{"glosses": []}],
        },
        # Does not contain 木 (should be skipped)
        {
            "variants": [{"written": "火山", "pronounced": "かざん", "priorities": ["ichi1"]}],
            "meanings": [{"glosses": ["volcano"]}],
        },
    ]

    facts = parse_facts(kanji_json, words)

    assert [w.word for w in facts.onyomi_words] == ["木曜"]
    assert facts.kunyomi_words == []
    assert facts.other_words == []


def test_empty_word_list_gives_empty_buckets(kanji_json):
    facts = parse_facts(kanji_json,[])
    
    assert facts.kanji == "木"
    assert facts.onyomi_words == []
    assert facts.kunyomi_words == []
    assert facts.other_words == []