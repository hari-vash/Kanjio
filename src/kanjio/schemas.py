from typing import Literal, NotRequired, Any
from pydantic import BaseModel, Field, model_validator
from langchain.agents import AgentState

class ExampleWord(BaseModel):
    """A verified example word that uses the kanji."""

    word: str = Field(description="The word as written, e.g. 木曜.")
    reading: str = Field(description="Its reading in kana, e.g. もくよう.")
    meaning: str = Field(description="English meaning, e.g. Thursday.")


class DialogueTurn(BaseModel):
    """One line of the two-line example conversation."""

    speaker: Literal["A", "B"] = Field(description="Who is speaking: A or B.")
    japanese: str = Field(
        description="The line in Japanese, with bracket furigana right after "
        "each kanji word and no spaces, e.g. 今日[きょう]は."
    )
    english: str = Field(description="Natural English translation of the line.")


class Card(BaseModel):
    """A finished flashcard: the content only.

    The database id and creation time are table columns, not part of the card.
    """

    kanji: str = Field(
        min_length=1,
        max_length=1,
        description="One kanji character. The front of the card.",
    )
    meanings: list[str] = Field(
        min_length=1,
        description="English meanings. At least one. Filled by code from kanjiapi.dev.",
    )
    onyomi: list[str] = Field(
        description="On'yomi readings. May be empty. Filled by code from kanjiapi.dev."
    )
    kunyomi: list[str] = Field(
        description="Kun'yomi readings. May be empty. Filled by code from kanjiapi.dev."
    )
    stroke_count: int | None = Field(
        default=None, description="Number of strokes. Filled by code from kanjiapi.dev."
    )
    grade: int | None = Field(
        default=None,
        description="School grade the kanji is taught in. Filled by code from kanjiapi.dev.",
    )
    jlpt: int | None = Field(
        default=None,
        description="JLPT level, in the numbering used by kanjiapi.dev. "
        "Filled by code from kanjiapi.dev.",
    )
    onyomi_words: list[ExampleWord] = Field(
        default_factory=list,
        description="1-3 verified on'yomi example words, chosen by the agent from "
        "the dictionary's word list. Empty only if no such words exist.",
    )
    kunyomi_words: list[ExampleWord] = Field(
        default_factory=list,
        description="1-3 verified kun'yomi example words, chosen by the agent from "
        "the dictionary's word list. Empty only if no such words exist.",
    )
    conversation: list[DialogueTurn] = Field(
        min_length=2,
        max_length=2,
        description="Exactly 2 turns: speaker A, then speaker B. Written by the agent "
        "using the card's own kanji and example words.",
    )
    mnemonic: str = Field(
        default="",
        description="A short memory aid (1-2 sentences) written by the agent "
        "from the card's own facts.",
    )
    note: str | None = Field(
        default=None,
        description="Where the learner met the kanji, e.g. 'Yotsuba vol. 3'. "
        "Only what the learner said. Empty if they said nothing. Never invented.",
    )

    @model_validator(mode="after")
    def check_conversation(self):
        if [turn.speaker for turn in self.conversation] != ["A", "B"]:
            raise ValueError("conversation must be speaker A, then speaker B")
        if not any(self.kanji in turn.japanese for turn in self.conversation):
            raise ValueError("conversation must use the card's kanji")
        return self


class KanjiFacts(BaseModel):
    """What the dictionary knows about one kanji, cleaned up."""
    kanji: str = Field(min_length=1, max_length=1, description="The kanji itself, one character.")
    meanings: list[str] = Field(description="English meanings. Can be empty for rare kanji.")
    onyomi: list[str] = Field(description="On'yomi readings. May be empty.")
    kunyomi: list[str] = Field(description="Kun'yomi readings. May be empty.")
    stroke_count: int | None = Field(default=None, description="Number of strokes.")
    grade: int | None = Field(default=None, description="School grade. 8 means the remaining high-school grades.")
    jlpt: int | None = Field(default=None, description="JLPT level from 1 to 5, where 5 is the easiest (N5). Community-made lists, not official.")
    onyomi_words: list[ExampleWord] = Field(default_factory=list, description="Words that look like on'yomi readings of this kanji. Best first.")
    kunyomi_words: list[ExampleWord] = Field(default_factory=list, description="Words that look like kun'yomi readings. Best first.")
    other_words: list[ExampleWord] = Field(default_factory=list, description="Words the rule could not classify. Never offered as examples.")


class CardOverrides(BaseModel):
    meanings: list[str] | None = Field(
        default=None,
        description="Override English meanings ONLY if learner explicitly asked; otherwise null.",
    )
    onyomi: list[str] | None = Field(
        default=None,
        description="Override On'yomi readings ONLY if learner explicitly asked; otherwise null.",
    )
    kunyomi: list[str] | None = Field(
        default=None,
        description="Override Kun'yomi readings ONLY if learner explicitly asked; otherwise null.",
    )
    stroke_count: int | None = Field(
        default=None,
        description="Override stroke count ONLY if learner explicitly asked; otherwise null.",
    )
    grade: int | None = Field(
        default=None,
        description="Override grade ONLY if learner explicitly asked; otherwise null.",
    )
    jlpt: int | None = Field(
        default=None,
        description="Override JLPT level ONLY if learner explicitly asked; otherwise null.",
    )


class CardDraft(BaseModel):
    """Fields generated by the LLM for build_card."""

    kanji: str = Field(min_length=1, max_length=1, description="Single kanji character.")
    onyomi_picks: list[str] = Field(
        default_factory=list,
        description="1 to 3 plain words (no furigana) copied strictly from VERIFIED_DATA onyomi_words. [] if none.",
    )
    kunyomi_picks: list[str] = Field(
        default_factory=list,
        description="1 to 3 plain words (no furigana) copied strictly from VERIFIED_DATA kunyomi_words. [] if none.",
    )
    conversation: list[DialogueTurn] = Field(
        min_length=2,
        max_length=2,
        description="Exactly 2 turns: speaker A, then speaker B, using this kanji with bracket furigana e.g. 食[た]べる.",
    )
    mnemonic: str = Field(
        description="Short memory aid (1-2 sentences) grounded in the kanji's meanings and components."
    )
    note: str | None = Field(
        default=None,
        description="Context note ONLY if the learner mentioned where they saw the kanji; otherwise null.",
    )
    overrides: CardOverrides | None = Field(
        default=None,
        description="Leave null unless the learner explicitly asked to override dictionary facts.",
    )


class KanjioState(AgentState):
    kanji_facts: NotRequired[dict[str, Any] | None]
    pending_card: NotRequired[dict[str, Any] | None]
    drafted_this_turn: NotRequired[bool]
    read_card: NotRequired[dict[str, Any] | None]