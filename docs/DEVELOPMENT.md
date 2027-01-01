# Intralinear Bible — Developer Guide

A pipeline for generating intralinear and reverse-interlinear Bible modules for
[MySword](https://www.mysword.info/) (Android), [e-Sword](https://www.e-sword.net/)
(Android / iOS / Windows), MyBible, and OSIS XML — combining the
[Berean Standard Bible](https://bereanbible.com/) with inline Hebrew and Greek
transliteration linked to Strong's concordance.

---

## Output Targets

| Format   | Mode                     | Abbreviation | File                    |
|----------|--------------------------|--------------|-------------------------|
| e-Sword  | Intralinear, level 1     | `BTB-L1`     | `BTB-L1.bbli`           |
| e-Sword  | Intralinear, level 2     | `BTB-L2`     | `BTB-L2.bbli`           |
| e-Sword  | Intralinear, level 3     | `BTB-L3`     | `BTB-L3.bbli`           |
| e-Sword  | Reverse interlinear      | `BRI+`       | `BRI.bbli`              |
| MySword  | Intralinear, level 1     | `BTB-L1`     | `BTB-L1.bbl.mybible`    |
| MySword  | Intralinear, level 2     | `BTB-L2`     | `BTB-L2.bbl.mybible`    |
| MySword  | Intralinear, level 3     | `BTB-L3`     | `BTB-L3.bbl.mybible`    |
| MySword  | Reverse interlinear      | `BRI+`       | `BRI.bbl.mybible`       |
| MyBible  | Reverse interlinear      | `BRI+`       | `BRI+.SQLite3`, `BRI+.commentaries.SQLite3` |
| MyBible  | Forward interlinear      | `BFI+`       | `BFI+.SQLite3`, `BFI+.commentaries.SQLite3` |
| OSIS XML | Intralinear              | `BSBi`       | `BSBi.osis.xml`         |

### The BTB-L1/L2/L3 tiers

"Berean Transliterated Bible" ships as three separate modules per platform
rather than one, each a step deeper into the source language for readers who
don't read Hebrew/Greek script but still want to recognize word stems and
look up Strong's entries.

Every tier shares one shape: a **primary** line (`ro` in the markup) that's
always populated, always the Strong's link, and higher contrast — the line
a reader actually tracks — and a **secondary** line (`rt`) below it, lower
contrast, sometimes reduced to a blank space when it has nothing to add.
`rt` is never actually *absent*, even on L1, which has no secondary
content at all: its reserved (if empty) line height is what lifts `ro`
into its raised, superscript-like position under `.ilb`'s
vertical-align:middle — omit `rt` entirely and `ro` drops straight onto
the English baseline instead (a real regression caught on-device during
this redesign). Only what fills each role changes per tier:

- **L1** — primary: lemma transliteration only (e.g. `reshit`, not
  `H7225`); secondary line is always a blank space, never real content.
  Meant to get you to the lexicon entry as directly as possible, not to
  teach pronunciation.
- **L2** — primary: the word's own full transliteration, always shown, so
  the line a continuous reader is actually following is never in
  question. The lemma becomes the secondary line, shown only when it
  differs from the primary.

  (An earlier version had this backwards — lemma primary/always-shown,
  word-transliteration secondary/suppressed-when-matching — confirmed on
  real devices to break reading rhythm: hiding the line most readers were
  actually tracking, whenever it happened to match the lemma, reads as
  "did I lose my place?" rather than "nothing extra here," and invites
  "is this word missing from the source?" questions. Promoting the word's
  own transliteration to primary fixes both.)
- **L3** — primary: the original Hebrew/Greek script; secondary: the
  word's own transliteration, always shown (script and transliteration
  never coincide, so there's no "matches, omit it" case here). The
  heaviest tier.

Because tapping the primary line always opens the Strong's dictionary
entry, every tier's tap target matches what's actually being read — the
lemma at L1, the inflected word at L2, the real Hebrew/Greek word at L3 —
rather than a separate reference form sitting apart from the text. All
three tiers per platform share one `render_verse()`
(`_ESwordBTBFormatter` / `_MySwordBTBFormatter` in
`verse_formatter/intralinear.py`), with each tier supplying only its own
`_primary_content()`/`_secondary_content()`.

A handful of extremely common Greek function words with suppletive paradigms
— every inflected form collapsed under one Strong's number, e.g. `ho`/`he`/
`to` all under G3588's article entry — would otherwise show a jarring,
uninformative lemma mismatch (`ho` against `ton` on every occurrence).
`LEMMA_SUPPRESSED_STRONGS` in `verse_formatter/intralinear.py` hard-codes
the confirmed offenders (currently G3588 "the", G1473 "I", G4771 "you") to
fall back to the word's own transliteration wherever the lemma would
otherwise appear (L1's primary line, L2's secondary line).

`main.py --mode intralinear` builds all three tiers together; `--mode L1`/
`L2`/`L3` builds one alone (see Run, below).

---

## Building From Source

The pipeline can read verse/alignment data from either of two interchangeable
sources — a `Composer` (see Architecture below). Pick whichever prerequisite
path matches the data you have; `main.py` auto-detects which one to use (see
Configuration).

### Option A: `table_db` (recommended — no external repos needed)

Get `bsb_tables.tsv` (the full BSB interlinear export) from
[berean.bible/downloads.htm](https://berean.bible/downloads.htm), place it at
`data/bsb_tables.tsv`, then build the database once:

```bash
python utils/import_bsb_table.py     # writes data/bsb_tables.db (~10s)
```

That's it — no other repos to clone. `data/bsb_tables.tsv` and
`data/bsb_tables.db` are both gitignored (large/generated); re-run the import
script any time the source file changes.

### Option B: live source/alignment/target join

Clone the following repositories as siblings of this one:

```
parent/
├── intralinear-bible/      ← this repo
├── macula-hebrew/          ← https://github.com/Clear-Bible/macula-hebrew
├── macula-greek/           ← https://github.com/Clear-Bible/macula-greek
└── Alignments/             ← https://github.com/Clear-Bible/Alignments
```

### Install dependencies

```bash
pip install -r requirements.txt
```

### Run

```bash
python main.py                              # e-Sword BTB-L1/L2/L3, config.yaml
python main.py --format mysword             # MySword BTB-L1/L2/L3
python main.py --format mysword --mode L2   # MySword BTB-L2 only
python main.py --format all                 # every module for e-Sword, MySword and MyBible (not OSIS)
python main.py --format all --mode forward  # BFI+ for all three
python main.py --format mysword --mode all  # every MySword module
python main.py --format esword --mode rev   # e-Sword reverse interlinear
python main.py --format mybible             # MyBible BRI+
python main.py --format mybible --mode forward   # MyBible BFI+
python main.py --format all --mode interlinear --zip   # BRI+ and BFI+ for all three, zipped
python main.py my_config.yaml --format osis
python main.py --composer alignment         # force the live join even if table_db exists
python main.py --format mysword --mode L2 --test   # Genesis 1 + Matthew 1-5, fast iteration
python main.py --sample                     # also an HTML sample of each module
```

`--format all` leaves out a mode for the formats that don't have it: MyBible
has no BTB levels. `FORMAT_MODES` in `main.py` lists what each one has.

With `--zip`, MySword's interlinears also carry the two grammars their
dictionaries link to. Copy `HebrewGrammar.bok.mybible` and
`GreekGrammar.bok.mybible` (MySword installs them with `BIB+`) to `local/`; a
missing one is left out with a warning. They are unfoldingWord's, CC BY-SA 4.0.

Output files are written to a folder per format (`esword`, `mysword`, `mybible`,
`osis`) in the directory set in `config.yaml → output.dir`.

---

## Configuration

```yaml
# Module identity
version:     "1.1.5"
translation: "BSB"

# Composer: table_db is used automatically when that file exists on disk;
# otherwise falls back to the live source/alignment/target join below. Set
# composer explicitly (alignment|table) to force one path regardless of
# what's on disk — also settable via --composer, which wins over both.
table_db: "data/bsb_tables.db"
# composer: alignment

# Source data (paths relative to data_root) — only read when composer
# resolves to "alignment"
data_root: "../"
sources:
  ot:
    source:    "macula-hebrew/WLC/tsv/macula-hebrew.tsv"
    alignment: "Alignments/data/eng/alignments/BSB/WLCM-BSB-manual.json"
    target:    "Alignments/data/eng/targets/BSB/ot_BSB.tsv"
  nt:
    source:    "macula-greek/Nestle1904/tsv/macula-greek-Nestle1904.tsv"
    alignment: "Alignments/data/eng/alignments/BSB/SBLGNT-BSB-manual.json"
    target:    "Alignments/data/eng/targets/BSB/nt_BSB.tsv"

# Transliteration
transliteration:
  hebrew: "brill_simple"    # brill_simple | sbl_simple | sbl_academic | phonetic_dot
  greek:  "SIMPLE"

# Annotation sources
annotations: "data/bsb_annotations.json"
crossrefs:   "data/bsb_xrefs.json"

# Output options
output:
  dir:        "output"
  headers:    0    # section headers (0 = off; skips loading annotations if notes also 0)
  notes:      1    # translator footnotes
  xref:       0    # cross-references: 0 = none, 1 = start of verse, 2 = end of verse
  red_letter: 0    # words of Christ in red (table composer only); off by default.
                   # e-Sword's and MySword's BRI+ and BFI+ never have them

# Per-mode differences from the transliteration/output blocks above
modes:
  forward:
    transliteration:
      hebrew: null         # BSB's own academic transliteration
      greek:  null
      syllable_sep: "·"

# Book filter: null = full Bible, or a list of OSIS book IDs
books: null     # e.g. [Gen, Exod, Matt, John]
# Optional: cap each book to chapters 1 through N, e.g. {Gen: 1, Matt: 5}
# renders all of Genesis 1 and Matthew 1-5. Always starts at chapter 1 --
# e-Sword's own chapter picker won't let you navigate into a book at all
# if chapter 1 is missing. A book listed above with no entry here shows
# all of its chapters. null = no restriction. `main.py --test` sets both
# books and chapters in memory without touching this file.
chapters: null
```

### Per-mode settings

`transliteration` and `output` are shared by every module. Under `modes`, list
only what a mode does differently; any setting from those two blocks works,
except `output.dir`. The modes are `intralinear` (BTB-L1/L2/L3 and OSIS),
`reverse` (BRI+) and `forward` (BFI+). Each applies to every app, and the
BTB levels can't be set separately, so they can't get out of sync.

`--format all` builds each module with its own mode's settings. The settings
in effect are printed when a build starts, and a mode or setting name that
doesn't exist stops it. `utils/import_lemma_table.py` uses the `intralinear`
settings, so re-run it after changing that transliteration.

---

### MyBible (MP) notes

MyBible draws the interlinear itself and takes no CSS, so the markup has to suit
it. All of this was found by testing on a device:

- A column is some English plus everything up to the next English. The text in
  `<n>` fills the rows under it, `<S>` the bottom row.
- A word's `<n>`s fill rows of their own, in order, from version 6.3.0 on:
  `word<S>…</S><m>…</m> <n>row 1</n><n>row 2</n>`. An empty `<n></n>` skips a
  row. `interlinear_explanation_rows` in the info table (the formatter's
  `explanation_rows`) names them, separated by `;`, and each name is a switch
  under Explanations. Earlier versions show the texts after one another in one
  row, according to MyBible's developer; we haven't tried it.
- Only another `<S>` starts the rows again. So in `BRI+` a word without a number
  is in the same `<n>` as a neighbor that has one.
- Double-clicking text in `<n>` opens nothing, and neither do MyBible's own lexeme,
  transliteration and pronunciation. Where several words share a column,
  the English opens only the first one's entry, so the others need Strong's
  numbers to be on.
- Ordinary spaces between `<n>` texts disappear; the separator in
  `reverse_interlinear.py` (two no-break spaces) survives, and keeps the words
  left to right.
  Greek words that share a column are in one `<n>` per row instead, after all
  their links: Windows drew arrows for direction marks and zero width spaces there.
- `<m>` is split on hyphens, and only the first part found in the module's own
  `morphology_indications` is explained. So each source word is one key with
  its whole meaning, prefixes and suffixes joined on with `+` and every hyphen
  a non-breaking one (U+2011): `CW+V‑QW‑3MS`.
- A Psalm title keeps its columns in `<i>` or `<e>` (bold) with a `<br/>` after
  it. `<pb/>` there runs it into the verse, and `<h>` flattens the columns.
- `right_to_left` in the info table reverses the columns of the whole module,
  Greek included. `right_to_left_ot` and `right_to_left_nt` override it for one
  Testament, which is how `BFI+` has both directions.
- There, a heading's links and the text between them are laid out separately,
  so brackets and semicolons end up on the wrong side.
- `<t>` (poetry) does nothing, and `<br/>` inside `<n>` breaks the layout.
- `data/mybible.style.json` (`BRI+`) and `data/mybible_forward.style.json`
  (`BFI+`) are appearance styles, based on MyBible's Material 1. A zip carries its
  own as `user/styles/BRI+.style.json`, named in the module's `associated_theme`.
  MyBible selects it for the module only when that is downloaded from a registry,
  and then takes its fonts, sizes and italics. Its colors need "Except colors" to
  be off in the style selection, and it is on by default. Never share one
  between modules, because deleting a module also deletes the style it brought.
- Lines that can hold Hebrew or Greek use Tahoma, the font MyBible brings along.
  `sans` has no accented Greek on the web (boxes) and a hairline Hebrew.
  It also has boxes for the `ᵉ` and `ṯ` of transliterations.
- `<n>` takes `interlinear_explanation_text_style` in the first row,
  `interlinear_further_explanation_text_style` in the others, and
  `note_text_style` with Interlinear format off. In the style editor the first
  and last are "Explanation", under "Interlinear mode" and "Verse special text".

- The list of modules shows `description` beside a module's name (the
  formatter's `list_title`), so it says what the module has in it.
  `detailed_info` is a sentence or two (`summary`), and our full "about" page is
  the module's Introduction.

The document icon in that list is meant to show `history_of_changes`: for the
Bibles, `data/module_info/*.history.txt`; for the reading plan, `_HISTORY` in
`heb_devotional/mybible.py`. Add a date and a line for readers at each release
that changes the module, newest first.

Verse numbers may not have gaps, so verses BSB skips get an empty row. That also
keeps the numbering the same as the KJV's.

### Why not the OSHB's Hebrew morphology codes?

The Open Scriptures Hebrew Bible has a well-known set of codes, but they depend
on case: `HVpp3ms` is a Piel perfect and `HVPp3ms` a Pual perfect. The Bible
apps ignore case when they look up a dictionary entry, so both would open the
same one. Our own keys (`hebrew_morph.py`) use a different letter for each stem
instead: `V-PP-3MS` and `V-UP-3MS`. No two keys may differ only by case, which
`tests/test_hebrew_morph.py` checks.

## Project Structure

```
intralinear-bible/
├── main.py              # entry point: CLI, config, composer auto-detect, writer factory
├── composer.py          # Composer ABC + AlignmentComposer — live source/alignment/target join
├── table_composer.py    # TableComposer — reads data/bsb_tables.db instead of joining live
├── mode_settings.py     # per-mode settings: config.yaml's shared blocks + its "modes" block
├── models.py            # data classes: SourceToken, SourceWord, AlignedToken, …
├── verse_formatter/     # VerseFormatter ABC + one concrete class per output target × style,
│                        # organized by mode rather than platform — see Architecture below
│   ├── base.py                 # VerseFormatter ABC; Reference dataclass, parse_reference(),
│   │                            #   parse_headers() (format-agnostic helpers both Composers'
│   │                            #   output flows through); e-Sword/MySword xref+red-letter mixins
│   ├── intralinear.py          # BTB-L1/L2/L3: ESwordLemmaFormatter, ESwordLemmaDetailFormatter,
│   │                            #   ESwordScriptFormatter, MySwordLemmaFormatter,
│   │                            #   MySwordLemmaDetailFormatter, MySwordScriptFormatter
│   ├── reverse_interlinear.py  # BRI+: ESwordReverseInterlinearFormatter,
│   │                            #   MySwordReverseInterlinearFormatter,
│   │                            #   MyBibleReverseInterlinearFormatter
│   └── __init__.py             # re-exports the package's public API
├── bible_writer.py      # BibleWriter ABC (open / add_verse / write)
├── sqlite_writer.py     # SQLiteBibleWriter — shared SQLite base for e-Sword + MySword
├── esword_writer.py     # ESwordWriter — Mods table, Bible view, Notes table
├── mysword_writer.py    # MySwordWriter — Details table with CSS + VerseRules
├── mybible_writer.py    # MyBibleWriter — MyBible tables, plus the footnotes module
├── osis_writer.py       # OSISWriter — incremental OSIS XML tree
├── hebrew_morph.py      # short Hebrew morphology keys (V-HW-3MS) and their dictionary entries
├── grammar_links.py     # links from MySword's dictionary entries to the HebrewGrammar/GreekGrammar books
├── translit.py          # make_transliterator() — Hebrew + Greek → Latin script
├── config.yaml          # default pipeline configuration
├── utils/
│   ├── import_bsb_table.py   # one-time: bsb_tables.tsv -> data/bsb_tables.db
│   ├── build_rmac_module.py  # data/rmac.json + hebrew_morph.py -> rmac.dcti (e-Sword)
│   │                          #   and BRI/BFI.dct.mybible (MySword);
│   │                          #   release it together with the BRI+ built from the same code
│   ├── import_lemma_table.py # one-time: HebrewStrong.xml/strongsgreek.xml (+ bsb_tables.db
│   │                          #   fallback for coverage holes) -> strongs_lemma table, for
│   │                          #   BTB-L1/L2's lemma transliteration
│   ├── build_books_table.py  # one-time: biblelib -> data/books.db
│   ├── import_mjaa_plan.py   # yearly: MJAA reading-plan web page -> data/parshat-<year>.json
│   ├── extract_bsb_xrefs.py  # one-time: BSB USX -> data/bsb_xrefs.json (AlignmentComposer path)
│   ├── translit_snapshot.py  # check: every token's transliteration, for before/after diffs
│   ├── compare_translit.py   # check: ours vs bt_phonetic, by stem or (--joined) whole word
│   ├── check_bgdkpt.py       # check: sheva readings vs the text's dagesh lene
│   └── translit_audit.py     # shared by the two audits: joined words, pattern summary
├── heb_devotional/       # separate pipeline — see Devotional Modules below
│   ├── reading_plan.py   # Hebcal fetch, day/date assignment, reference resolution (shared)
│   ├── esword.py         # .devi rendering + SQLite writing
│   ├── mysword.py        # MySword Journal-format rendering + SQLite writing
│   └── mybible.py        # MyBible dictionary: mysword.py's pages, links converted
└── data/
    ├── books.db                # book metadata (osis_id, display_abbrev, usfm_number, testament)
    ├── bsb_annotations.json    # section headers and translator footnotes (AlignmentComposer path)
    ├── bsb_xrefs.json          # BSB parallel-passage cross-references (AlignmentComposer path)
    ├── bsb_tables.tsv          # gitignored — full BSB interlinear export, see Building From Source
    ├── bsb_tables.db           # gitignored — built from bsb_tables.tsv by import_bsb_table.py;
    │                           #   also holds the strongs_lemma table (import_lemma_table.py)
    ├── HebrewStrong.xml        # Strong's Hebrew dictionary (openscriptures/HebrewLexicon) —
    │                           #   primary source for strongs_lemma
    ├── strongsgreek.xml        # Strong's Greek dictionary (morphgnt/strongs-dictionary-xml) —
    │                           #   primary source for strongs_lemma
    ├── parshat.json            # MJAA Hebrew-calendar reading plan, 5786 (heb_devotional/ input)
    ├── parshat-<year>.json     # one per later Hebrew year (utils/import_mjaa_plan.py)
    ├── parashah_translations.json  # English translation of each parashah name
    ├── module_info/            # each module's "about" page (BTB.html, BRI.html, BRI_MyBible.html): plain HTML,
    │                           #   {{placeholders}} filled by VerseFormatter.module_info();
    │                           #   *.history.txt: MyBible's change history, see MyBible (MP) notes
    ├── mybible.style.json      # MyBible's appearance style for BRI+
    ├── mybible_forward.style.json   # The same for BFI+
    └── translit_reviewed.yaml  # audit patterns already reviewed (see Checking transliteration)
```

---

## Architecture

```
                    config.yaml (composer: table | alignment, auto-detected)
                               │
                 ┌─────────────┴─────────────┐
          TableComposer              AlignmentComposer
       (reads bsb_tables.db)   (live source/alignment/target join)
                 └─────────────┬─────────────┘
                               │  yields (osis_ref, [AlignedToken], header, xrefs)
                 ┌─────────────┼─────────────┐
                 ▼             ▼             ▼
           ESwordWriter  MySwordWriter   OSISWriter
           (+ formatter) (+ formatter)
                 │             │
          VerseFormatter  VerseFormatter
          render_verse()  render_verse()
          css             css
          verse_rules     verse_rules
```

**`Composer`** is an ABC with one method, `iter_verses()`, yielding
`(osis_ref, [AlignedToken], header, xrefs)` tuples — writers and formatters
never know or care which implementation produced the stream:

- **`AlignmentComposer`** reads source TSVs and alignment JSON/ndjson once,
  live, and joins them per verse.
- **`TableComposer`** reads a single precomputed SQLite database
  (`data/bsb_tables.db`, built once by `utils/import_bsb_table.py` from
  `bsb_tables.tsv`) instead — no macula/Alignments repos needed, and it's
  the faster path, so `main.py` prefers it automatically whenever that
  database exists (see Configuration). Also the only composer that
  populates `SourceToken.lemma_translit` (from the `strongs_lemma` table,
  built by `utils/import_lemma_table.py`) — the BTB-L1/L2 lemma
  transliteration; `AlignmentComposer` leaves it at its default empty
  string, so those tiers built from that path fall back to the word's own
  transliteration everywhere. Both composers store `header` and `xrefs` in
  different raw shapes (see below) — `VerseFormatter` is what normalizes
  that difference, not the composers themselves.

Multiple writers consume the same stream, so `--format all` reads the
verse data once regardless of how many output targets are active, and a
second time for `BFI+`, which needs it in the original's word order.

**`VerseFormatter`** owns the complete rendering contract for one output target:
- `render_verse()` — produces the HTML/GBF string stored in the DB
- `css` — styles exactly the tags that `render_verse()` emits
- `verse_rules` — MySword regex transforms applied at display time (must match the tags above)
- `_split_trailing_punct()` — `AlignedToken.english` glues trailing
  punctuation/quote marks directly onto the word (e.g. `"the earth."`),
  with no separate field for them. Both Intralinear formatters (e-Sword,
  MySword) split it off before rendering so the English word is followed
  by its transliteration/source-word `<span>` and *then* the punctuation,
  instead of the punctuation landing between the word and its annotation.
  Not used by the Reverse Interlinear formatters, where English and the
  source-word block stack in separate rows rather than running inline.
- `render_header()` / `parse_headers()` — turn a verse heading (either a
  plain string from `AlignmentComposer`'s `bsb_annotations.json`, or a raw
  `<p class=|hdg|>...` wrapper cell from `TableComposer`'s `bsb_tables.db`)
  into this format's heading markup; both shapes go through the same
  `parse_headers()` parsing. Default policy (e-Sword): skip the main
  `hdg`/`suphdg` segments entirely — e-Sword has its own built-in pericope
  (section heading) display, on by default and not suppressible from
  module data, so rendering those here would double them up, and there's
  no way to make ours render above the verse the way native pericopes do
  anyway. Only render the classes native pericopes don't cover —
  `acrostic`, `ihdg`, `subhdg` — each wrapped in a same-named `<span>`
  (styled by `intralinear.py`'s `_INTRALINEAR_CSS`, so each class stays independently
  stylable instead of colliding with `bracket_replacement`'s own `<i>` use)
  followed by a literal `<br/>`. CSS-only "same line as the verse number,
  wrap only after" tricks (`display:block`; `float:left`/`width:100%`) were
  tried first and both broke against the real e-Sword rendering engine —
  a trailing `<br/>` is what actually works reliably. MySword overrides
  this base default (via `_MySwordXrefMixin`) to render every header class
  via its own `<TS>...<Ts>` title tag instead, undifferentiated by class.
- `transform_english()` / `bracket_replacement` / `brace_replacement` —
  strip, keep, or restyle the BSB text's two independent translator-supplied-
  word markers: `[brackets]` (broadly supplied words — pronouns, articles,
  referents) and `{braces}` (English auxiliary/modal verbs implied by the
  source verb's own tense/mood, e.g. `{will}`, `{do}`, `{let}`). Also takes
  an `AlignedToken.par_class` (`TableComposer` only — the `Par` column's
  paragraph class in effect for that token, e.g. `pshdg` for a Psalm
  superscription, `selah` for a liturgical refrain) and wraps the English
  in a same-named `<span>` for the classes in `_ITALIC_PAR_CLASSES`, plus
  an `AlignedToken.is_red` (words of Christ, opt-in via `output.red_letter`
  in config.yaml) wrapped in `red_letter_tags` — each app's own native
  red-letter markup (e-Sword `<red>...</red>`, MySword `<FR>...<Fr>`) so
  the reader's own display toggle controls visibility, not a fixed CSS
  color — leaving any adjacent source-word/transliteration markup untouched.
- `Reference` / `parse_reference()` / `transform_reference()` /
  `render_crossref()` — parse a verse's cross-reference text (same plain
  `"Joh 1:1-5; Heb 11:1-3"` shape from both composers) into individual
  references and render each in this format's own link/tag syntax; a
  reference with no single verse target (a whole-chapter range or book
  span) either anchors to that range's first chapter while still
  displaying the full range as its label (MySword's `<RX>` tag, which
  supports a separate label/target), or falls back to plain non-linked
  text (e-Sword's `<ref>` tag, which doesn't)

All of the above must stay in sync with each other and with `css`/`verse_rules`.
The writer filters inputs (headers, notes, xrefs) before calling `render_verse()`
so disabled features never produce tags and their CSS rules are never exercised.

**`BibleWriter`** subclasses (`ESwordWriter`, `MySwordWriter`, `OSISWriter`) are
format-only: they manage the output file, schema, and any format-specific side
tables (e-Sword's `Notes` table, MySword's `Details` table). They contain no
rendering logic of their own, though e-Sword's `Notes`-table cross-reference
text is built by calling the injected `VerseFormatter`'s `transform_reference()`
per reference, same as the inline marker path.

---

## Extending

### Add a new verse style

1. Add a new `VerseFormatter` subclass with its own `render_verse()`, `css`,
   and (if MySword) `verse_rules` — in `verse_formatter/intralinear.py` or
   `verse_formatter/reverse_interlinear.py`, whichever mode it belongs to,
   or a new sibling module for an entirely new mode (either way, re-export
   it from `verse_formatter/__init__.py`).
2. Add the writer + formatter pair to `build_writers()` in `main.py`, and the
   mode to `FORMAT_MODES`.

### Add a new output format

1. Create a new writer module that subclasses `BibleWriter`.
2. Inject a `VerseFormatter` for rendering.
3. Register it in `build_writers()` and `FORMAT_MODES`, and in `ALL_FORMATS` if
   `--format all` should build it.

### Change how a format handles headings, supplied words, or cross-references

These are per-`VerseFormatter` overrides, not composer-level changes — both
composers feed the same raw shapes through `parse_headers()`/`parse_reference()`,
so a new format only needs to override the render/transform side:

- Headings: override `render_header()` (base default, used by e-Sword, skips
  `hdg`/`suphdg` to avoid doubling up with its own pericope display and
  renders `acrostic`/`ihdg`/`subhdg` inline in italics; MySword overrides it
  to render every class via its own `<TS>...<Ts>` tag instead); key off
  each segment's class
  (see `parse_headers()`'s docstring, or `_INLINE_HEADER_CLASSES`) for
  different policy or styling.
- Supplied words: set `bracket_replacement`/`brace_replacement` class vars,
  or override `transform_english()` directly for more control.
- Cross-references: override `transform_reference()` for this format's link
  syntax, and `render_crossref()` if the placement (inline vs. note table)
  needs more than "one call to `transform_reference()` per reference."

See `docs/TABLE_COMPOSER_STATUS.md` for the `TableComposer` pipeline's
current limitations and open questions.

---

## Devotional Modules

A separate pipeline, `heb_devotional/`, generates a Hebrew-calendar
reading-plan devotional module — e-Sword Daily Devotional (`.devi`),
e-Sword generic Book-format reference module (`.refi`), MySword
Journal-format reference book (`.bok.mybible`), MyBible dictionary module
(`.dictionary.SQLite3`) — from `data/parshat-<year>.json`
(the MJAA "Bible in a Year" reading plan: weekly Torah/Haftarah portions plus
daily OT/NT readings, keyed to Simchat Torah through Simchat Torah) and a
live [Hebcal](https://www.hebcal.com/) fetch, which supplies each week's real
Shabbat date, each holiday's specific date, the real Hebrew date for every
single day, and annotations for fasts, Rosh Chodesh, special Shabbatot, and
Yom Tov status.

This is unrelated to the main Bible-translation pipeline above — different
input data, different output cadence (once per Hebrew year, not per code
change) — so it isn't wired into `main.py`.

### Run

```bash
python -m heb_devotional.esword [hebrew_year]        # e-Sword .devi
python -m heb_devotional.esword_book [hebrew_year]   # e-Sword Book .refi
python -m heb_devotional.mysword [hebrew_year]       # MySword Journal .bok.mybible
python -m heb_devotional.mybible [hebrew_year]       # MyBible .dictionary.SQLite3, and its .mybible.zip
```

`hebrew_year` is the Hebrew year the cycle's Bereshit falls in — optional,
defaults to 5786. e-Sword needs `data/bsb_tables.db` (fills in real verse
ranges: its `<ref>` tag, unlike MySword's own bible link, doesn't resolve a
bare "book chapter" reference — see `utils/import_bsb_table.py`); MySword
and MyBible need no such lookup.

The reading plan comes from `data/parshat-<hebrew_year>.json`, falling back
to `data/parshat.json` (5786) when there isn't one. Before any dates are
assigned, `check_plan_fits_cycle()` checks that the plan's week count
matches the cycle's real number of weeks (51 in 5786, 55 in the leap year
5787), so a plan for the wrong year fails loudly instead of quietly
mis-dating every week after the first combined/split parsha.

### New year's plan

MJAA re-paces the daily readings every year, so each year gets its own
plan. The PDF has no text layer (outlined Illustrator export), so the
importer reads the web page instead:

1. Save https://mjaa.org/bible-in-a-year/ as HTML.
2. Check the page against that year's PDF and record every difference in
   `CORRECTIONS[<year>]` in `utils/import_mjaa_plan.py`, plus the PDF's
   `*Holiday Readings` box (which the page doesn't have). Where the PDF
   makes an unusual but deliberate choice, keep the PDF's version — the
   module should match what MJAA's readers have in hand. Only an outright
   erratum (5787: Ha'azinu printed as a repeat of the previous week's
   Torah portion) gets corrected, marked as a PDF erratum in
   `CORRECTIONS`, and reported to MJAA.
3. `python utils/import_mjaa_plan.py page.html <year>`, then add any new
   week names it warns about to `data/parashah_translations.json`.

### Package layout

- `heb_devotional/reading_plan.py` — everything format-agnostic: the Hebcal
  fetch, week/holiday date derivation, `build_day_entries()` (assigns every
  reading to its real calendar date), and reference resolution —
  `resolve_refs()` for e-Sword's chapter-by-chapter, verse-bounded `<ref>`
  tags (needs `bsb_tables.db`), `resolve_refs_simple()` for MySword's
  simpler links (no lookup needed, but a verse-less multi-chapter reference
  still splits one Reference per chapter — MySword misreads a bare
  `book.chapter-chapter` href as a verse range on the first chapter, not a
  second chapter).
- `heb_devotional/esword.py` — `.devi` rendering + SQLite writing.
  `Devotional` is keyed on Month/Day only (no year), so a leap Hebrew year's
  ~383-385 day cycle lands two different Gregorian dates on the same slot
  (e.g. Oct 15 2026 and Oct 15 2027) — those merge into one row, each
  section carrying its own date/weekday/hdate and a Gregorian-year `<h2>`
  when a slot actually merges more than one.
- `heb_devotional/esword_book.py` — e-Sword generic Book-format (`Details`
  + `Reference(Chapter, Content)`, `.refi`) rendering + SQLite writing, an
  alternative to `.devi` for apps where cross-row linking between
  Devotional entries isn't reliable. One `Reference` row per Gregorian
  month the cycle touches, `Chapter` built as `"<year>.<month>"` (e.g.
  `"2026.10"`) — a bare sortable key, not a readable label, since e-Sword's
  chapter-list/prev-next navigation orders strictly by the `Chapter`
  string itself (confirmed against real e-Sword Book modules, which number
  their own chapters `"0000. Preface"`, `"0001. Aaron"`, ... for the same
  reason) and a Simchat-Torah-to-Simchat-Torah cycle spans a Gregorian
  year boundary, where plain month names would sort wrong. The
  human-readable month name lives inside `Content` instead, as an `<h2>`
  (not `<h3>` — e-Sword renders `<h3>` unbolded, confirmed on-device).
  Each row's own `Content` holds that `<h2>`, then the month's calendar
  (Sunday-first table, `id="cal"`), then every covered day's reading in
  its own `id="d<day>"` subsection (`class="day-section"`, `min-height:
  100vh; width:100%; display:block` so consecutive days don't visually run
  together — the `width`/`display` are the same fix `esword.py`'s `.devi`
  needed on-device for e-Sword's tablet layout otherwise sizing a block to
  its content width and laying two side by side, see CHANGELOG) — calendar cells
  link down to their day (`href="#d<day>"`), each day section links back
  up to the calendar (`href="#cal"`). All of that stays inside one row's
  HTML, so it only ever needs a same-document `#anchor` to resolve, not a
  cross-row link — month-to-month navigation is left to e-Sword's own
  built-in chapter-list/prev-next UI instead. Each day's own heading
  spells out the full Gregorian date ("Sunday - 04 October 2026") rather
  than just weekday/Hebrew date — unlike `.devi`/MySword, nothing in
  e-Sword's own chrome shows which date a Book subsection belongs to, so
  the page has to say so itself. `html`/`body` get `scroll-snap-type:y
  mandatory` and every `.day-section` gets `scroll-snap-align:start` —
  **confirmed on-device**: manual (wheel/trackpad) scrolling now steps
  cleanly from one day to the next. No `scroll-behavior:smooth` — that was
  tried too, but made the calendar↔day anchor-link jumps glide instead of
  jump, which read as distracting rather than helpful, so it was dropped.
  Reuses `esword.py`'s `_ref_tags()` (bsb_tables.db-backed `<ref>` tags)
  and `mysword.py`'s annotation/calendar helpers (`_annotation_class`,
  `_day_class`, `_hebrew_dom`, `_add_lead_in_days`) rather than
  reimplementing them.
- `heb_devotional/mysword.py` — MySword Journal-format (`journal` table)
  rendering + SQLite writing. Every row id/title bakes in the Gregorian
  year, so the Month/Day collision above never happens here — Index →
  month page (a real calendar table, with prev/next links to adjacent
  months, and holiday/fast CSS classes on the relevant day cells) → day
  page (with prev/next-day links, skipping over any day the reading plan
  doesn't cover), navigated via MySword's own `#j <id>` journal links;
  bible references use `#b<book_num>.<chapter>.<verse>[&w=1]` anchors
  (`&w=1` is MySword's own documented "show the whole chapter in the
  popup" suffix, used for a bare chapter reference with no verse given).
  CSS lives once in `details.customcss` (e-Sword's `.devi` Details table
  has no such column, hence the per-row inline `<style>` there instead).
- `heb_devotional/mybible.py` — MyBible dictionary module. Uses the pages
  from `mysword.py`'s `build_pages()` and converts their links (`S:<topic>`,
  `B:<book> <chapter>:<verse>`), so the two versions can't drift apart. A
  dictionary because MyBible's reading plans hold only verse ranges, and a
  devotions module never appeared in the app (tried on-device).

### Data

- `data/parshat-<year>.json` (and `data/parshat.json`, 5786) — the
  reading plan itself: `{week_no, week, type: D|W|H, refs: [...], label?}`.
- `data/parashah_translations.json` — English translation of each parashah
  name, shown under the Hebrew heading.

---

## Transliteration Schemes

| Scheme         | Hebrew example  |
|----------------|-----------------|
| `brill_simple` | be·re·shít      |
| `sbl_simple`   | bereʾshit       |
| `sbl_academic` | bərēʾšîṯ        |
| `phonetic_dot` | beh·reh·SHEET   |

### Checking transliteration

Hebrew transliteration rules interact, and a fix in one place can break words
elsewhere. Four tools in `utils/` check it against the whole Old Testament.
All of them read macula-hebrew's TSV
(`macula-hebrew/WLC/tsv/macula-hebrew.tsv`) and take its path as their first
argument.

| Tool | Answers | Run it |
|------|---------|--------|
| `translit_snapshot.py` | What did my change move? | Before and after every change to `translit.py` |
| `compare_translit.py` | Does a stem disagree with an independent transliterator? | When working on a rule |
| `compare_translit.py --joined` | Does a whole *class* of word disagree? | Before a release |
| `check_bgdkpt.py` | Do our sheva readings contradict the pointing? | Before a release |

**Snapshot diff.** This is the main check while changing a rule. Run it on the
old code and on the new code, then diff the two outputs:

```bash
git checkout main   && python utils/translit_snapshot.py SRC before.tsv
git checkout BRANCH && python utils/translit_snapshot.py SRC after.tsv
diff before.tsv after.tsv
```

Read every changed word, or a sample of each kind of change if there are many.
Keep in mind that a diff only shows what a change *moved*. A bug that was in
the output all along shows up in neither file. The two audits below look for
those.

**Stem comparison.** `compare_translit.py [--all]` writes one row per Strong's
number, from Genesis or with `--all` the whole OT. Each row shows the word in
every scheme next to `bt_phonetic`, from the `biblical-transliteration`
package, which is written independently of ours. The `flag` column marks rows
where we and bt disagree on syllable count or stress. Prefixes and suffixes are
split off, so each row is the bare stem.

**The audits.** The stem comparison never sees a word with its prefixes
attached, which is how the modules show them. That is how `וּבְדֶרֶךְ` went out
as *uv·dé·rekh* in place of *u·vᵉ·dé·rekh*. The two audits read every distinct
*whole* word (about 53,000, accents ignored) and group what they flag into
patterns, so a whole class of error shows up as one line:

```bash
python utils/check_bgdkpt.py SRC out/bgdkpt.md
python utils/compare_translit.py --joined SRC out/compare.tsv   # writes out/compare_joined.md and .tsv
```

- **`check_bgdkpt.py`** uses the text's own pointing as the reference. A BGDKPT
  letter after a silent sheva takes dagesh lene; after a vocal sheva it
  doesn't. So a sheva we read as silent, followed by a soft BGDKPT letter, is
  a contradiction. Some contradictions are conventions, not bugs: the "sheva
  medium" of `מַלְכֵי` *mal·khé* and `אֶתְכֶם` *et·khém*, and the anomalous
  `שְׁתַּיִם`. A pattern key gives the kind of contradiction, the vowel before
  the sheva, where the sheva and the next letter fall (`stem`, `prefix>stem` or
  `stem>suffix`), and the stem's part of speech.
- **`compare_translit.py --joined`** compares whole words with bt. A key gives
  what differs (`ours fewer syllables`, `ours more syllables`, `stress`), the
  word's accents (`silluq`, `two-ordinary`, `divine-name`…), the kind of
  prefix, and whether there is a suffix. The accent class usually explains the
  disagreement: bt ignores pausal stress, picks the other of two accents, and
  has its own spelling of the divine name. The `.tsv` holds every flagged word
  for a closer look.

Each summary lists patterns by number of occurrences, each with its three most
frequent words. Patterns under 10 occurrences get one line each.

**The reviewed list.** Once you've looked at a pattern and decided it's fine
(or explained), add its key, copied exactly from the summary, to
`data/translit_reviewed.yaml`. Put it under the check that printed it (`compare`
or `bgdkpt`), with a verdict and the count at the time:

```yaml
bgdkpt:
  "silent+no-dagesh | after=patach | stem | stem=N":
    verdict: "sheva medium: segolate construct plurals (mal·khe)"
    count: 748
```

Later runs fold reviewed patterns to one line, so the summary leads with what
nobody has looked at yet. A reviewed pattern whose count rises by more than a
quarter plus ten comes back at the top marked **GREW**: a regression hiding
inside a class you'd already cleared. When a fix shrinks a pattern, lower its
count, so the next jump is measured from there.

---

## License

[CC BY-SA 4.0](http://creativecommons.org/licenses/by-sa/4.0/)

### Attribution

- **Berean Standard Bible**, 3rd printing (2026 text), Bible Hub — [bereanbible.com](https://bereanbible.com) — Public Domain
- **BSB Interlinear Tables** (`bsb_tables.tsv`, `TableComposer` data source — Option A above) © Bible Hub — [berean.bible/downloads.htm](https://berean.bible/downloads.htm) — CC BY-SA 4.0
- **Strong's Hebrew Dictionary** (`data/HebrewStrong.xml`, BTB-L1/L2 lemma transliteration) — [openscriptures/HebrewLexicon](https://github.com/openscriptures/HebrewLexicon) — Public Domain
- **Strong's Greek Dictionary** (`data/strongsgreek.xml`, BTB-L1/L2 lemma transliteration) — [morphgnt/strongs-dictionary-xml](https://github.com/morphgnt/strongs-dictionary-xml) — Public Domain
- **Macula Hebrew** (`AlignmentComposer` data source — Option B above) © Clear Bible / unfoldingWord — [github.com/Clear-Bible/macula-hebrew](https://github.com/Clear-Bible/macula-hebrew) — CC BY 4.0
- **Macula Greek** (`AlignmentComposer` data source — Option B above) © Clear Bible / unfoldingWord — [github.com/Clear-Bible/macula-greek](https://github.com/Clear-Bible/macula-greek) — CC BY 4.0
- **Clear Bible Alignments** (`AlignmentComposer` data source — Option B above) © Clear Bible — [github.com/Clear-Bible/Alignments](https://github.com/Clear-Bible/Alignments) — CC BY 4.0
