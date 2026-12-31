"""
mysword_writer.py

MySwordWriter: writes MySword Bible modules (.bbl.mybible).
CSS and VerseRules come from the injected VerseFormatter.
"""

from datetime import date
from pathlib import Path

from grammar_links import GREEK_BOOK, HEBREW_BOOK
from sqlite_writer import SQLiteBibleWriter
from verse_formatter import MySwordForwardInterlinearFormatter, MySwordReverseInterlinearFormatter

# unfoldingWord's grammars, which the interlinears' dictionaries link to
# (grammar_links.py). Not in the repository: copy them there from MySword.
GRAMMAR_DIR = Path(__file__).resolve().parent / 'local'


class MySwordWriter(SQLiteBibleWriter):
    """Writes MySword .bbl.mybible SQLite Bible modules."""

    _table_name  = 'Bible'
    format_name = 'mysword'

    def __init__(self, profile, rtl_ot: bool = False, **kwargs):
        super().__init__(profile, **kwargs)
        self._note_counter    = 0
        self._current_chapter = None
        self._rtl_ot = rtl_ot

    @property
    def zip_extras(self) -> dict[str, Path]:
        """The grammar books, for an interlinear."""
        if not isinstance(self.profile, (MySwordForwardInterlinearFormatter,
                                         MySwordReverseInterlinearFormatter)):
            return {}
        names = [f'{book}.bok.mybible' for book in (HEBREW_BOOK, GREEK_BOOK)]
        return {name: GRAMMAR_DIR / name for name in names}

    def add_verse(self, osis_ref: str, tokens: list,
                  header: str = None, xrefs: dict = None) -> None:
        chapter = int(osis_ref.split('.')[1])
        if chapter != self._current_chapter:
            self._note_counter    = 0
            self._current_chapter = chapter

        # Raw noteIds (e.g. TableComposer's "F{bsb_sort}") are large and
        # meaningless as a display id — remap to small numbers, reset each
        # chapter, same convention as ESwordWriter's Notes table ids.
        note_id_map = {}
        if self.notes:
            for token in tokens:
                for note in token.notes:
                    self._note_counter += 1
                    note_id_map[note['noteId']] = self._note_counter

        verse_xrefs = []
        if self.xref and xrefs:
            verse_xrefs = [{'key': k, 'text': v} for k, v in xrefs.items()]

        self._add_verse_impl(
            osis_ref, tokens,
            header=header,
            note_id_map=note_id_map,
            xrefs=verse_xrefs,
            xref_placement=self.xref,
        )

    def insert_details(self):
        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS Details (
                Description    NVARCHAR(255),
                Abbreviation   NVARCHAR(50),
                Comments       TEXT,
                Version        TEXT,
                VersionDate    DATETIME,
                PublishDate    DATETIME,
                RightToLeft    BOOL,
                RightToLeftOT  BOOL,
                RightToLeftNT  BOOL,
                OT             BOOL,
                NT             BOOL,
                Strong         BOOL,
                CustomCSS      TEXT,
                VerseRules     TEXT
            )
        """)
        today = date.today().isoformat()
        self.conn.execute("""
            INSERT INTO Details (
                Description, Abbreviation, Comments, Version,
                VersionDate, PublishDate, RightToLeft, RightToLeftOT, RightToLeftNT,
                OT, NT, Strong, CustomCSS, VerseRules
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            self.profile.module_name,
            self.profile.abbreviation,
            self.profile.module_info(self.version),
            4,           # needs 4 to indicate HTML... I know
            today,
            self.profile.publish_date,
            0,                          # RightToLeft (legacy single flag, unused)
            1 if self._rtl_ot else 0,   # RightToLeftOT
            0,                          # RightToLeftNT -- Greek NT is never RTL
            1 if self._has_ot else 0,
            1 if self._has_nt else 0,
            1,
            self.profile.css,
            self.profile.verse_rules,
        ))
