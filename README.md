# Kanjio

**A kanji tutor that lives in your terminal, remembers your sessions, and never saves a flashcard you didn't approve.**

[![CI](https://github.com/hari-vash/Kanjio/actions/workflows/ci.yml/badge.svg)](https://github.com/hari-vash/Kanjio/actions/workflows/ci.yml)
[![PyPI version](https://img.shields.io/pypi/v/kanjio)](https://pypi.org/project/kanjio/)
[![License](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](https://github.com/hari-vash/Kanjio/blob/main/LICENSE)

> **Status:** v0.1.0, alpha. The core loop works end to end (ask about a kanji, get a verified flashcard draft, reshape it in plain language, save it). Spaced-repetition review is not in yet. See [What's in v0.1.0](#whats-in-v010-and-what-isnt).

![Kanjio terminal demo](https://raw.githubusercontent.com/hari-vash/Kanjio/main/assets/demo.gif)

---

## Contents

- [What is Kanjio?](#what-is-kanjio)
- [Who is it for?](#who-is-it-for)
- [A day with Kanjio](#a-day-with-kanjio)
- [What's in v0.1.0 (and what isn't)](#whats-in-v010-and-what-isnt)
- [Install](#install)
- [First run](#first-run)
- [Using Kanjio](#using-kanjio)
- [Configuration](#configuration)
- [Your data and privacy](#your-data-and-privacy)
- [How it works](#how-it-works)
- [The flashcard](#the-flashcard)
- [Agent reference](#agent-reference)
- [Dictionary layer](#dictionary-layer)
- [Storage layer](#storage-layer)
- [Development](#development)
- [Design decisions](#design-decisions)
- [Known limitations](#known-limitations)
- [Roadmap](#roadmap)
- [Credits](#credits)
- [License](#license)

---

## What is Kanjio?

Kanjio is an open-source terminal app for people who learn Japanese and are comfortable with a command line. You bring your own Google AI key. Everything else runs on your own machine.

You open it, chat with a tutor, and learn kanji the way you actually meet them: in a manga, a song, a menu, a sentence you got wrong. The tutor looks the kanji up in a real dictionary, explains it, answers your follow-up questions, and proposes a flashcard. You can reshape that card in plain language ("make the mnemonic shorter", "change the meaning to just *myself*"). It only goes into your deck after you approve it.

Later versions add a `/learn` mode: spaced-repetition review where the tutor quizzes you, grades your answers, and brings back the kanji you keep forgetting.

## Who is it for?

Programmers, tinkerers and terminal people who are learning Japanese. If you like tools such as opencode or Claude Code, the feel will be familiar: sessions, slash commands, no accounts. It is **not** a phone app.

## A day with Kanjio

You are reading Yotsuba and hit a kanji you don't know.

1. You run `kanjio`. Your last session opens (or `kanjio --new` for a fresh one).
2. You tell the tutor: *"What does 待 mean? I saw it in Yotsuba vol. 3."*
3. The tutor checks your deck, fetches the dictionary facts, and a **draft card** appears on screen.
4. You ask follow-ups: *"How would I use it in a sentence?"* The draft stays pending while you talk.
5. You say *"make the mnemonic shorter"*. The card updates.
6. You say *"looks good"*. The card is saved to your deck.

If you say *"skip it"*, the draft is thrown away and nothing is saved. Sessions don't end: close the app and `kanjio` picks up where you left off.

## What's in v0.1.0 (and what isn't)

**In v0.1.0**

- [x] Chat with a kanji tutor in the terminal (Gemini API, bring your own key)
- [x] Verified dictionary facts from [kanjiapi.dev](https://kanjiapi.dev), cached locally
- [x] Draft flashcards: readings, meanings, stats, example words, a 2-line conversation, a mnemonic, and a note
- [x] Edit a draft in plain language, including dictionary fields when you explicitly ask
- [x] Save only on your approval, in a later message
- [x] Local SQLite deck, one card per kanji
- [x] Sessions that survive restarts (`/sessions`, `/resume`, `/new`)
- [x] First-run setup that asks for your API key
- [x] Automatic fallback model if the main one is unavailable

**Not in v0.1.0** (planned)

- `/learn` mode and spaced repetition (FSRS)
- Learner notes: the tutor remembering which kanji trouble you
- Editing or deleting saved cards
- Naming sessions
- Summarizing very long sessions
- `/models` and providers other than Google
- Anki export
- Themes and standalone binaries

## Install

You need **Python 3.12 or newer** and a free **Google AI Studio API key** (see [First run](#first-run)).

### Option 1: from PyPI (recommended)

With [uv](https://docs.astral.sh/uv/):

```bash
uv tool install kanjio
```

Or with pipx:

```bash
pipx install kanjio
```
Check it worked:

```bash
kanjio --version
```

### Option 2: from the GitHub release

Download the `.whl` file from the [latest release](https://github.com/hari-vash/Kanjio/releases/latest), then install it as a tool.

With [uv](https://docs.astral.sh/uv/):

```bash
uv tool install ./kanjio-0.1.0-py3-none-any.whl
```

Or with pipx:

```bash
pipx install ./kanjio-0.1.0-py3-none-any.whl
```

You can also point at the release URL directly:

```bash
uv tool install https://github.com/hari-vash/Kanjio/releases/download/v0.1.0/kanjio-0.1.0-py3-none-any.whl
```

Check it worked:

```bash
kanjio --version
```

### Option 3: from source

```bash
git clone https://github.com/hari-vash/Kanjio.git
cd Kanjio
uv sync
uv run kanjio
```

### Platforms

Kanjio is pure Python and is tested on Linux, macOS and Windows (see the CI badge). Use a terminal that can show Japanese text and can type it (WSL with a modern terminal works well).

## First run

Run:

```bash
kanjio
```

If no API key is found, Kanjio shows a short setup screen and asks you to paste one.

**Getting a key:**

1. Go to <https://aistudio.google.com/apikey> and sign in with a Google account.
2. Create an API key and copy it.
3. Paste it into the Kanjio prompt. The input is hidden.

Kanjio saves the key in `config.json` inside its data folder (see [Your data and privacy](#your-data-and-privacy)) and never asks again. You can also skip the prompt by putting the key in your environment or in a `.env` file (see [Configuration](#configuration)).

## Using Kanjio

### Talking to the tutor

Just type. Examples:

| You say | What happens |
| --- | --- |
| `What does 私 mean?` | Checks your deck, looks the kanji up, shows a draft card |
| `Is 木 in my deck?` | Checks only. Answers yes or no, no card is built |
| `Show me my card for 木` | Displays the saved card |
| `Make the mnemonic shorter` | Rebuilds the pending draft with only that change |
| `Change the meaning to just "myself"` | Overrides that dictionary field on the draft |
| `How would I say "private school"?` | Answers in chat. The draft stays pending |
| `Looks good` / `save it` | Saves the pending draft (must be a later message than the draft) |
| `Skip it` / `cancel` | Discards the pending draft |

The tutor handles **one kanji at a time**. If you send a word with several kanji, it asks which one to start with. If you switch to a different kanji while a draft is pending, the old draft is discarded first.

### Slash commands

| Command | What it does |
| --- | --- |
| `/new` | Start a fresh session |
| `/sessions` | List your 10 most recent sessions (ID, message count, first message) |
| `/resume <id>` | Switch to a saved session by full ID or unique prefix |
| `/card` | Show the unsaved draft in the current session, if any |
| `/help` | Show the command list |
| `/quit`, `/exit` | Leave (so do `quit`, `exit`, Ctrl+D and Ctrl+C at the prompt) |

Slash commands autocomplete as you type, and your prompt history is kept between runs.

### Command-line options

| Command | What it does |
| --- | --- |
| `kanjio` | Open the last active session |
| `kanjio --new` | Open a fresh session |
| `kanjio --resume <prefix>` | Open a saved session by ID or unique prefix |
| `kanjio --version` | Print the version |
| `kanjio config` | Show where your key comes from, which models are used, and where your files are |
| `kanjio config --set-key` | Save or replace your API key |
| `kanjio config --clear-key` | Remove the saved key from `config.json` |

## Configuration

### API key

Kanjio looks for `GOOGLE_API_KEY` in this order:

1. The **environment variable** `GOOGLE_API_KEY`
2. A **`.env` file** in the folder you run `kanjio` from (see `.env.example`)
3. The **`config.json`** in Kanjio's data folder (written by the first-run setup or `kanjio config --set-key`)

If the key is set in the environment, it wins over `config.json`. `kanjio config` shows which one is active.

### Models

By default Kanjio uses:

| Role | Model |
| --- | --- |
| Primary | `gemma-4-26b-a4b-it` |
| Fallback | `gemini-3.5-flash-lite` |

If the primary model fails, Kanjio retries once and then falls back automatically. To use different models, add them to `config.json`:

```json
{
  "primary_model": "your-primary-model-name",
  "fallback_model": "your-fallback-model-name"
}
```

Any model name your key can use with the Google Gen AI API should work. Leave a field out to keep the default. A `/models` command is planned.

### Changing where files are stored

Set `KANJIO_HOME` to use a different folder (see [Where files live](#where-files-live)):

```bash
KANJIO_HOME=/tmp/kanjio-try kanjio
```

## Your data and privacy

There is no Kanjio server and no account. Everything lives on your computer.

**What leaves your machine**

- Your messages, the dictionary facts, and card drafts are sent to **Google's Gemini API** using your key, so the model can reply. Check Google's terms for how your API tier handles that data.
- Kanji lookups go to **kanjiapi.dev** (only the kanji character is sent).

Nothing is sent to the author of Kanjio.

**Your API key**

The key is stored in plain text in `config.json`. On Linux and macOS the file is created readable only by you (`0600`). On Windows that permission is not set, so keep your user account protected. If you would rather not store it at all, use the environment variable and run `kanjio config --clear-key`.

### Where files live

| System | Default folder |
| --- | --- |
| Linux (and WSL) | `~/.local/share/kanjio` (or `$XDG_DATA_HOME/kanjio`) |
| macOS | `~/Library/Application Support/kanjio` |
| Windows | `C:\Users\<you>\AppData\Local\kanjio` |

The folder is created the first time it is needed. `kanjio config` prints the exact path on your machine.

| File | What it holds | Safe to delete? |
| --- | --- | --- |
| `kanjio.db` | Your flashcard deck | **No.** This is your data. Back it up |
| `checkpoints.db` | Every session's conversation and any pending draft | Deleting it erases all session history (not your cards) |
| `dictionary_cache.db` | Cached dictionary lookups | Yes. It is re-downloaded as needed |
| `config.json` | API key and optional model names | Yes, you will be asked for the key again |
| `session.txt` | The ID of your active session | Yes |
| `history.txt` | Your prompt history | Yes |

**Back up:** copy the whole folder. **Start over:** delete the folder, or just `kanjio.db` to reset the deck only. Deleting `kanjio.db` permanently removes every saved card.

## How it works

Four pieces, each with one job:

| Piece | Job |
| --- | --- |
| **The tutor (agent)** | Chats, explains, answers questions, drafts cards |
| **The dictionary** | Supplies the facts: readings, meanings, stroke count, JLPT level, real example words. The tutor never makes these up |
| **The app (guards + storage)** | Checks every draft against the dictionary and decides what is saved |
| **The scheduler** *(planned, v0.2)* | Decides when a card is due, using spaced-repetition math, not the AI |

Design rule: **the AI teaches, the dictionary supplies the facts, the app decides what is saved.**

```
you -> terminal (cli.py) -> tutor (agent.py) -> tools (tools.py) -> dictionary.py -> kanjiapi.dev
                                 |                    |                                   |
                                 |                    +--> card_builder.py (checks)       +--> dictionary_cache.db
                                 |                    +--> storage.py -> kanjio.db
                                 +--> checkpoints.db (session memory)
```

### What happens when you ask about a kanji

1. `find_kanji`: is it already in the deck? If yes, stop and tell the learner. No duplicates.
2. `lookup_kanji_facts`: fetch verified facts (cached after the first time) and keep them in the session state.
3. `build_card`: the tutor sends only what *it* is allowed to write (word picks, a 2-line conversation, a mnemonic, an optional note). The app combines that with the verified facts into a card, checks the rules, and stages it as a **pending draft**. Nothing is saved.
4. The app shows the draft on screen. The tutor asks one short question: save or change something?
5. On a later message, if you approve, `save_card` writes it to the deck. If you cancel, `discard_card` drops it.

### Keeping the tutor on a leash

Language models can be sloppy, so the rules that matter are enforced in code, not just requested in the prompt:

- **Every tool reply starts with a `STATUS` and a `NEXT STEP`.** The tool tells the model what just happened and what it may do next, which keeps a smaller model on track.
- **Turn guard (`TurnGuardMiddleware` in `middleware.py`).**
  - `save_card` is blocked if a draft was created or changed in the same turn. You always get a message in between to look at the card.
  - `save_card` and `discard_card` are hidden from the model entirely unless a pending draft exists and it was not created this turn.
  - At the start of each turn the "drafted this turn" and "read card" flags are reset.
- **Card checks (`card_builder.py`).** Word picks must come from the dictionary's lists, with no invented or repeated words. Bad drafts are rejected with the list of valid choices so the tutor can fix them.
- **Same-kanji check.** `save_card` only saves the exact pending draft, and only if the kanji matches.

### Sessions

A session is one saved conversation, identified by a 12-character ID. Conversations are stored in `checkpoints.db`, so they survive restarts. The pending draft is part of the session: if you quit with a draft waiting, `/resume` or reopening the app tells you, and `/card` shows it.

## The flashcard

### How a card is built

A card is built in three stages, so facts never come from the AI's memory:

1. **Facts (code).** The app fetches the kanji from kanjiapi.dev and fills in meanings, readings, stroke count, grade and JLPT level itself. It also gets the dictionary's example words, already sorted into on'yomi and kun'yomi lists (see [Dictionary layer](#dictionary-layer)).
2. **Example words (agent, constrained).** The tutor *chooses* 1 to 3 words from each list. It only returns which words it picked. The app attaches each word's reading and meaning from the fetched data.
3. **Written content (agent, generated).** The tutor writes a two-line conversation and a mnemonic. It fills the note only if you told it where you met the kanji.

### Card fields

| Field | Type | Filled by | Description |
| --- | --- | --- | --- |
| `kanji` | str | You (the kanji you asked about) | Exactly one character. The front of the card. Unique in the deck |
| `meanings` | list[str] | Code (kanjiapi.dev) | English meanings. At least one |
| `onyomi` | list[str] | Code | On'yomi readings. May be empty |
| `kunyomi` | list[str] | Code | Kun'yomi readings. May be empty |
| `stroke_count` | int or null | Code | Number of strokes |
| `grade` | int or null | Code | School grade the kanji is taught in |
| `jlpt` | int or null | Code | JLPT level, 1 to 5, where 5 is the easiest (see [Known limitations](#known-limitations)) |
| `onyomi_words` | list[ExampleWord] | Agent picks, code fills in | 1 to 3 words from the dictionary's on'yomi list. Empty only if that list is empty |
| `kunyomi_words` | list[ExampleWord] | Agent picks, code fills in | 1 to 3 words from the dictionary's kun'yomi list. Empty only if that list is empty |
| `conversation` | list[DialogueTurn] | Agent | Exactly 2 turns: speaker A, then speaker B |
| `mnemonic` | str | Agent | A short memory aid (1 to 2 sentences). Not real etymology |
| `note` | str or null | Your words | Where you met the kanji, e.g. "Yotsuba vol. 3". Never invented |

The database id and the save time are table columns, not part of the card.

**`ExampleWord`**: `word` (e.g. 木曜), `reading` (もくよう), `meaning` (Thursday). Shown as `木曜[もくよう] - Thursday`.

**`DialogueTurn`**: `speaker` (`A` or `B`), `japanese` (the line, with bracket furigana), `english` (natural translation).

### Rules (checked by code)

- `kanji` is exactly one character.
- Example words must come from the dictionary's `onyomi_words` / `kunyomi_words`. Words the matching rule could not classify are never offered. A made-up or repeated word is rejected. If the dictionary list is empty, the picks must be empty.
- Picks are 1 to 3 per list.
- The conversation has exactly two turns (A, then B), and the target kanji appears in it at least once.
- Furigana format: reading in square brackets right after the word, no spaces, okurigana outside: `今日[きょう]`, `食[た]べる`.
- Missing stats are simply not shown.
- If a draft breaks a rule, the error goes back to the tutor so it can fix the draft. A broken card is never shown as final and never saved.

### Editing a draft

Ask for a change in plain language. The tutor rebuilds the complete draft and changes only what you asked.

Dictionary fields (meanings, readings, stroke count, grade, JLPT) are **not** changed by the tutor's own opinion. They change only if you explicitly ask, using `overrides`. If you doubt a dictionary fact, the tutor explains it but leaves the card alone unless you tell it to change it.

### Example card

```

╭─ DRAFT FLASHCARD ───────────────────────────────────────────────────────────────╮
│                                                                                 │
│  Kanji     木                                                                   | 
│  Meanings  tree, wood                                                           │
│  On'yomi   ボク, モク                                                            │
│  Kun'yomi  き, こ-                                                               │
│  Stats     4 strokes | Grade: 1 | JLPT: N5                                      │
│  ─────────────────────────────────────────────────────────────────────────────  │
│  On'yomi Examples                                                               │
│    • 木曜[もくよう] — Thursday                                                   │
│  Kun'yomi Examples                                                              │
│    • 木々[きぎ] — (many) trees, every tree                                       │
│  ─────────────────────────────────────────────────────────────────────────────  │
│  2-Turn Conversation                                                            │
│    A: 今日[きょう]は何曜日[なんようび]ですか。                                     │
│       (What day is it today?)                                                   │
│    B: 木曜日[もくようび]です。                                                    │
│       (It's Thursday.)                                                          │
│  ─────────────────────────────────────────────────────────────────────────────  │
│  Mnemonic  A picture of a tree with a trunk, branches, and roots sticking out.  │
│                                                                                 │
╰─────────────────────────────────────────────────────────────────────────────────╯
```

## Agent reference

Every tool the tutor can use. Each tool is a thin wrapper: the real work is done by plain functions (`dictionary.py`, `storage.py`, `card_builder.py`) that can be tested without an AI. All tools live in `src/kanjio/tools.py`.

The agent's memory of the current kanji is kept in `KanjioState` (`schemas.py`):

| State field | Meaning |
| --- | --- |
| `kanji_facts` | The verified dictionary facts for the kanji being worked on |
| `pending_card` | The staged draft waiting for your decision |
| `drafted_this_turn` | True if a draft was built during the current turn (blocks saving) |
| `read_card` | A saved card loaded for display this turn |

### `find_kanji`

**Purpose:** check whether a kanji is already in the deck, without showing the card.
**Input:** `kanji: str`
**Output:** `STATUS: EXISTS` or `STATUS: NOT_FOUND`, plus a `NEXT STEP`.
**Used when:** first, whenever a kanji comes up, or when you only ask if it is saved.
**Never:** writes to the database or changes the state.

### `read_card`

**Purpose:** load a saved card so the app can display it.
**Input:** `kanji: str`
**Output:** `STATUS: LOADED` with the card data (the app renders it, the tutor does not repeat it), or `STATUS: NOT_FOUND`.
**Used when:** you ask to see or review a saved card.
**Never:** changes the deck. It does not build or save anything.

### `lookup_kanji_facts`

**Purpose:** fetch verified readings, meanings, stats and real example words for one kanji.
**Input:** `kanji: str` (exactly one character)
**Output:** `STATUS: FACTS_LOADED` with the verified data (at most 10 on'yomi and 10 kun'yomi words are shown to the tutor), or one of `INVALID_INPUT`, `NOT_IN_DICTIONARY`, `DICTIONARY_ERROR`. On success the full facts are stored in the session state.
**Used when:** the kanji is not in the deck and you want to learn it or make a card.
**Never:** invents anything. On any error the tutor must say so and stop.
**Code:** wraps `lookup_kanji` in `dictionary.py`.

### `build_card`

**Purpose:** validate a draft and stage it as the pending card. It does **not** save.
**Input:** `kanji`, `onyomi_picks`, `kunyomi_picks`, `conversation`, `mnemonic`, optional `note`, optional `overrides`.
**Output:** `STATUS: DRAFT_STAGED`, or one of `SCHEMA_ERROR`, `ALREADY_EXISTS`, `MISSING_FACTS`, `INVALID_DRAFT` with what to fix. On success the draft is placed in `pending_card` and shown in the app.
**Used when:** after `lookup_kanji_facts`, and again for every edit you ask for (always with the complete draft).
**Never:** saves to the deck, or builds a card for a kanji whose facts are not loaded.
**Code:** wraps `build_card` in `card_builder.py`.

### `save_card`

**Purpose:** save the pending draft to the deck.
**Input:** `kanji: str`
**Output:** `STATUS: SAVED`, or `BLOCKED_SAME_TURN`, `NO_PENDING_DRAFT`, `KANJI_MISMATCH`, `ALREADY_EXISTS`. After saving, the pending draft and facts are cleared.
**Used when:** only after you clearly approve the draft **in a later message**.
**Never:** saves in the same turn as the draft, saves without a pending draft, or saves anything other than the exact draft you saw. Questions, silence, or a bare "ok" to an explanation do not count as approval.
**Code:** wraps `add_card` in `storage.py`. Protected by `TurnGuardMiddleware`.

### `discard_card`

**Purpose:** throw away the pending draft.
**Input:** `kanji: str`
**Output:** `STATUS: DISCARDED`, or `NO_PENDING_DRAFT`.
**Used when:** you cancel or skip the draft, or move to a different kanji while one is pending.
**Never:** used for edit requests (those go through `build_card`).

### The tutor's instructions

The system prompt (`src/kanjio/prompts.py`) is a numbered rule list plus worked examples. In short, it tells the tutor to:

- Always call `find_kanji` first, then `lookup_kanji_facts`, then `build_card`.
- Use only dictionary data for facts, choose word picks only from the verified lists, and never present the mnemonic as real etymology.
- After staging a draft, ask one short question and **not** repeat the card in chat (the app shows it).
- Treat only a clear "yes / save it / looks good" in a later message as approval.
- On an edit request, resend the complete draft and change only what was asked.
- Answer side questions in chat without disturbing the pending draft.
- If a tool reports an error, say so plainly and stop instead of guessing.

### Models and resilience

The agent is built with LangChain's `create_agent` on LangGraph, with a SQLite checkpointer for session memory. The primary model has 1 retry, the fallback has 2, and `ModelFallbackMiddleware` switches over when the primary fails. If the API is still unreachable, you see `API unavailable — session preserved, try again in a moment.` and nothing is lost.

## Dictionary layer

The dictionary layer answers one question: "what does the dictionary say about this kanji?" It lives in `src/kanjio/dictionary.py` and knows nothing about the AI or the terminal. The first time a kanji is asked for, it is fetched from [kanjiapi.dev](https://kanjiapi.dev). After that it comes from a cache on your computer with no web request.

### What a lookup returns

`lookup_kanji("木")` returns a `KanjiFacts` object (`schemas.py`):

| Field | Type | Where it comes from |
| --- | --- | --- |
| `kanji` | str | The kanji itself |
| `meanings` | list[str] | `meanings`. Can be empty for rare kanji |
| `onyomi` | list[str] | `on_readings` |
| `kunyomi` | list[str] | `kun_readings` |
| `stroke_count` | int or null | `stroke_count` |
| `grade` | int or null | `grade` (8 means the remaining high-school grades) |
| `jlpt` | int or null | `jlpt` |
| `onyomi_words` | list[ExampleWord] | Dictionary words that look like on'yomi readings. Best first |
| `kunyomi_words` | list[ExampleWord] | Dictionary words that look like kun'yomi readings. Best first |
| `other_words` | list[ExampleWord] | Words the rule could not classify. Never offered as examples |

The tutor never sees the raw website reply. Names are converted once, here, so quirks of the website don't spread through the code.

### How a lookup works

1. The kanji is trimmed and must be exactly one character.
2. If the cache has it, that is returned. No web request.
3. Otherwise two requests go out: the kanji (`/kanji/<kanji>`) and its words (`/words/<kanji>`), with a 10 second timeout and the header `User-Agent: kanjio/0.1.0 (+https://github.com/hari-vash/Kanjio)`.
4. The replies are turned into a `KanjiFacts`.
5. Only after everything worked is the result saved to the cache and returned.

### The cache

A separate SQLite file, so it can be thrown away without touching your deck.

| | |
| --- | --- |
| File | `dictionary_cache.db` in the data folder |
| Table `facts` | `kanji` (primary key), `data` (the `KanjiFacts` as JSON), `fetched_at` (UTC) |
| Expiry | None. Dictionary data hardly changes |

- **Failures are never cached.** A "not found", a server error or a half-finished lookup leaves nothing behind.
- **Old entries are safe.** An entry that no longer fits `KanjiFacts` is treated as missing and fetched again.
- To refresh everything, delete `dictionary_cache.db`.

### Errors

| Error | When | Meaning |
| --- | --- | --- |
| `KanjiNotFoundError` | The website has no entry (404) | The character is wrong. Retrying will not help |
| `DictionaryUnavailableError` | No network, timeout, server error, unreadable or unexpected reply | Try again later |
| `ValueError` | The input is not exactly one character | A mistake in the calling code |

### Words: classifying and sorting

The website gives one flat list of words and does **not** say which reading each word uses. So Kanjio guesses with a simple rule. The words are real; only the on'yomi/kun'yomi label is a rule of thumb.

**The rule** (`classify_word`):

- *On'yomi hit:* an on'yomi reading (katakana converted to hiragana) appears in the word's reading.
- *Kun'yomi hit:* if the kanji is at the **start** of the written word, the reading must **start** with a kun'yomi stem. If it is at the **end**, the reading must **end** with one. In the **middle**, no guess is made. A stem is a kun reading with `-` removed and everything from the `.` cut off (`つと.める` gives `つと`).
- Exactly one hit gives `on` or `kun`. Neither or both gives `unknown`.

**What gets skipped:** words with no meaning, words whose written form doesn't contain the kanji, and repeated written forms (the first wins).

**How lists are sorted:** common words first (the dictionary marks them with priority tags), then shortest first. Ties keep the dictionary's order. The meaning shown is the first two glosses of the word's first meaning.

**Where the rule gives up:** words whose sound changes, such as 若木 (わかぎ) or 木工 (もっこう), land in `other_words`. For 木, about a third of words do. That is on purpose: a word left out is better than a wrongly labelled one.

### Dictionary functions

| Function | Returns | Notes |
| --- | --- | --- |
| `lookup_kanji(kanji, client=None)` | `KanjiFacts` | The full flow above. `client` is only used by tests |
| `parse_facts(kanji_json, words_json)` | `KanjiFacts` | Pure function, no internet or files |
| `classify_word(written, reading, kanji, onyomi, kunyomi)` | `"on"`, `"kun"` or `"unknown"` | The rule above |
| `kun_stems(kunyomi)`, `to_hiragana(text)` | | Helpers for the rule |

## Storage layer

### The database

Cards live in one SQLite file, `kanjio.db`.

**Table `cards`**

| Column | Type | Description |
| --- | --- | --- |
| `id` | integer | Auto-numbered row id |
| `kanji` | text, unique | The kanji on the front. The database refuses a second card for the same kanji |
| `data` | text | The whole card as JSON |
| `created_at` | text | When it was saved, UTC (ISO 8601) |

Only `kanji` and `created_at` are real columns. Everything else lives inside `data`, so adding a card field does not need a table change.

**Schema version.** The file carries a version number (`PRAGMA user_version`, currently `1`). If Kanjio opens a deck with a higher number than it knows, it refuses to touch it, so an older Kanjio can never damage a deck made by a newer one.

### Storage functions (`src/kanjio/storage.py`)

| Function | What it does |
| --- | --- |
| `connect(path=None)` | Opens the database (default: `kanjio.db`). Rows are readable by column name |
| `init_db(conn)` | Creates the table if missing and sets the schema version. Safe on every start |
| `add_card(conn, card)` | Saves a card, all-or-nothing. Raises `DuplicateCardError` if the kanji exists |
| `get_card(conn, kanji)` | Returns the `Card`, or `None`. The JSON is re-validated on load |
| `card_exists(conn, kanji)` | `True` or `False` |

`add_card` has no approval logic of its own. In the app it is reachable only through the `save_card` tool and its guards.

### Path functions (`src/kanjio/paths.py`)

`data_dir()`, `db_path()`, `cached_db_path()`, `checkpoints_path()`, `session_path()`, `history_path()` and `config_path()` all resolve inside the data folder (see [Where files live](#where-files-live)), which `KANJIO_HOME` can override.

## Development

```bash
git clone https://github.com/hari-vash/Kanjio.git
cd Kanjio
uv sync                  # install dependencies (Python 3.12+)
uv run kanjio            # run from source
uv run pytest -v         # run the tests (no internet, no API key needed)
uv run pytest -m live    # also run the test that calls the real kanjiapi.dev
uv build                 # build the wheel and sdist into dist/
```

### Project layout

```
src/kanjio/
  cli.py           terminal loop, slash commands, `kanjio config`
  agent.py         builds the agent, models, fallback, session memory
  tools.py         the six tools
  middleware.py    turn guard (blocks same-turn saves, hides save/discard)
  prompts.py       the tutor's system prompt
  card_builder.py  turns a draft + verified facts into a checked Card
  schemas.py       Card, KanjiFacts, CardDraft, KanjioState, ...
  dictionary.py    kanjiapi.dev client, classifier, cache
  storage.py       SQLite deck
  sessions.py      session IDs and listing
  config.py        config.json and API key handling
  paths.py         where files live
  render.py        card, help, sessions and config screens (rich)
src/tests/         pytest suite and fixtures
```

### Tests

Tests never touch your real files: each one runs against a temporary `KANJIO_HOME`. They cover paths, storage, dictionary parsing and classification (with saved real responses for 木), the web client with a fake HTTP client, the cache, config and API key handling, sessions, tools, the turn-guard middleware, card building, rendering and the CLI. The only test that uses the internet is marked `live` and is skipped by default.

### Contributing

Issues and pull requests are welcome. Before opening a PR, run `uv run pytest -v`. If you change a tool, the card rules or the prompt, update the matching section of this README in the same PR. When the dictionary labels a word wrongly, add it to the classification tests.

## Design decisions

- **Terminal app, no server.** Costs nothing to run, keeps all data with the learner, fits the audience.
- **One agent with a few tools,** not a fixed step-by-step graph. Simpler to understand and change.
- **Bring your own key, Google first.** A generous free tier. Other providers later.
- **Cards are saved only on approval,** and approval must come in a later message than the draft. Enforced by a turn guard, not just by the prompt.
- **Tools tell the model what to do next** (`STATUS` and `NEXT STEP`), so smaller, cheaper models stay reliable.
- **Tools are thin wrappers.** The real work lives in plain functions that can be tested without an AI.
- **The AI only writes what a dictionary can't:** word picks, a short conversation, a mnemonic. Everything factual is filled in by code.
- **The dictionary cache is a separate file from the deck.** The cache can always be re-downloaded; the deck cannot.
- **Unclassified example words are never offered.** A word left out is better than a word with the wrong label.
- **Readings shown as `漢字[かんじ]`** instead of true furigana, because terminals can't do ruby text.
- **A fallback model** keeps the app usable when the primary model is busy or out of quota.

## Known limitations

- Saved cards cannot be edited or deleted yet. Drafts can be edited freely before saving.
- One kanji at a time. Sessions have IDs, not names.
- Sessions are never summarized. A very long session will eventually fill the model's context.
- The furigana inside the example conversation is written by the AI and may occasionally be wrong. Example-word readings are safe because they come from the dictionary.
- On'yomi/kun'yomi labels on example words are a rule of thumb, so about a third of words stay unclassified and unused.
- JLPT levels come from kanjiapi.dev as numbers 1 to 5, where 5 is the easiest (N5). The JLPT stopped publishing official kanji lists, so these come from community lists and can differ between sources.
- kanjiapi.dev is a free service run by one person. Every lookup is cached after the first fetch, but a brand-new kanji can't be looked up if the service is down.
- Free-tier API keys have rate limits. If you hit them, wait a moment and try again.
- A SQLite connection must not be shared between threads. Fine today, worth remembering if the screen and the agent are ever split.
- Tightening the card rules later could make an old saved card fail to load, so change them carefully once real decks exist.

## Roadmap

- **v0.1.0:** the manga scenario end to end (this release)
- **v0.2:** `/learn`, spaced repetition (FSRS), learner notes
- **Later:** editing saved cards, named sessions, session summarizing, more providers and `/models`, Anki export, themes, standalone downloads

## Credits

- Kanji and vocabulary lookups are served by [kanjiapi.dev](https://kanjiapi.dev) (by Iridium Szreter, released under the [MIT License](https://github.com/onlyskin/kanjiapi.dev/blob/master/LICENSE)).
- This project uses the [JMdict](https://www.edrdg.org/wiki/index.php/JMdict-EDICT_Dictionary_Project) and [KANJIDIC](https://www.edrdg.org/wiki/index.php/KANJIDIC_Project) dictionary files (accessed via kanjiapi.dev). These files are the property of the **Electronic Dictionary Research and Development Group (EDRDG)**, and are used in conformance with the [Group's licence](https://www.edrdg.org/edrdg/licence.html) (Creative Commons Attribution-ShareAlike 4.0 International, CC BY-SA 4.0).

## License

Kanjio is released under the [Apache License 2.0](https://github.com/hari-vash/Kanjio/blob/main/LICENSE). See [NOTICE](https://github.com/hari-vash/Kanjio/blob/main/NOTICE) for attributions.