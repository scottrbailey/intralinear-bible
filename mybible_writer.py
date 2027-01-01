"""
mybible_writer.py

MyBibleWriter: writes MyBible (MP) Bible modules (.SQLite3), with the
footnotes in the companion commentaries module MyBible expects.

MyBible names a module after its file, so NAME.SQLite3 and
NAME.commentaries.SQLite3 belong together and must not be renamed.
"""

import json
import re
import sqlite3
from pathlib import Path

from biblelib.book import Books

from hebrew_morph import build_dictionary, short_meaning
from sqlite_writer import SQLiteBibleWriter
from verse_formatter import MYBIBLE_BOOKS, mybible_morph_key

_RMAC_JSON = Path(__file__).resolve().parent / 'data' / 'rmac.json'
_BOOKS_DB  = Path(__file__).resolve().parent / 'data' / 'books.db'

# How MyBible MP shows a module whose profile has a style_file. Downloading it
# from a registry also installs the style in its zip and, as the module's
# `associated_theme`, selects it for that module alone. Import data only
# installs it. Never share one between modules: deleting a module deletes the
# style it came with.
_STYLE_DIR = Path(__file__).resolve().parent / 'data'

_ORIGIN = ('https://github.com/scottrbailey/lowering-dabar. Berean Standard Bible '
           '(2026 text, public domain) and BSB Translation Tables (CC BY-SA 4.0), Bible Hub, '
           'https://berean.bible.')


def _morph_meanings(parsings: set[tuple[str, ...]]) -> dict[str, str]:
    """MyBible key -> meaning, for the morphology codes of each source word.
    A word with several codes (a prefix, a suffix) has all their meanings."""
    entries = build_dictionary(json.loads(_RMAC_JSON.read_text(encoding='utf-8')))
    meanings: dict[str, str] = {}
    for codes in sorted(parsings):
        known = [short_meaning(entries[code]) for code in codes if code in entries]
        if known:
            meanings[mybible_morph_key(codes)] = ' + '.join(known)
    return meanings


class MyBibleWriter(SQLiteBibleWriter):
    """Writes a MyBible Bible module and its footnotes module."""

    _table_name  = 'verses'
    format_name = 'mybible'

    def __init__(self, profile, **kwargs):
        super().__init__(profile, **kwargs)
        self.footnotes_path   = None    # set by write() if there are any
        self._current_chapter = None
        self._note_counter    = 0
        self._footnotes: list[tuple] = []           # commentaries rows
        self._verses_seen: dict[tuple, set] = {}     # (book, chapter) -> verses seen
        self._parsings: set[tuple[str, ...]] = set()   # each word's morphology codes

    # ------------------------------------------------------------------ public

    @property
    def output_files(self) -> list[Path]:
        """The module, plus its footnotes module if it has one."""
        return [p for p in (self.output_path, self.footnotes_path) if p]

    @property
    def zip_name(self) -> str:
        """BRI.mybible.zip: both files, and no "+" in the download link."""
        return f"{self.profile.abbreviation.replace('+', '')}.mybible.zip"

    @property
    def zip_extras(self) -> dict[str, Path]:
        """The module's appearance style, if it has one, in the folder MyBible
        looks for it."""
        if not self.profile.style_file:
            return {}
        return {f'user/styles/{self.profile.abbreviation}.style.json':
                _STYLE_DIR / self.profile.style_file}

    def add_verse(self, osis_ref: str, tokens: list,
                  header: str = None, xrefs: dict = None) -> None:
        """Insert one verse, with its headings and footnotes in their own
        tables."""
        osis_book, chapter, verse = osis_ref.split('.')
        usfm = self._book_num(osis_book)
        book  = MYBIBLE_BOOKS[usfm][0]
        place = (book, int(chapter), int(verse))

        if place[:2] != self._current_chapter:
            self._note_counter    = 0
            self._current_chapter = place[:2]

        note_id_map = {}
        if self.notes:
            for note in (note for token in tokens for note in token.notes):
                self._note_counter += 1
                note_id_map[note['noteId']] = self._note_counter
                text = re.sub(r'</?span[^>]*>', '', note['text'])
                self._footnotes.append((*place, f'[{self._note_counter}]', text))

        # A verse has one place for headings, so output.xref's "beginning"
        # and "end of verse" both mean: on the line under the heading.
        titles = self.profile.heading_rows(usfm, header if self.headers else None,
                                           xrefs if self.xref else None)
        self.conn.executemany(
            'INSERT INTO stories VALUES (?,?,?,?,?)',
            [(*place, order, title) for order, title in enumerate(titles)])

        for token in tokens:
            for sw in token.source_words:
                self._parsings.add(tuple(sw.morph_codes))

        self._add_verse_impl(osis_ref, tokens, note_id_map=note_id_map)

    def write(self) -> None:
        """Finalize the module, then write its footnotes beside it."""
        super().write()
        if self._footnotes:
            self._write_footnotes()

    def insert_details(self) -> None:
        """Fill everything that needs the whole text: skipped verses, books,
        morphology meanings, and the info table."""
        self._fill_skipped_verses()
        self._insert_books()
        self.conn.executemany(
            "INSERT INTO morphology_indications VALUES (?, '', 'en', ?)",
            _morph_meanings(self._parsings).items())
        self._insert_info(self.conn, self.profile.list_title,
                          self.profile.summary, introduction_string='Introduction',
                          chapter_string='Chapter', strong_numbers='true',
                          right_to_left='false',
                          right_to_left_ot=str(self.profile.right_to_left_ot).lower(),
                          right_to_left_nt='false',
                          # The switches for the <n> rows, from MyBible 6.3.0 on
                          interlinear_explanation_rows=';'.join(self.profile.explanation_rows),
                          **({'associated_theme': self.profile.abbreviation}
                             if self.profile.style_file else {}))
        self.conn.execute('INSERT INTO introductions VALUES (0, ?)',
                          (self.profile.module_info(self.version),))

    # --------------------------------------------------------------- internals

    def _create_bible_table(self) -> None:
        # A companion left over from an earlier build would still be picked
        # up by MyBible, even if this one has no footnotes.
        self._companion_path().unlink(missing_ok=True)
        self.conn.executescript('''
            CREATE TABLE info (name TEXT, value TEXT);
            CREATE TABLE books (book_number NUMERIC, book_color TEXT, short_name TEXT,
                                long_name TEXT, sorting_order NUMERIC);
            CREATE TABLE verses (book_number NUMERIC, chapter NUMERIC, verse NUMERIC, text TEXT);
            CREATE UNIQUE INDEX verses_index ON verses (book_number, chapter, verse);
            CREATE TABLE introductions (book_number NUMERIC, introduction TEXT,
                                        PRIMARY KEY (book_number));
            CREATE TABLE stories (book_number NUMERIC, chapter NUMERIC, verse NUMERIC,
                                  order_if_several NUMERIC, title TEXT);
            CREATE UNIQUE INDEX stories_index
                ON stories (book_number, chapter, verse, order_if_several);
            CREATE TABLE morphology_indications (indication TEXT, applicable_to TEXT,
                                                 language TEXT, meaning TEXT);
            CREATE UNIQUE INDEX morphology_indications_index
                ON morphology_indications (indication ASC, applicable_to, language ASC);
        ''')

    def _insert_verse(self, book_num: int, chapter: int, verse: int, scripture: str) -> None:
        book = MYBIBLE_BOOKS[book_num][0]
        self._verses_seen.setdefault((book, chapter), set()).add(verse)
        self.conn.execute('INSERT INTO verses VALUES (?,?,?,?)', (book, chapter, verse, scripture))

    def _fill_skipped_verses(self) -> None:
        """An empty row for every number BSB skips (Matthew 17:21): MyBible
        doesn't allow gaps, and this keeps the KJV's verse numbers."""
        self.conn.executemany(
            "INSERT INTO verses VALUES (?,?,?,'')",
            [(book, chapter, verse) for (book, chapter), seen in self._verses_seen.items()
             for verse in range(1, max(seen)) if verse not in seen])

    def _insert_books(self) -> None:
        with sqlite3.connect(_BOOKS_DB) as db:
            names = db.execute('SELECT usfm_number, display_abbrev, usx_code FROM books').fetchall()
        long_names = {code: book.name for code, book in Books().items()}
        present = {book for book, _ in self._verses_seen}
        self.conn.executemany(
            'INSERT INTO books VALUES (?,?,?,?,?)',
            [(number, color, short, long_names[code], number)
             for usfm, short, code in names
             for number, color in [MYBIBLE_BOOKS[usfm]] if number in present])

    def _insert_info(self, conn: sqlite3.Connection, description: str, summary: str,
                     **extra: str) -> None:
        """Fill the info table. `description` is what the list of modules
        shows beside the abbreviation."""
        values = {
            'language':           'en',
            'description':        description,
            'detailed_info':      f'{summary} Version {self.version}.',
            'history_of_changes': self.profile.module_history(),
            'origin':             _ORIGIN,
            'russian_numbering':  'false',
            **extra,
        }
        conn.executemany('INSERT INTO info VALUES (?,?)', values.items())

    def _companion_path(self) -> Path:
        return self.output_path.with_name(f'{self.output_path.stem}.commentaries.SQLite3')

    def _write_footnotes(self) -> None:
        self.footnotes_path = self._companion_path()
        conn = sqlite3.connect(self.footnotes_path)
        conn.executescript('''
            CREATE TABLE info (name TEXT, value TEXT);
            CREATE TABLE commentaries (
                book_number NUMERIC, chapter_number_from NUMERIC, verse_number_from NUMERIC,
                chapter_number_to NUMERIC, verse_number_to NUMERIC, is_preceding NUMERIC,
                marker TEXT, text TEXT);
            CREATE INDEX commentaries_index
                ON commentaries (book_number, chapter_number_from, verse_number_from);
        ''')
        self._insert_info(conn, f'{self.profile.module_name} - Footnotes',
                          f"The translators' notes for {self.profile.abbreviation}.",
                          is_footnotes='true')
        conn.executemany('INSERT INTO commentaries VALUES (?,?,?,NULL,NULL,0,?,?)', self._footnotes)
        conn.commit()
        conn.close()
        print(f"Written to {self.footnotes_path} ({len(self._footnotes):,} footnotes)")
