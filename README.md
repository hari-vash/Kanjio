# Kanjio

**A kanji tutor that lives in your terminal, remembers what you struggle with, and never saves anything you didn't approve.**

> Status: early development (v0.1 in progress). Nothing here is released yet.

---

## What is Kanjio?

Kanjio is an open-source terminal app for people who learn Japanese and are comfortable with a command line. You bring your own AI key, everything else runs on your own machine.

You open it, chat with a tutor, and learn kanji the way you meet them in real life: in a manga, a song, a menu, a sentence you got wrong. The tutor looks the kanji up in a real dictionary, explains it, answers your follow-up questions, and proposes a flashcard. You can reshape that card in plain language. It only goes into your deck if you approve it.

Later versions add a `/learn` mode: spaced-repetition review where the tutor quizzes you, grades your answers, and brings back the kanji you keep forgetting.

## Who is it for?

Programmers, tinkerers and terminal people who are learning Japanese. If you like tools like opencode or Claude Code, the feel will be familiar: sessions, slash commands, and no accounts. It is not (yet) for people who want a phone app.

## A day with Kanjio

You are reading Yotsuba and hit a kanji you don't know.

1. You run `kanjio`. A new session opens.
2. You switch to your session "Kanji from Yotsuba" with `/sessions`.
3. You ask about the kanji. The tutor fetches the facts and proposes a card.
4. You ask what it means in this panel, and how you'd use it in a sentence.
5. You say "make the mnemonic shorter" and the card updates.
6. You approve it. It is saved to your deck. You go back to reading.

Skip or deny the card and nothing is saved. Sessions don't end; they pick up where you left off.

## Where your data lives

Everything stays on your computer: your API key, your sessions, your cards, your learner notes. There is no Kanjio server and no account. The only things that leave your machine are the requests to the AI provider you chose (using your key) and kanji lookups to [kanjiapi.dev](https://kanjiapi.dev).

## What's in v0.1 (and what isn't)

**In v0.1**
- [ ] Sessions you can name, switch between, and reopen
- [ ] Kanji lookup from kanjiapi.dev, cached locally
- [ ] Card proposals you can edit in plain language, saved only on approval
- [ ] First-run setup that asks for your name, level and API key

**Not in v0.1** (planned)
- `/learn` mode and spaced repetition (FSRS)
- Learner notes the tutor keeps about your weak and strong kanji
- Summarizing long sessions
- `/models` and providers other than Gemini
- Anki export
- Downloadable binaries and themes

## Setup

> TODO: fill in once the app runs. Planned shape: download or install, run `kanjio`, answer the first-run questions, paste a Google Gemini API key. The steps for getting that key go on their own docs page with screenshots.

## Using Kanjio

| Command | What it does | Version |
|---|---|---|
| `/sessions` | List your sessions and switch between them | v0.1 |
| `/learn` | Start a spaced-repetition review session | planned |
| `/models` | Pick your model and provider | planned |

> TODO: add everything else as it gets built.

## How it works

Four pieces, each with one job:

| Piece | Job |
|---|---|
| **The tutor (agent)** | Teaches, explains, answers questions, proposes cards |
| **The dictionary** | Supplies the facts (readings, meanings, stroke count, JLPT level). The tutor never makes these up |
| **The app** | Decides what gets saved. The tutor has no direct write access to your deck |
| **The scheduler** *(v0.2)* | Decides when a card is due, using spaced-repetition math, not the AI |

Design rule: **the AI teaches, the dictionary supplies the facts, the app decides what is saved.**

```
you  ->  terminal chat  ->  tutor (agent)  ->  tools  ->  dictionary / local database
                                  ^                              |
                                  +------ results come back -----+
```

> TODO: replace this sketch with a proper diagram once the code exists.

## Data Storage Layer

### Where files live

Everything Kanjio stores is kept in one folder on the learner's own computer. Nothing is sent to a server.

| System | Default folder |
| --- | --- |
| Linux (and WSL) | `~/.local/share/kanjio` (or `$XDG_DATA_HOME/kanjio` if that is set) |
| macOS | `~/Library/Application Support/kanjio` |
| Windows | `C:\Users\<you>\AppData\Local\kanjio` |

The folder is created automatically the first time Kanjio needs it.

**Changing the location.** Set the `KANJIO_HOME` environment variable to use a different folder:

```bash
KANJIO_HOME=/tmp/kanjio-try kanjio
```

This is also how the tests run: every test gets its own temporary folder, so the automated tests never touch a learner's real cards.

**What is inside.** Right now, one file: `kanjio.db`, the SQLite database holding the deck. Later versions add more files here (settings, learner notes), and all of them go through the functions below.

**Backing up or resetting.** To back up your deck, copy the folder. To start over, delete `kanjio.db`. This permanently deletes every card you have saved.

#### `data_dir()` in `src/kanjio/paths.py`

**Returns:** a `Path` to the folder described above.
**Behavior:** uses `KANJIO_HOME` if it is set, otherwise the default for the system. Creates the folder (and any missing parents) if it does not exist.
**Used by:** everything that needs to read or write a file.

#### `db_path()` in `src/kanjio/paths.py`

**Returns:** a `Path` to `kanjio.db` inside `data_dir()`.
**Used by:** the storage layer, to open the database.

#### Tests

`tests/test_paths.py` checks that:

- `KANJIO_HOME` is used, and the folder is created, when it is set
- `db_path()` is `kanjio.db` inside `data_dir()`
- without `KANJIO_HOME`, the default folder is named `kanjio`

Run them with `uv run pytest -v`.

### The database

Cards are kept in a single SQLite file, `kanjio.db`, inside the data folder (see "Where files live").

**Table `cards`**

| Column | Type | Description |
| --- | --- | --- |
| `id` | integer | Auto-numbered row id. |
| `kanji` | text, unique | The kanji on the front of the card. Copied from the card when it is saved. The database refuses a second card for the same kanji. |
| `data` | text | The whole card as JSON (see "Flashcard"). |
| `created_at` | text | When the card was saved, in UTC (ISO 8601). |

Only `kanji` and `created_at` are real columns. Everything else lives inside `data`, so adding a field to the card does not require changing the table. The `id` and `created_at` are not part of the card itself.

**Schema version.** The database file carries a version number (`PRAGMA user_version`, currently `1`). If Kanjio opens a deck with a higher number than it knows, it refuses to touch it, so an older Kanjio can never damage a deck made by a newer one. When the table changes in a later version, this number is how the app knows what needs upgrading.

### Storage functions

All of these live in `src/kanjio/storage.py`. They know nothing about the AI or the terminal screen.

#### `connect(path=None)`

**Returns:** an open SQLite connection. Rows can be read by column name.
**Behavior:** opens `path`, or the default `db_path()` if none is given. It does not create any tables.

#### `init_db(conn)`

**Does:** creates the `cards` table if it is missing and sets the schema version. Safe to run every time the app starts; it never deletes or changes existing cards.
**Raises:** `RuntimeError` if the deck was created by a newer version of Kanjio.

#### `add_card(conn, card)`

**Does:** saves a finished `Card` to the deck, stamped with the current UTC time. The save is all-or-nothing: if it fails, nothing is written.
**Raises:** `DuplicateCardError` if a card for that kanji already exists.
**Approval:** this function has no approval logic of its own. The agent never calls it directly. It reaches the deck only through the `save_card` tool, which pauses for the learner's approval (human-in-the-loop) before calling `add_card`.

#### `get_card(conn, kanji)`

**Returns:** the `Card` for that kanji, or `None` if there is none.
**Note:** the stored JSON is checked against the card rules again when it is loaded.

#### `card_exists(conn, kanji)`

**Returns:** `True` or `False`. Used to avoid proposing a duplicate card.

#### `DuplicateCardError`

Raised by `add_card` when the kanji is already in the deck.

### Storage tests

`tests/test_storage.py` runs every test against a temporary database, never the learner's real deck. It checks that:

- a saved card comes back equal to what was saved
- asking for a card that is not there returns `None`
- `card_exists` is false before saving and true after
- saving the same kanji twice raises `DuplicateCardError` and leaves exactly one row
- a card survives closing and reopening the database file
- Japanese text and furigana brackets are stored readable, not escaped
- running `init_db` twice is harmless and keeps existing cards
- the schema version is set to `1`, and a deck with a newer version is refused
- `created_at` is a valid UTC timestamp

Run everything with `uv run pytest -v`.

### Limits of v0.1 storage

- Cards can be added and read, not edited or deleted. A proposal is only saved after the learner approves it, so nothing needs editing yet.
- Because loading re-checks the card rules, tightening a rule later could make an old saved card fail to load. Change card rules carefully once real decks exist.
- A SQLite connection should not be shared between threads. This is not a problem yet, but it will matter if the terminal screen and the agent ever run on separate threads.

### Flashcard

#### How a card is built

A card is built in three stages, so that facts never come from the AI's memory.

1. **Facts (code).** The app fetches the kanji from kanjiapi.dev and fills in the meanings, readings and stats itself. It also keeps the list of verified example words.
2. **Example words (agent, constrained).** The agent *chooses* 1-3 words per reading type from the verified lists. It only returns which words it picked. The app then attaches each word's reading and meaning from the fetched data.
3. **Written content (agent, generated).** Using only the information from stages 1 and 2, the agent writes the conversation and the mnemonic, and records the note from what the learner said.

The learner then sees the proposed card and approves, edits or skips it. Only approved cards are saved.

#### Card fields

| Field | Type | Filled by | Description |
| --- | --- | --- | --- |
| `kanji` | str | Learner (the kanji they asked about) | One kanji character. The front of the card. Unique in the deck. |
| `meanings` | list[str] | Code (kanjiapi.dev) | English meanings. At least one. |
| `onyomi` | list[str] | Code (kanjiapi.dev) | On'yomi readings. May be empty. |
| `kunyomi` | list[str] | Code (kanjiapi.dev) | Kun'yomi readings. May be empty. |
| `stroke_count` | int or null | Code (kanjiapi.dev) | Number of strokes. |
| `grade` | int or null | Code (kanjiapi.dev) | School grade the kanji is taught in. |
| `jlpt` | int or null | Code (kanjiapi.dev) | JLPT level. Uses the data source's numbering; see Known limitations. |
| `onyomi_examples` | list[ExampleWord] | Agent picks, code fills in | 1-3 verified on'yomi words. Empty only if none exist. |
| `kunyomi_examples` | list[ExampleWord] | Agent picks, code fills in | 1-3 verified kun'yomi words. Empty only if none exist. |
| `conversation` | list[DialogueTurn] | Agent (generated) | Exactly 2 turns: speaker A, then speaker B. |
| `mnemonic` | str | Agent (generated) | A short memory aid (1-2 sentences) built from the card's own facts. |
| `note` | str | Learner's words | Where the learner met the kanji, e.g. "Yotsuba vol. 3". Empty unless the learner said something. Never invented. |
| `id`, `created_at` | int, str | Code (storage layer) | Database id and UTC creation time. |

#### ExampleWord

| Field | Type | Description |
| --- | --- | --- |
| `word` | str | The word as written, e.g. 木曜 |
| `reading` | str | Its reading in kana, e.g. もくよう |
| `meaning` | str | English meaning, e.g. Thursday |

On screen it is displayed as `木曜[もくよう] - Thursday`.

#### DialogueTurn

| Field | Type | Description |
| --- | --- | --- |
| `speaker` | str | `A` or `B` |
| `japanese` | str | The line, with bracket furigana |
| `english` | str | Natural English translation |

#### Rules (checked by code, not just requested in the prompt)

- `kanji` is exactly one character.
- Example words must come from the verified list fetched for this kanji. A word the agent invents is rejected. If the verified list is not empty, the agent must pick at least one.
- The conversation has exactly 2 turns, and the target kanji appears in it at least once.
- Furigana format: the reading goes in square brackets right after the word, with no spaces, and okurigana stays outside: `今日[きょう]`, `食[た]べる`.
- If a check fails, the app asks the agent once to fix it, then shows the problem to the learner instead of saving a broken card.
- Missing stats are simply not shown.

#### Example card

```
============================================================
  PROPOSED FLASHCARD — FRONT:  木
============================================================
  Meanings     : tree, wood
  On'yomi      : ボク, モク
  Kun'yomi     : き, こ-
  Stats        : 4 strokes | Grade: 1
------------------------------------------------------------
  On'yomi Examples:
    • 木星[もくせい] - Jupiter
    • 木曜[もくよう] - Thursday
  Kun'yomi Examples:
    • 庭木[にわき] - garden tree
    • 木々[きぎ] - trees
------------------------------------------------------------
  2-Turn Conversation:
    A: あの庭[にわ]にはどんな庭木[にわき]が植[う]えられていますか？
       (What kind of trees are planted in that garden?)
    B: 大木[たいぼく]の松[まつ]をはじめ、いろいろな庭木[にわき]が植[う]えられていますよ。
       (Many garden trees, such as large pines, are planted there.)
------------------------------------------------------------
  Mnemonic     : (written by the agent)
  Note         : (what the learner said, if anything)
============================================================
```

#### How cards are stored

The whole card is stored as JSON in one column. Only `kanji` (unique) and `created_at` are real columns. A new card field only touches the card model; promote fields to their own columns later, when a real query needs one.

#### Known limitations (v0.1)

- The furigana inside the conversation is written by the AI and may occasionally be wrong. Example-word readings are safe, because they come from the dictionary.
- kanjiapi.dev's JLPT numbers may follow the old four-level system, not N5 to N1. Check against an official list before trusting them.
- kanjiapi.dev is a free service run by one person, so every lookup is cached locally after the first fetch.

## Agent reference

Every tool the tutor can use is documented here, in the same commit as the code.

### Template

```
### tool_name
**Purpose:** one sentence.
**Input:** names and types.
**Output:** what comes back.
**Used when:** the situation where the tutor calls it.
**Never:** what it must not do.
**Code:** path/to/file.py
```

### Tools in v0.1

### lookup_kanji
**Purpose:** TODO
**Input:** TODO
**Output:** TODO
**Used when:** TODO
**Never:** TODO
**Code:** TODO

### find_card
**Purpose:** TODO (check whether a card for this kanji already exists, so no duplicates)
**Input:** TODO
**Output:** TODO
**Used when:** TODO
**Never:** TODO
**Code:** TODO

### propose_card
**Purpose:** TODO (show the learner a draft card; the app, not the tutor, handles approve / skip / save)
**Input:** TODO
**Output:** TODO
**Used when:** TODO
**Never:** TODO (save to the deck by itself)
**Code:** TODO

### Planned for later versions
`get_due_cards`, `record_review`, `read_learner_notes`, `update_learner_notes`

### The tutor's instructions

> TODO: describe the system prompt here, what it tells the tutor to do and avoid, and why.

### Functions outside the agent

> TODO: storage, config, session handling, and the terminal screen, one short entry each.

## Design decisions

Short notes on why things are the way they are. Add one whenever you make a real choice.

- **Terminal app, no server.** Costs nothing to run, keeps all data with the learner, and fits the audience.
- **One agent with a few tools,** not a fixed step-by-step graph. Simpler to understand and change.
- **Bring your own key, Gemini first.** Generous free tier; other providers later.
- **Cards saved only on approval.** The learner's deck should never fill up with things they didn't choose.
- **Readings shown as 漢字[かんじ]** instead of true furigana, because terminals can't do ruby text.
- **Facts come from a dictionary,** not from the AI's memory.

## Roadmap

- **v0.1:** the manga scenario end to end (sessions, lookup, proposed cards, approval)
- **v0.2:** `/learn`, spaced repetition, learner notes
- **Later:** session summarizing, more providers and `/models`, Anki export, themes, downloadable apps

## Credits

- Kanji data from [kanjiapi.dev](https://kanjiapi.dev), a free service by its creator. Thank you.
  > TODO: check their site for the exact attribution wording and the licence of the underlying kanji data, and copy it here.

## Contributing

> TODO

## License

> TODO: pick one before the first push.