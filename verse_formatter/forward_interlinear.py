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

Right-to-left Hebrew display is also out of scope here by design --
tokens are emitted in ascending source_sort order regardless of language,
and RTL flow (dir="rtl", or styling the Hebrew paragraph container) is
left to the caller, same as discussed for table_composer.py's
source-order query.
"""

from .base import (VerseFormatter, _ESwordXrefMixin, _MyBibleXrefMixin, _MySwordXrefMixin,
                   parse_reference)
from .reverse_interlinear import MYSWORD_TAG_CSS, mybible_links


# ============================================================ e-Sword

# Reuses ESwordReverseInterlinearFormatter's tag vocabulary (hb/gk, ltn,
# sb>num, mb>tvm) rather than inventing a new one: forward interlinear is
# that formatter's closest structural cousin (same lemma-stack content:
# source text, transliteration, Strong's, morphology), and <num>/<tvm> are
# e-Sword's real dictionary-linking tags, not just CSS-styled spans -- reusing
# them gives forward interlinear the same tappable Strong's/RMAC links
# reverse interlinear has, for free.
_ESWORD_FORWARD_INTERLINEAR_CSS = """
fib {display:inline-flex; flex-direction:column; vertical-align:top; margin:0 0.15em 0.75em; font-size:0.85em;}
src {display:flex; flex-direction:column; align-items:center; border-bottom:2px solid #ddd; padding-bottom:0.2em;}
src hb, src gk {font-size:1.2em; color:#065e69;}
src ltn {color:green; font-size:0.9em;}
src mb {display:flex; flex-direction:row; flex-wrap:wrap; gap:3px; justify-content:center;}
sb, mb {font-size:0.65em; padding:0;}
eng {text-align:center; padding-top:0.2em;}
"""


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
        lang_class = 'greek' if tokens[0].source_words[0].lang == 'G' else 'hebrew'
        parts       = [f'<p class="{lang_class}">',]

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
            english = self.transform_english(token.english, token.par_class)
            parts.append(
                f'<fib><src><{lang_class}>{sw.text}</{lang_class}><ltn>{xlit}</ltn>'
                f'<sb><num>{sw.stem.strongs}</num></sb><mb>{morph_tags}</mb></src>'
                f'<eng>{english}</eng></fib>'
            )
            for note in token.notes:
                seq = note_id_map.get(note['noteId'], note['noteId'])
                parts.append(f' <not>N{seq}</not>')
            parts.append(' ')

        if xref_placement == 2:
            parts.append(self.render_crossref(xrefs))
        parts.append('</p>')
        return ''.join(parts)


# ============================================================ MySword

# Uses MySword's own native interlinear tags (<Q>/<q> block, <H>/<h> or
# <G>/<g> source word, <T>/<t> English, plus the
# existing <W.../WT...> Strong's/morphology links) instead of
# reverse_interlinear.py's ro/rt vocabulary -- confirmed real, not a
# guess: MySword renders each of these as its own line the reader can
# toggle on/off independently in the app. Opinionated toward forward
# interlinear specifically (source-primary, English as the annotation),
# so this tag set doesn't carry over to reverse_interlinear.py's
# English-primary layout -- that formatter's own ro/rt/W/WT tags stay as
# they are, this isn't a "switch everything over" change.
#
# The transliteration is not in MySword's <X>/<x>: its popup only gets its
# previous/next arrows if the word is plain text right before its tags, so <lm>
# holds transliteration, number and tags as in the reverse interlinear. It is
# left to right: in a Hebrew verse, the ’ of ’ĕ·lō·hîm would move to its end.
# Its top border is the line under the source word.
#
# The verse is wrapped in <rtl> or <ltr> so that "> *" can center the words in
# each block, whatever elements MySword makes of <Q>, without centering the verse.
_MYSWORD_FORWARD_INTERLINEAR_CSS = """
.rtl {direction:rtl; text-align:right;}
.rtl > *, .ltr > * {text-align:center;}
lm {display:block; direction:ltr; white-space:nowrap; color:#990000; border-top:2px solid #eee; margin:0 0.1em;}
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
        flow = 'ltr' if tokens[0].source_words[0].lang == 'G' else 'rtl'
        parts = []

        if header:
            parts.append(self.render_header(header))
        if xref_placement == 1:
            parts.append(self.render_crossref(xrefs))
        parts.append(f'<{flow} class="{flow}">')
        for token in tokens:
            sw      = token.source_words[0]
            xlit    = self.transliterate(sw.text, sw.lang, sw.is_proper, provided=sw.stem.translit,
                                               parsing=sw.parsing)
            strongs = sw.stem.strongs
            strong_tag = f'<W{strongs}>' if strongs else '<span class="strong">&nbsp;</span>'
            lang = 'Gg' if sw.lang == 'G' else 'Hh'
            morph_tags = ''.join(f'<WT{code}>' for code in sw.morph_codes) or '&nbsp;'
            english = self.transform_english(token.english, token.par_class)
            parts.append(
                f'<Q><{lang[0]}>{sw.text}<{lang[1]}><lm>{xlit}{strong_tag}'
                f'{morph_tags}</lm><T>{english}<t><q>'
            )
            for note in token.notes:
                seq = note_id_map.get(note['noteId'], note['noteId'])
                parts.append(f"<RF q=N{seq}>{note['text']}<Rf> ")
            parts.append(' ')

        if xref_placement == 2:
            parts.append(self.render_crossref(xrefs))

        parts.append(f'</{flow}>')
        return ''.join(parts)

    def preview_transform(self, scripture: str) -> str:
        return self._apply_rules(scripture, self.verse_rules)


# ============================================================ MyBible

# Keeps English in one piece inside a right-to-left module, where "[was]
# good," would otherwise get its brackets and comma on the wrong side.
_LRM = '\u200e'


class MyBibleForwardInterlinearOTFormatter(_MyBibleXrefMixin, VerseFormatter):
    """MyBible (MP), Old Testament: a column per Hebrew word in the Hebrew's
    own order, right to left, with the English in the row MyBible has for <n>.
    Unlike the other two formatters in this file, its layout was tried on a
    device first."""

    abbreviation   = "BFI-OT+"
    module_name    = "Berean Forward Interlinear Bible - Old Testament"
    info_file      = "BFI_MyBible.html"
    history_file   = "BFI_MyBible.history.txt"
    summary        = ("The Hebrew and Aramaic Old Testament in its own word order, with the English of the "
                      "Berean Standard Bible, Strong's number and grammar of each word.")
    file_extension = ".SQLite3"
    testament      = 'OT'
    right_to_left  = True
    bracket_replacement = None    # keep the brackets: <n> is already italic

    def headings(self, raw: str) -> list[str]:
        """As the base class, kept left to right."""
        return [f'{_LRM}{text}{_LRM}' for text in super().headings(raw)]

    def render_crossref(self, xrefs: list) -> str:
        """The references with dots between them. In a right-to-left module
        MyBible lays out every link and the text between links separately, so
        brackets and semicolons end up on the wrong side; a dot has none."""
        refs = [self.transform_reference(parse_reference(piece))
                for vx in xrefs for piece in vx['text'].split(';') if piece.strip()]
        return '\u00a0·\u00a0'.join(ref if ref.startswith('<x>') else f'{_LRM}{ref}{_LRM}' for ref in refs)

    def render_verse(self, tokens, header=None, note_id_map=None,
                     xrefs=None, xref_placement=0) -> str:
        """Verse text only: MyBibleWriter stores headings and cross-references
        in rows of their own."""
        note_id_map = note_id_map or {}
        columns = []
        for token in tokens:
            sw = token.source_words[0]
            notes = ''.join(f"<f>[{note_id_map.get(note['noteId'], note['noteId'])}]</f>"
                            for note in token.notes)
            columns.append(f'{sw.text} <n>{_LRM}{self.transform_english(token.english)}{_LRM}</n>'
                           f'{mybible_links(sw)}{notes}')
        return ' '.join(columns)
