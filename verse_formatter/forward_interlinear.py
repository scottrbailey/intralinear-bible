"""
verse_formatter/forward_interlinear.py

*** ROUGH DRAFT *** -- sketch, not a settled design. Not verified against
real e-Sword/MySword rendering (this session has no device access) or real
data (only tiny samples on disk -- see docs/TABLE_COMPOSER_STATUS.md).
abbreviation/module_name below are placeholders. Treat everything here as
a starting point to test and tune, the same way min_lemma_row_len and the
<ilb>/<ilbc> split in reverse_interlinear.py started as rough guesses and
got corrected against real screenshots.

Forward interlinear: the source language reads in its own word order
(Hebrew/Greek on top), English glossed underneath -- the inverse of
reverse_interlinear.py's layout (English on top, source below). Consumes
TableComposer(direction=MappingDirection.SOURCE_TO_TARGET)'s stream (see
table_composer.py's _build_verse_source_order()): always exactly one
source_word per AlignedToken, never grouped, never plain-text-only, so
render_verse() doesn't need reverse_interlinear.py's is_plain_text /
multi-lemma-group handling at all.

Each token is one <fib> block: <src> (source word + transliteration +
Strong's + morphology, stacked, border on the bottom) over <eng> (the
English gloss) -- rendered inline, one after another, same natural-
wrapping flow every other formatter in this package uses (no explicit
per-line grouping, no flex-wrap container spanning multiple tokens).

Known open problem, not addressed here: a source word's morphology tag
stack varies a lot in height (a bare "NOUN" vs. a compound multi-tag
string that wraps to two lines), so with blocks just top-aligned in a
row -- the plain default this file uses -- the border between the source
stack and the English gloss lands at a different height per block, and
the English row underneath can stagger instead of reading as one line.
An earlier version of this file chunked tokens into explicit non-wrapping
flex rows with stretch alignment to force a level border across each
chunk; that traded away adapting to the actual viewport/font size (lines
never reflowed regardless of screen width), which isn't an acceptable
trade -- reverted. Left unsolved pending a different approach.

Tokens are emitted in ascending source_sort order regardless of language. Each
formatter turns the flow of Hebrew verses right to left with CSS on whatever
holds the blocks, and keeps the blocks inside it left to right.
"""

import re

from .base import (VerseFormatter, _ESwordXrefMixin, _MyBibleXrefMixin, _MySwordXrefMixin,
                   parse_reference)
from .reverse_interlinear import ESWORD_HEADING_CSS, MYSWORD_TAG_CSS, mybible_links


# ============================================================ e-Sword

# Reuses ESwordReverseInterlinearFormatter's tag vocabulary (hb/gk, ltn,
# sb>num, mb>tvm) rather than inventing a new one: forward interlinear is
# that formatter's closest structural cousin (same lemma-stack content:
# source text, transliteration, Strong's, morphology), and <num>/<tvm> are
# e-Sword's real dictionary-linking tags, not just CSS-styled spans -- reusing
# them gives forward interlinear the same tappable Strong's/RMAC links
# reverse interlinear has, for free.
#
# e-Sword shrinks its links by about a fifth, so the tags' font-size looks larger
# here than on screen. nowrap: a second row of tags would push the English down.
#
# Never wrap a verse in an element of its own: e-Sword then looks up every note
# and cross-reference under the chapter's first verse, and finds only that
# verse's (found on-device). So Hebrew runs right to left by styling whatever
# element of e-Sword's holds the blocks, and the one around that, for the verse
# marker, which e-Sword draws itself. The class is hx, not heb: with heb the Old
# Testament came out much larger, probably from a style of e-Sword's own.
#
# Hebrew verses start with a right-to-left mark. e-Sword's verse marker is in the
# same line, and would otherwise form one left-to-right phrase with a heading or
# cross-reference after it, and end up on its left.
_RTL_MARK = '\u200f'

# The Hebrew and Greek have no color, to be the app's own text color in a dark
# theme too. The English is the gray of MySword's eng class.

_ESWORD_FORWARD_INTERLINEAR_CSS = """
:has(> fib.hx), :has(> * > fib.hx) {direction:rtl; text-align:right;}
fib {display:inline-flex; flex-direction:column; vertical-align:top; margin:0 0.15em 0.75em; font-size:0.85em; direction:ltr;}
hb {direction:rtl;}
src {display:flex; flex-direction:column; align-items:center; border-bottom:2px solid rgba(128,128,128,0.4); padding-bottom:0.2em;}
src hb, src gk {font-size:1.2em;}
src ltn {color:#328b14; font-size:0.9em;}
src mb {display:flex; flex-direction:row; flex-wrap:nowrap; gap:3px; justify-content:center;}
sb, mb {font-size:1.1em; padding:0; white-space:nowrap;}
fib eng {text-align:center; padding-top:0.2em; color:#808080;}
""" + ESWORD_HEADING_CSS


class ESwordForwardInterlinearFormatter(_ESwordXrefMixin, VerseFormatter):
    abbreviation   = "BFI+"
    module_name    = "Berean Forward Interlinear Bible"
    file_extension = ".bbli"
    css            = _ESWORD_FORWARD_INTERLINEAR_CSS
    bracket_replacement = ('<i>', '</i>')

    def render_verse(self, tokens, header=None, note_id_map=None,
                     xrefs=None, xref_placement=0) -> str:
        note_id_map = note_id_map or {}
        xrefs       = xrefs or []
        parts       = [] if tokens[0].source_words[0].lang == 'G' else [_RTL_MARK]

        if header:
            parts.append(self.render_header(header))
        if xref_placement == 1:
            parts.append(self.render_crossref(xrefs))

        for token in tokens:
            sw    = token.source_words[0]
            xlit  = self.transliterate(sw.text, sw.lang, sw.is_proper, provided=sw.stem.translit,
                                               parsing=sw.parsing)
            morph_tags = ''.join(f'<tvm>{code}</tvm>' for code in sw.morph_codes) or '&nbsp;'
            lang_class = 'gk' if sw.lang == 'G' else 'hb'
            fib_class  = '' if sw.lang == 'G' else ' class="hx"'
            english = self.transform_english(token.english, token.par_class)
            parts.append(
                f'<fib{fib_class}><src><{lang_class}>{sw.text}</{lang_class}><ltn>{xlit}</ltn>'
                f'<sb><num>{sw.stem.strongs}</num></sb><mb>{morph_tags}</mb></src>'
                f'<eng>{english}</eng></fib>'
            )
            for note in token.notes:
                seq = note_id_map.get(note['noteId'], note['noteId'])
                parts.append(f' <not>N{seq}</not>')
            parts.append(' ')

        if xref_placement == 2:
            parts.append(self.render_crossref(xrefs))
        return ''.join(parts)


# ============================================================ MySword

# One <fib> per word, laid out like e-Sword's: source word, transliteration,
# number, tags, a line, English. All found on-device:
# - Not MySword's own interlinear tags (<Q>, <H>, <X>, <T>): it puts empty lines
#   between them that CSS did not remove. The price is its switches for hiding
#   the English or the transliteration.
# - <lm> holds transliteration, number and tags with nothing in between, as in
#   the reverse interlinear: the popup's previous/next arrows need it.
# - <lm> is left to right: in a Hebrew verse, the ’ of ’ĕ·lō·hîm would move to
#   its end.
# - Text colors are MySword's own classes (hebrew, greek, trans, eng), which its
#   themes define, so that they change with a dark theme.
_MYSWORD_FORWARD_INTERLINEAR_CSS = """
.rtl {direction:rtl; text-align:right;}
fib {display:inline-flex; flex-direction:column; vertical-align:top; text-align:center; margin:0.2em 0.15em 0.75em;}
fib src {display:block; font-size:1.05em;}
lm {display:block; direction:ltr; white-space:nowrap;}
fib eng {display:block; direction:ltr; border-top:2px solid rgba(128,128,128,0.4); padding-top:0.1em;}
.strong, .morph {font-size:0.75em;}
""" + MYSWORD_TAG_CSS

_MYSWORD_FORWARD_INTERLINEAR_RULES = ""  # GBF tags handled natively by MySword


class MySwordForwardInterlinearFormatter(_MySwordXrefMixin, VerseFormatter):
    abbreviation   = "BFI+"
    module_name    = "Berean Forward Interlinear Bible"
    file_extension = ".bbl.mybible"
    css            = _MYSWORD_FORWARD_INTERLINEAR_CSS
    verse_rules    = _MYSWORD_FORWARD_INTERLINEAR_RULES
    bracket_replacement = ('<i>', '</i>')

    def render_verse(self, tokens, header=None, note_id_map=None,
                     xrefs=None, xref_placement=0) -> str:
        note_id_map = note_id_map or {}
        xrefs       = xrefs or []
        rtl = tokens[0].source_words[0].lang != 'G'
        parts = []

        if header:
            parts.append(self.render_header(header))
        if xref_placement == 1:
            parts.append(self.render_crossref(xrefs))
        if rtl:
            parts.append('<rtl class="rtl">')
        for token in tokens:
            sw      = token.source_words[0]
            lang_class = 'greek' if sw.lang == 'G' else 'hebrew'
            xlit    = self.transliterate(sw.text, sw.lang, sw.is_proper, provided=sw.stem.translit,
                                               parsing=sw.parsing)
            strongs = sw.stem.strongs
            strong_tag = f'<W{strongs}>' if strongs else '<span class="strong">&nbsp;</span>'
            morph_tags = ''.join(f'<WT{code}>' for code in sw.morph_codes) or '&nbsp;'
            english = self.transform_english(token.english, token.par_class)
            parts.append(
                f'<fib><src class="{lang_class}">{sw.text}</src><lm class="trans">{xlit}{strong_tag}{morph_tags}</lm>'
                f'<eng class="eng">{english}</eng></fib>'
            )
            for note in token.notes:
                seq = note_id_map.get(note['noteId'], note['noteId'])
                parts.append(f"<RF q=N{seq}>{note['text']}<Rf> ")
            parts.append(' ')

        if xref_placement == 2:
            parts.append(self.render_crossref(xrefs))

        if rtl:
            parts.append('</rtl>')
        return ''.join(parts)

    def preview_transform(self, scripture: str) -> str:
        return self._apply_rules(scripture, self.verse_rules)


# ============================================================ MyBible

# Keeps English in one piece in right-to-left text, where "[was]
# good," would otherwise get its brackets and comma on the wrong side.
_LRM = '\u200e'

# The tables' marks where editions divide a word differently (Ἁρ¦μαγεδών, μή‿).
_WORD_DIVISION_RE = re.compile('[¦‿]')


class MyBibleForwardInterlinearFormatter(_MyBibleXrefMixin, VerseFormatter):
    """MyBible (MP): a column per source word in the original's own order,
    Hebrew right to left and Greek left to right, with the English in the row
    MyBible has for <n>. Unlike the other two formatters in this file, its
    layout was tried on a device first."""

    abbreviation   = "BFI+"
    module_name    = "Berean Forward Interlinear Bible"
    list_title     = ("Berean Forward Interlinear Bible (Hebrew and Greek with BSB 2026 English, "
                      "Strong's numbers and grammar)")
    info_file      = "BFI_MyBible.html"
    history_file   = "BFI_MyBible.history.txt"
    summary        = ("The Hebrew, Aramaic and Greek text in its own word order, with the English of the "
                      "Berean Standard Bible, Strong's number and grammar of each word.")
    file_extension = ".SQLite3"
    right_to_left_ot = True
    bracket_replacement = None    # keep the brackets: <n> is already italic

    def heading_rows(self, usfm: int, header: str | None, xrefs: dict | None) -> list[str]:
        """As the base class, but the Old Testament's are kept left to right,
        and have dots between the references: there MyBible lays out every link
        and the text between links separately, so brackets and semicolons end
        up on the wrong side. A dot has none."""
        if usfm > 39:
            return super().heading_rows(usfm, header, xrefs)
        titles = [f'{_LRM}{text}{_LRM}' for text in self.headings(header or '')]
        refs = [self.transform_reference(parse_reference(piece))
                for text in (xrefs or {}).values() for piece in text.split(';') if piece.strip()]
        titles.append('\u00a0·\u00a0'.join(
            ref if ref.startswith('<x>') else f'{_LRM}{ref}{_LRM}' for ref in refs))
        return [title for title in titles if title]

    def render_verse(self, tokens, header=None, note_id_map=None,
                     xrefs=None, xref_placement=0) -> str:
        """Verse text only: MyBibleWriter stores headings and cross-references
        in rows of their own."""
        note_id_map = note_id_map or {}
        columns = []
        for token in tokens:
            sw      = token.source_words[0]
            text    = _WORD_DIVISION_RE.sub('', sw.text)
            english = self.transform_english(token.english)
            if sw.lang != 'G':
                english = f'{_LRM}{english}{_LRM}'
            if token.is_red:
                text = f'{self.red_letter_tags[0]}{text}{self.red_letter_tags[1]}'
            notes = ''.join(f"<f>[{note_id_map.get(note['noteId'], note['noteId'])}]</f>"
                            for note in token.notes)
            columns.append(f'{text} <n>{english}</n>{mybible_links(sw)}{notes}')
        return ' '.join(columns)
