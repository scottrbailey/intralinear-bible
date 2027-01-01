"""
import_bsb_table.py

One-time import: parse bsb_tables.tsv into a normalized SQLite `tokens`
table for TableComposer to read at pipeline run time.

bsb_tables.tsv has two columns both literally named "Parsing" (short code
and full description) and one header with embedded spaces (" BSB version
"). csv.DictReader collapses duplicate header names to the last one seen —
confirmed empirically to silently drop the short-code column — so this
module indexes columns positionally instead of trusting header text. That
also means it doesn't care what the file's header row actually says, so
there's no need to edit it.

See docs/DEVELOPMENT.md for the schema/gloss_type rationale — this was
worked out against the real file, not guessed.

Usage:
    python utils/import_bsb_table.py [--source FILE] [--output FILE] [--skip-lemmas]

The output database is recreated from scratch, so this also rebuilds its
strongs_lemma table (utils/import_lemma_table.py) afterwards -- otherwise
L1/L2 lose their lemma lines. --skip-lemmas leaves that table out.
"""

import argparse
import csv
import json
import re
import sqlite3
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import hebrew_morph  # noqa: E402

DEFAULT_SOURCE = ROOT / "local" / "bsb_tables.tsv"
DEFAULT_OUTPUT = ROOT / "data" / "bsb_tables.db"
BOOKS_DB       = ROOT / "data" / "books.db"
RMAC_JSON      = ROOT / "data" / "rmac.json"

# Full English book name, as cited in bsb_tables.tsv's VerseId column
# (e.g. "Genesis 1:1", "1 Samuel 3:2") -> OSIS book id, in canonical order.
# This is a BSB-citation-format quirk, not a general fact about books, so
# it stays local to this import script rather than living in data/books.db
# (which is shared pipeline-wide infrastructure). Can't be derived live from
# biblelib either: biblelib's own .name differs from the file in exactly two
# places ("Psalms" vs the file's "Psalm", "Song of Songs" vs "Song of
# Solomon") — verified against the actual file: exactly these 66 names, in
# exactly this order, appear as VerseId prefixes.
_FULL_NAMES_IN_CANONICAL_ORDER = [
    'Genesis', 'Exodus', 'Leviticus', 'Numbers', 'Deuteronomy',
    'Joshua', 'Judges', 'Ruth', '1 Samuel', '2 Samuel',
    '1 Kings', '2 Kings', '1 Chronicles', '2 Chronicles', 'Ezra',
    'Nehemiah', 'Esther', 'Job', 'Psalm', 'Proverbs',
    'Ecclesiastes', 'Song of Solomon', 'Isaiah', 'Jeremiah', 'Lamentations',
    'Ezekiel', 'Daniel', 'Hosea', 'Joel', 'Amos',
    'Obadiah', 'Jonah', 'Micah', 'Nahum', 'Habakkuk',
    'Zephaniah', 'Haggai', 'Zechariah', 'Malachi', 'Matthew',
    'Mark', 'Luke', 'John', 'Acts', 'Romans',
    '1 Corinthians', '2 Corinthians', 'Galatians', 'Ephesians', 'Philippians',
    'Colossians', '1 Thessalonians', '2 Thessalonians', '1 Timothy', '2 Timothy',
    'Titus', 'Philemon', 'Hebrews', 'James', '1 Peter',
    '2 Peter', '1 John', '2 John', '3 John', 'Jude',
    'Revelation',
]
# The full books table (all 66 rows, unfiltered) gets copied verbatim into
# bsb_tables.db's own `books` table below — so a query against bsb_tables.db
# alone (e.g. "just the OT" or "the first 15 books") doesn't need a second
# connection to data/books.db just to get testament/canon_order.
with sqlite3.connect(BOOKS_DB) as _conn:
    _BOOKS_ROWS = _conn.execute(
        "SELECT usx_code, osis_id, display_abbrev, usfm_number, testament, "
        "canon_order FROM books ORDER BY canon_order").fetchall()
    _osis_in_canon_order = [r[1] for r in _BOOKS_ROWS]
    _OSIS_TO_ABBREV = {r[1]: r[2] for r in _BOOKS_ROWS}
FULL_NAME_TO_OSIS = dict(zip(_FULL_NAMES_IN_CANONICAL_ORDER, _osis_in_canon_order))

# ------------------------------------------------------------- column layout

COL_HEB_SORT      = 0
COL_GRK_SORT      = 1
COL_BSB_SORT      = 2
COL_VERSE_NUM     = 3
COL_LANGUAGE      = 4
COL_SOURCE_TEXT   = 5
# COL 6 is the apparatus-annotated WLC/Nestle text ({TR} etc.) — deliberately
# not modeled; see DEVELOPMENT.md.
COL_TRANSLIT      = 7
COL_PARSING_SHORT = 8
COL_PARSING_FULL  = 9
COL_STR_HEB       = 10
COL_STR_GRK       = 11
COL_VERSE_ID      = 12
COL_HDG           = 13
COL_CROSSREF      = 14
COL_PAR           = 15
COL_SPACE         = 16
COL_BEGQ          = 17
COL_BSB_VERSION   = 18
COL_PNC           = 19
COL_ENDQ          = 20
COL_FOOTNOTES     = 21
COL_END_TEXT      = 22

_LANGUAGE_MAP = {'Hebrew': 'H', 'Aramaic': 'A', 'Greek': 'G'}
_VERSE_ID_RE  = re.compile(r'^(.+?)\s+(\d+):(\d+)$')

# BegQ occasionally holds the source website's own verse-number anchor
# markup instead of a real opening quote mark — confirmed as exactly one
# literal value, '<span class=|reftext|><a href=|#|><b>1</b></a></span>',
# across all 116 occurrences, always on a psalm's first content verse (the
# explicit "1" the site shows when the psalm's superscription itself isn't
# counted as verse 1). Not real quote content; stripped rather than glued
# onto the token's assembled text as literal HTML (e.g. Psalm 121:1).
_REFTEXT_MARKER_RE = re.compile(r'<span class=\|reftext\|>.*?</span>')


def _strip_reftext_marker(value: str | None) -> str | None:
    if not value:
        return value
    cleaned = _REFTEXT_MARKER_RE.sub('', value).strip()
    return cleaned or None

# Verse numbers in the 28 footnotes that quote whole verses (Genesis 11:13:
# "<span class=|fnv|>12</span>When Arphaxad..."). The class is the website's
# own; without its stylesheet the number runs into the text.
_FOOTNOTE_VERSE_RE = re.compile(r'<span class=\|fnv\|>(.*?)</span>')


def _superscript_verse_numbers(footnote: str | None) -> str | None:
    return _FOOTNOTE_VERSE_RE.sub(r'<sup>\1</sup>', footnote) if footnote else None


# The BSB version column has occasional typographical inconsistencies of its
# own — e.g. Exodus 12:42's "[is to be a vigil ]" (space before the closing
# bracket), Leviticus 1:17's "[ the bird ]" (space after the opening one
# too), and Leviticus 7:9's "Likewise , every" (space before the comma).
# Not a pipeline bug, just the source data; cleaned up on the way in.
_SPACE_BEFORE_PUNCT_RE = re.compile(r'\s+([,.;:!?)\]’”])')
_SPACE_AFTER_OPEN_RE = re.compile(r'([(\[])\s+')
_INTERNAL_WHITESPACE_RE = re.compile(r'\s{2,}')


# Paragraph markup in the middle of a cell, where the next line of poetry or
# of a list starts within one word's translation: "words <p class=|indent2|>and
# kind" (Psalm 145:13), twice in Deuteronomy 32:43, once in 1 Chronicles 1:17.
# The Par column can't say that, and there's no line to break in an interlinear.
_CELL_MARKUP_RE = re.compile(r'<[^>]+>')


def _normalize_english(text: str) -> str:
    text = _CELL_MARKUP_RE.sub(' ', text).strip()
    text = _SPACE_BEFORE_PUNCT_RE.sub(r'\1', text)
    text = _SPACE_AFTER_OPEN_RE.sub(r'\1', text)
    return _INTERNAL_WHITESPACE_RE.sub(' ', text)


# Eleven rows carry the properly-spaced ". . ." continuation marker glued to
# real content in the same cell, e.g. Numbers 26:18's raw BSB version is
# " . . . 40,500 " — not the exact-match ". . ." that gets classified as a
# continuation row, so it falls through to plain text with the marker still
# embedded. Confirmed against the actual published BSB text row by row: these
# eleven have no ellipsis in the real text (the marker is a leftover
# artifact, not content) and should just become their trailing content
# ("40,500"). Ephesians 3:14 looks similar at a glance but is NOT one of
# these — its raw value is " ... for this reason " (a bare, unspaced "...",
# a completely different string), and it genuinely does have an ellipsis in
# the published text (Paul's sentence resuming after the digression since
# 3:1), so it's deliberately excluded and left untouched.
#
# This has to run *before* _normalize_english(): that function's
# space-before-punctuation cleanup would otherwise match the spaces inside
# ". . ." too (each "space then period" looks identical to "word ." needing
# its space removed) and mangle the marker into "..." instead of stripping
# it — which is exactly how this was first miscategorized as a bare-ellipsis
# bug instead of a leftover-marker bug.
#
# Keyed by bsb_sort since that's this file's own stable identifier; if
# bsb_tables.tsv is ever refreshed, re-verify this list rather than trusting
# it blindly.
_ELLIPSIS_ARTIFACT_BSB_SORTS = {
    106223, 106302, 106356, 106397, 106531,  # Numbers 26 census verses
    106590, 106672, 106712, 106786, 106841,
    638979,  # John 21:7
}
_SPACED_ELLIPSIS_PREFIX_RE = re.compile(r'^\.\s*\.\s*\.\s*')


_STRAY_VVV_RE = re.compile(r'\bvvv\b\s*')


def _strip_ellipsis_artifact(bsb_sort: int, text: str) -> str:
    if bsb_sort in _ELLIPSIS_ARTIFACT_BSB_SORTS:
        return _SPACED_ELLIPSIS_PREFIX_RE.sub('', text)
    return text

# heading and crossref are verse-level facts, not token-level ones — moved
# to their own `verses` table rather than living on whichever token happens
# to be first in bsb_sort order (that "first" token isn't meaningful once
# source_sort ordering is used, e.g. forward interlinear). Verified against
# the real file: all 1328 non-null Crossref values sit on the verse's first
# bsb_sort row with zero exceptions once 3 known mis-column rows are
# corrected — those 3 (BSB Sort 392396, 457348, 560983) hold Par-shaped
# content ("<p class=|...|>") instead of a real cross-reference
# ("<br /><span class=|cross|>..."), and belong on that token's own
# par_class, not on the verse's crossref.
_CROSSREF_MISFILED_PREFIX = '<p class='

# The raw Crossref cell is HTML: '<br /><span class=|cross|>(<a href
# =|../john/1.htm|>John 1:1–5</a>; <a href =|../hebrews/11.htm|>Hebrews
# 1:1-3</a>)</span>' — pull out each <a> tag's label text and convert it to
# the same plain "Joh 1:1-5; Heb 11:1-3" shape AlignmentComposer's own
# bsb_xrefs.json already uses, so TableComposer needs no special-casing to
# feed VerseFormatter.render_crossref(). Verified against all 2,033 <a>
# labels across the file's 1,325 cross-reference cells: every one parses as
# either a normal book/chapter:verse[-verse] reference (2,028, including one
# cross-chapter range, "1 Chronicles 15:29–16:3"), a whole-chapter range with
# no verse (4: "Genesis 4–9", "Genesis 15–22", "Genesis 27–50", "Exodus
# 2–15"), or a book-only span (1: "Joshua–Malachi") — zero unparseable
# labels, zero unknown book names.
_XREF_LABEL_RE      = re.compile(r'<a[^>]*>([^<]+)</a>')
_XREF_VERSE_RE      = re.compile(r'^(.+?)\s+(\d+):(\d+)(?:-(?:(\d+):)?(\d+))?$')
_XREF_CHAP_RANGE_RE = re.compile(r'^(.+?)\s+(\d+)-(\d+)$')
_XREF_BOOK_SPAN_RE  = re.compile(r'^(.+?)-(.+)$')


def _abbrev_book(full_name: str) -> str | None:
    osis = FULL_NAME_TO_OSIS.get(full_name)
    return _OSIS_TO_ABBREV.get(osis) if osis else None


def _convert_xref_label(label: str) -> str:
    """One <a> tag's label text ("John 1:1–5", "Genesis 4–9", "Joshua–
    Malachi") -> our abbreviated plain-text shape ("Joh 1:1-5", "Gen 4-9",
    "Jos-Mal"). Falls back to the original label, verbatim, if a book name
    doesn't resolve — defensive only; not expected given the verification
    above.
    """
    label = label.replace('–', '-').strip()

    m = _XREF_VERSE_RE.match(label)
    if m:
        book, chap, verse, end_chap, end_verse = m.groups()
        abbrev = _abbrev_book(book)
        if abbrev:
            ref = f"{abbrev} {chap}:{verse}"
            if end_verse:
                ref += f"-{end_chap}:{end_verse}" if end_chap else f"-{end_verse}"
            return ref

    m = _XREF_CHAP_RANGE_RE.match(label)
    if m:
        book, chap, end_chap = m.groups()
        abbrev = _abbrev_book(book)
        if abbrev:
            return f"{abbrev} {chap}-{end_chap}"

    m = _XREF_BOOK_SPAN_RE.match(label)
    if m:
        book1, book2 = m.groups()
        a1, a2 = _abbrev_book(book1), _abbrev_book(book2)
        if a1 and a2:
            return f"{a1}-{a2}"

    return label


def _parse_crossref_cell(raw: str) -> str | None:
    labels = _XREF_LABEL_RE.findall(raw)
    if not labels:
        return None
    return '; '.join(_convert_xref_label(lbl) for lbl in labels)

# BSB's own Parsing (short) column already matches RMAC one-for-one for every
# non-verb Hebrew/Greek category (nouns, adjectives, articles, prepositions,
# pronouns, numbers) and for the great majority of Greek verb forms — just
# not case-for-case, and RMAC spells the ambiguous middle/passive slash as a
# hyphen (`V-PIM/P-1P` -> `V-PIM-P-1P`). Hebrew verbs, and the few Hebrew
# codes too long to use as tags, get the short keys in hebrew_morph.py.
#
# A compound Parsing value (a fused Hebrew word carrying more than one
# morpheme, joined with " | ", e.g. `Prep-b | N-fs`, sometimes with several
# stacked prefixes comma-separated within one slot, e.g.
# `Conj-w, Prep-l, Art | N-ms`) is resolved segment-by-segment and stored
# pipe-delimited (`PREP-B|N-FS`) so the verse renderer can split it back
# apart and emit one linked <tvm> per morpheme.
#
# A trailing bare pronominal-suffix segment (`2ms`, `3fs`...) is fused onto
# the *stem's own* code with a hyphen where the dictionary has that entry
# (`N-fsc | 3ms` -> `N-FSC-3MS`, `Prep | 3ms` -> `PREP-3MS`), and is its own
# key where it doesn't (`Interjection | 1cs` -> `INJ|1CS`) or the stem is a
# verb (`V-Qal-Perf-3ms | 1cs` -> `V-QP-3MS|1CS`).
#
# Every code returned has an entry in the dictionary utils/build_rmac_module.py
# builds. A value with any segment that hasn't is left NULL rather than
# partly tagged, and import_bsb_table() lists it.
with open(RMAC_JSON, encoding='utf-8') as _f:
    _DICTIONARY_CODES = frozenset(hebrew_morph.build_dictionary(json.load(_f)))

# A rare variant-form suffix carries a trailing digit or letter BSB's own
# data doesn't explain (`2fs2`, `1cse`) -- resolved as the base form.
_SUFFIX_PRONOUN_RE = re.compile(r'^([1-3][a-z]{2})[a-z0-9]?$', re.IGNORECASE)

# Hebrew's directional *he* ("to Egypt", "northward") looks like a "her"
# suffix, so BSB tags it `3fs` too. Checked against every such word:
# - a place name's suffix always matches the name's own gender and number,
#   which a possessor's wouldn't ("toward Gerar", never "her Gerar");
# - a common noun has it without being construct, as a real suffix requires.
#   Only the dot in the he of Isaiah 45:6 (*mimma'aravah*) makes one a "her";
# - an adverb's can only be told by the word: *shammah*, *ma'lah* and *qedmah*
#   have it, *enennah* and *sevivoteha* have a real suffix.
_ABSOLUTE_NOUN_RE = re.compile(r'^N-[MFC][SPD]$')
_DIRECTIONAL_ADVERBS = frozenset({'8033', '4605', '6924'})
# *Adenah*, "still" (Ecclesiastes 4:2), is a contraction with neither.
_ADVERBS_WITHOUT_SUFFIX = frozenset({'5728'})
_HE_WITH_MAPPIQ = '\u05d4\u05bc'
_CANTILLATION_RE = re.compile('[\u0591-\u05af\u05bd]')


def _has_directional_he(stem: str, suffix: str, source_text: str, strongs: str) -> bool:
    """Whether what BSB calls a 3rd person suffix on a noun or adverb is
    really a directional (or, in poetry, paragogic) he."""
    if stem.startswith('N-PROPER-'):
        return suffix == '3' + stem.removeprefix('N-PROPER-')
    if suffix != '3FS':
        return False
    if stem == 'ADV':
        return strongs in _DIRECTIONAL_ADVERBS
    text = _CANTILLATION_RE.sub('', unicodedata.normalize('NFD', source_text))
    return bool(_ABSOLUTE_NOUN_RE.match(stem)) and _HE_WITH_MAPPIQ not in text[-3:]


def _resolve_code(code: str | None) -> str | None:
    return code if code in _DICTIONARY_CODES else None


def _resolve_segment(segment: str) -> str | None:
    if hebrew_morph.is_hebrew_verb(segment):
        return hebrew_morph.verb_key(segment)
    code = segment.upper().replace('/', '-')
    return _resolve_code(hebrew_morph.PREFIXES.get(code) or hebrew_morph.shorten(code))


def _resolve_morph(parsing_short: str | None, source_text: str = '',
                   strongs: str | None = None) -> str | None:
    """Pipe-delimited dictionary codes for one Parsing (short) value, or
    None if it's blank or any part of it has no entry. The word itself and
    its Strong's number tell a directional he from a "her" suffix."""
    if not parsing_short:
        return None
    groups = [g.strip() for g in parsing_short.split('|') if g.strip()]
    if not groups:
        return None

    # Paragogic nun ("Pn") is an emphatic/energic marker on some imperfect
    # 2nd/3rd plural forms -- no RMAC morpheme of its own, so it's dropped
    # rather than treated as an unresolvable suffix. It can appear alone
    # (`V-Qal-Imperf-3mp | Pn`) or alongside a real object suffix
    # (`V-Piel-Imperf-3mp | 1cs, Pn`).
    if len(groups) >= 2:
        last_items = [x.strip() for x in groups[-1].split(',')]
        if any(x.upper() == 'PN' for x in last_items):
            remaining = [x for x in last_items if x.upper() != 'PN']
            if remaining:
                groups[-1] = ', '.join(remaining)
            else:
                groups.pop()

    suffix = None
    if len(groups) >= 2 and (m := _SUFFIX_PRONOUN_RE.match(groups[-1])):
        suffix = m.group(1).upper()
        groups.pop()

    segments = [s.strip() for group in groups for s in group.split(',') if s.strip()]
    if not segments:
        return None

    stem = segments[-1]
    codes = [_resolve_segment(s) for s in segments[:-1]]

    stem_upper = stem.upper().replace('/', '-')
    if suffix is None:
        codes.append(_resolve_segment(stem))
    elif stem_upper == 'ADV' and strongs in _ADVERBS_WITHOUT_SUFFIX:
        codes.append(_resolve_segment(stem))
    elif _has_directional_he(stem_upper, suffix, source_text, strongs or ''):
        codes += [_resolve_segment(stem), _resolve_code('DIR')]
    else:
        # A verb's suffix stays apart: it's the object of most forms, but the
        # subject or possessor of an infinitive or participle.
        fused = (None if hebrew_morph.is_hebrew_verb(stem) else
                 _resolve_code(hebrew_morph.shorten(f'{stem_upper}-{suffix}')))
        codes += [fused] if fused else [_resolve_segment(stem), _resolve_code(suffix)]

    if any(code is None for code in codes):
        return None
    return '|'.join(codes)


def _tag_compound_names(conn: sqlite3.Connection) -> int:
    """Tag the untagged leading words of a compound name (`Tubal` in
    Tubal-cain) NP, and return how many were.

    BSB leaves those words' Parsing blank. One counts as part of a name only
    if the next Hebrew word in the verse is a proper noun, or is itself such
    a word (Maher-shalal-hash-baz) -- hence working back from the verse end.
    """
    rows = conn.execute(
        "SELECT bsb_sort, verse_id, parsing_short, morph FROM tokens "
        "WHERE language IN ('H', 'A') ORDER BY verse_id DESC, source_sort DESC")
    found = []
    next_verse, next_is_name = None, False
    for bsb_sort, verse_id, parsing, morph in rows:
        if parsing and parsing.strip():
            is_name = 'n-proper' in parsing.lower()
        else:
            is_name = morph is None and verse_id == next_verse and next_is_name
            if is_name:
                found.append((bsb_sort,))
        next_verse, next_is_name = verse_id, is_name
    conn.executemany("UPDATE tokens SET morph = 'NP' WHERE bsb_sort = ?", found)
    return len(found)


def _codes_in_both_languages(conn: sqlite3.Connection) -> set[str]:
    """Codes on Hebrew and Greek words alike, besides those whose entry suits
    both. Each needs a Hebrew key of its own."""
    used: dict[bool, set[str]] = {True: set(), False: set()}
    for is_greek, morph in conn.execute(
            "SELECT DISTINCT language = 'G', morph FROM tokens WHERE morph IS NOT NULL"):
        used[bool(is_greek)].update(morph.split('|'))
    return (used[True] & used[False]) - hebrew_morph.SHARED_CODES


def _untagged_words(conn: sqlite3.Connection) -> list[tuple[str, int, str, int]]:
    """(Parsing value, how many words, first reference, its bsb_sort) for every word that
    ended up with no morphology tag, most frequent first."""
    return conn.execute(
        "SELECT COALESCE(NULLIF(TRIM(t.parsing_short), ''), '(blank)') AS parsing, "
        "       COUNT(*), v.book || ' ' || v.chapter || ':' || v.verse, "
        "       MIN(t.bsb_sort) "       # SQLite takes the bare columns from this row
        "FROM tokens t JOIN verses v USING (verse_id) "
        "WHERE t.morph IS NULL GROUP BY parsing ORDER BY COUNT(*) DESC, parsing"
    ).fetchall()


_INSERT_COLUMNS = [
    'bsb_sort', 'verse_id', 'source_sort', 'language',
    'source_text', 'translit', 'strongs', 'parsing_short', 'parsing_full',
    'morph', 'gloss_type', 'english', 'parent_id',
    'beg_quote', 'end_quote', 'punctuation', 'space',
    'suffix_html', 'par_class', 'footnote',
]

DDL = """
CREATE TABLE books (
    usx_code       TEXT PRIMARY KEY,   -- 'GEN', 'MAT', ... (biblelib's own dict key)
    osis_id        TEXT UNIQUE NOT NULL,
    display_abbrev TEXT NOT NULL,      -- 'Gen', 'Mat', '1Co', ... (TSK_ABBREV convention)
    usfm_number    INTEGER NOT NULL,
    testament      TEXT NOT NULL CHECK(testament IN ('OT','NT')),
    canon_order    INTEGER NOT NULL UNIQUE
);

CREATE TABLE verses (
    verse_id INTEGER PRIMARY KEY,  -- bsb_tables.tsv's own "Verse" column
    book     TEXT NOT NULL REFERENCES books(osis_id),
    chapter  INTEGER NOT NULL,
    verse    INTEGER NOT NULL,
    heading  TEXT,
    crossref TEXT
);
CREATE INDEX verses_book ON verses (book, verse_id);

-- One row per book/chapter, populated once from verses (see
-- import_bsb_table()'s post-processing step) rather than every consumer
-- re-running SELECT MAX(verse) ... GROUP BY book, chapter for itself --
-- e.g. utils/build_heb_devotional_esword.py needs a chapter's real verse
-- count to turn a bare "book chapter" reference into the verse range
-- e-Sword's <ref> tag actually requires.
CREATE TABLE chapters (
    book        TEXT NOT NULL REFERENCES books(osis_id),
    chapter     INTEGER NOT NULL,
    verse_count INTEGER NOT NULL,
    PRIMARY KEY (book, chapter)
);

CREATE TABLE tokens (
    bsb_sort      INTEGER PRIMARY KEY,
    verse_id      INTEGER NOT NULL REFERENCES verses(verse_id),
    source_sort   REAL NOT NULL,
    language      TEXT NOT NULL CHECK(language IN ('H','A','G')),
    source_text   TEXT NOT NULL,
    translit      TEXT,
    strongs       TEXT,
    parsing_short TEXT,
    parsing_full  TEXT,
    morph         TEXT,  -- pipe-delimited RMAC/hebrew_morph codes, NULL where any part has no dictionary entry (see _resolve_morph)
    gloss_type    TEXT NOT NULL
                  CHECK(gloss_type IN ('text','untranslated',
                                       'continuation_after','continuation_before')),
    english       TEXT,
    parent_id     INTEGER REFERENCES tokens(bsb_sort),
    beg_quote     TEXT,
    end_quote     TEXT,
    punctuation   TEXT,
    space         TEXT,
    suffix_html   TEXT,
    par_class     TEXT,
    footnote      TEXT
);
CREATE INDEX tokens_verse      ON tokens (verse_id, bsb_sort);
CREATE INDEX tokens_source_sort ON tokens (source_sort);
"""

_INSERT_SQL = (
    "INSERT INTO tokens (" + ", ".join(_INSERT_COLUMNS) + ") VALUES ("
    + ", ".join("?" for _ in _INSERT_COLUMNS) + ")"
)
_INSERT_VERSE_SQL = "INSERT INTO verses (verse_id, book, chapter, verse, heading, crossref) VALUES (?, ?, ?, ?, ?, ?)"
_INSERT_BOOKS_SQL = (
    "INSERT INTO books (usx_code, osis_id, display_abbrev, usfm_number, "
    "testament, canon_order) VALUES (?, ?, ?, ?, ?, ?)"
)


def import_bsb_table(tsv_path: Path, db_path: Path, batch_size: int = 5000) -> None:
    """Parse bsb_tables.tsv into a fresh SQLite database at db_path.

    Single forward pass over the file (already in bsb_sort order). Rows with
    gloss_type 'continuation_before' ("vvv") are buffered until the next
    'text'/'untranslated' owner is found; rows with gloss_type
    'continuation_after' (". . .") resolve immediately against the current
    owner — except when a vvv buffer is already open, in which case the
    ". . ." is actually part of that same forward-looking group (confirmed
    against 7 real cases in the file where "vvv" is immediately followed by
    ". . ." with no owner between them).
    """
    db_path = Path(db_path)
    if db_path.exists():
        db_path.unlink()
    conn = sqlite3.connect(db_path)
    conn.executescript(DDL)
    cur = conn.cursor()
    cur.executemany(_INSERT_BOOKS_SQL, _BOOKS_ROWS)

    batch: list = []

    def flush():
        if batch:
            cur.executemany(_INSERT_SQL, batch)
            batch.clear()

    def row_tuple(params: dict) -> tuple:
        return tuple(params[c] for c in _INSERT_COLUMNS)

    pending_vvv: list = []
    current_owner_bsb_sort = None
    verse_id = None
    prev_verse_col = None
    discarded_at_boundary = 0
    misfiled_crossref_count = 0
    row_count = 0

    with open(tsv_path, encoding='utf-8', newline='') as f:
        reader = csv.reader(f, delimiter='\t')
        next(reader)  # header — not inspected; see module docstring

        for cols in reader:
            src_text = cols[COL_SOURCE_TEXT].strip()
            if not src_text:
                discarded_at_boundary += len(pending_vvv)
                pending_vvv = []
                current_owner_bsb_sort = None
                continue

            verse_col   = cols[COL_VERSE_NUM].strip()
            par_correction = None
            if verse_col != prev_verse_col:
                prev_verse_col = verse_col
                verse_id = int(verse_col)
                vid = cols[COL_VERSE_ID].strip()
                if vid:
                    m = _VERSE_ID_RE.match(vid)
                    book_name, chap_s, verse_s = m.groups()
                    book, chapter, verse = FULL_NAME_TO_OSIS[book_name], int(chap_s), int(verse_s)

                    heading  = cols[COL_HDG] or None
                    crossref = cols[COL_CROSSREF] or None
                    if crossref and crossref.startswith(_CROSSREF_MISFILED_PREFIX):
                        # Par-shaped content sitting in the Crossref column —
                        # redirect it onto this row's own par_class instead.
                        par_correction = crossref
                        crossref = None
                        misfiled_crossref_count += 1
                    elif crossref:
                        crossref = _parse_crossref_cell(crossref)
                    cur.execute(_INSERT_VERSE_SQL, (verse_id, book, chapter, verse, heading, crossref))
                discarded_at_boundary += len(pending_vvv)
                pending_vvv = []
                current_owner_bsb_sort = None

            language = _LANGUAGE_MAP.get(cols[COL_LANGUAGE])
            if language is None:
                continue  # stray/garbage Language value; only seen paired with blank source text

            bsb_sort    = int(cols[COL_BSB_SORT])
            source_sort = float(cols[COL_GRK_SORT]) if language == 'G' else float(cols[COL_HEB_SORT])
            strongs     = (cols[COL_STR_GRK] if language == 'G' else cols[COL_STR_HEB]).strip() or None

            bsb_version = cols[COL_BSB_VERSION].strip()
            extra_punctuation = None
            # Luke 9:33 ("( vvv") and Acts 4:36 ("(vvv") have the opening
            # parenthesis in with the marker instead of in the begQ column.
            beg_quote = _strip_reftext_marker(cols[COL_BEGQ] or None)
            if bsb_version.replace(' ', '') == '(vvv':
                bsb_version, beg_quote = 'vvv', f"{beg_quote or ''}("
            elif bsb_version != 'vvv':
                # Genesis 35:18's "vvv him": a marker left in a cell that has
                # its own translation, so there is nothing to continue.
                bsb_version = _STRAY_VVV_RE.sub('', bsb_version)
            if bsb_version == '-':
                gloss_type, english = 'untranslated', None
            elif bsb_version == '. . .':
                gloss_type, english = 'continuation_after', None
            elif bsb_version == 'vvv':
                gloss_type, english = 'continuation_before', None
            else:
                bsb_version = _strip_ellipsis_artifact(bsb_sort, bsb_version)
                english = _normalize_english(bsb_version)
                if english and not any(c.isalnum() for c in english):
                    # John 21:7's stripped residue is bare ")" -- pure
                    # punctuation with no translated content. Left in
                    # `english`, TableComposer's merge routing (which only
                    # looks at the punctuation/end_quote *fields*, not raw
                    # text) wouldn't know to attach it to the previous word;
                    # moving it to `punctuation` lets that logic work as designed.
                    gloss_type, english, extra_punctuation = 'untranslated', None, english
                else:
                    gloss_type = 'text'

            params = dict(
                bsb_sort=bsb_sort, verse_id=verse_id,
                source_sort=source_sort, language=language,
                source_text=cols[COL_SOURCE_TEXT],
                translit=cols[COL_TRANSLIT] or None,
                strongs=strongs,
                parsing_short=cols[COL_PARSING_SHORT] or None,
                parsing_full=cols[COL_PARSING_FULL] or None,
                morph=_resolve_morph(cols[COL_PARSING_SHORT], cols[COL_SOURCE_TEXT], strongs),
                gloss_type=gloss_type,
                english=english,
                parent_id=None,
                beg_quote=beg_quote,
                end_quote=cols[COL_ENDQ] or None,
                punctuation=extra_punctuation or cols[COL_PNC] or None,
                space=cols[COL_SPACE] or None,
                suffix_html=cols[COL_END_TEXT] or None,
                par_class=par_correction or cols[COL_PAR] or None,
                footnote=_superscript_verse_numbers(cols[COL_FOOTNOTES]),
            )

            if gloss_type in ('text', 'untranslated'):
                for pending in pending_vvv:
                    pending['parent_id'] = bsb_sort
                    batch.append(row_tuple(pending))
                pending_vvv = []
                current_owner_bsb_sort = bsb_sort
                batch.append(row_tuple(params))
            elif gloss_type == 'continuation_before':
                pending_vvv.append(params)
            elif gloss_type == 'continuation_after':
                if pending_vvv:
                    pending_vvv.append(params)
                else:
                    params['parent_id'] = current_owner_bsb_sort
                    batch.append(row_tuple(params))

            row_count += 1
            if len(batch) >= batch_size:
                flush()

        discarded_at_boundary += len(pending_vvv)  # trailing, at EOF

    flush()
    conn.execute(
        "INSERT INTO chapters (book, chapter, verse_count) "
        "SELECT book, chapter, MAX(verse) FROM verses GROUP BY book, chapter"
    )
    name_parts = _tag_compound_names(conn)
    untagged = _untagged_words(conn)
    ambiguous = _codes_in_both_languages(conn)
    conn.commit()
    conn.close()

    print(f"Imported {row_count:,} rows from {tsv_path.name} to {db_path}")
    print(f"Copied {len(_BOOKS_ROWS)} books from {BOOKS_DB.name} into {db_path.name}'s own books table")
    if misfiled_crossref_count:
        print(f"Redirected {misfiled_crossref_count} misfiled Crossref value(s) "
              f"(Par-shaped content) onto their own token's par_class.")
    if name_parts:
        print(f"Tagged {name_parts} leading word(s) of compound names as NP.")
    if untagged:
        print(f"No morphology tag for {sum(n for _, n, *_ in untagged)} word(s):")
        for parsing, count, first_ref, _ in untagged:
            print(f"    {count:>5}  {parsing}  (first: {first_ref})")
    if ambiguous:
        print(f"Warning: Hebrew and Greek words share the morphology code(s) "
              f"{', '.join(sorted(ambiguous))} — give the Hebrew its own in hebrew_morph.py.")
    if discarded_at_boundary:
        print(f"Warning: {discarded_at_boundary} 'vvv' row(s) discarded unresolved "
              f"at a verse/blank-row boundary — unexpected, worth investigating.")


def rebuild_lemma_table(db_path: Path) -> None:
    """Re-add strongs_lemma to a freshly imported database, using
    import_lemma_table.py's default lexicons and transliteration config.
    import_bsb_table() deletes and recreates the whole file, so without
    this the table is silently gone and L1/L2 build without lemma lines."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from import_lemma_table import (  # noqa: E402
        DEFAULT_GREEK_LEXICON, DEFAULT_HEBREW_LEXICON, build_lemma_table,
    )
    print("Rebuilding strongs_lemma (L1/L2 lemma lines)...")
    build_lemma_table(DEFAULT_HEBREW_LEXICON, DEFAULT_GREEK_LEXICON, Path(db_path))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--source', type=Path, default=DEFAULT_SOURCE,
                         help=f"Path to bsb_tables.tsv (default: {DEFAULT_SOURCE})")
    parser.add_argument('--output', type=Path, default=DEFAULT_OUTPUT,
                         help=f"Output SQLite path (default: {DEFAULT_OUTPUT})")
    parser.add_argument('--skip-lemmas', action='store_true',
                         help="Don't rebuild strongs_lemma afterwards (L1/L2 lemma "
                              "lines will be missing until utils/import_lemma_table.py runs)")
    args = parser.parse_args()
    import_bsb_table(args.source, args.output)
    if args.skip_lemmas:
        print("Skipped strongs_lemma -- run utils/import_lemma_table.py before "
              "building L1/L2.")
    else:
        rebuild_lemma_table(args.output)
