"""
verse_formatter/reverse_interlinear.py

BRI+ (reverse interlinear) formatters for e-Sword, MySword and MyBible, the
first two kept side by side deliberately: this mode is a config-driven layout (English on
top, source words stacked below in <ilb>/<lg>/<lm> rows) edited in lockstep
across both platforms, so this is the one file to open when tuning BRI+
layout or styling. MyBible lays the columns out itself and takes no CSS.
"""

import re
import unicodedata
from collections.abc import Sequence

from models import SourceWord
from .base import (VerseFormatter, _ESwordXrefMixin, _MyBibleXrefMixin, _MySwordXrefMixin,
                   parse_headers, _INLINE_HEADER_CLASSES, _ITALIC_PAR_CLASSES)

# ==================================================== overlong lemma rows

# Reverse-interlinear rows go ragged when one English gloss aligns to many
# source words (a multi-word Hebrew number under a short English numeral) or
# to one long-transliteration word -- e-Sword's CSS wraps the overflow into
# uneven sub-rows, and MySword doesn't wrap at all, just runs the row off
# the page (bad: swipe-to-change-chapter makes that unrecoverable). Splitting
# the row up front and emitting one <ilb>/<ilbc> block per lemma-group
# sidesteps both, regardless of what the renderer's CSS does.
#
# Only the *first* group is length-matched against the English label -- the
# lemmas that fit within roughly its width. Every source word after that
# gets its own singleton group rather than being packed into further
# multi-lemma rows: re-applying the length target past the first row tried
# to keep rows evenly sized, but that's a look nobody asked for and it
# obscures which lemma is which. A plain English length would also cap the
# first group at a single lemma whenever a short gloss (e.g. a number)
# aligns to longer transliterations, so VerseFormatter.min_lemma_row_len
# floors it -- a rough character-count proxy for on-screen width, not a
# real measurement, meant to be tuned by eye against the actual target apps.
_TAG_RE = re.compile(r'<[^>]+>')


def _visible_len(html_text: str) -> int:
    """Approximate on-screen character length of already-transformed English
    (transform_english() output), ignoring markup added along the way."""
    return len(_TAG_RE.sub('', html_text))


def _group_source_words(source_words: list, xlits: list, target_len: int) -> list:
    """Build one length-matched first group of aligned (source_word,
    transliteration) pairs -- lemmas added while their cumulative
    transliteration length stays under target_len (the English label's
    visible width) -- then break every remaining source word out into its
    own singleton group. Only the first group is meant to carry the real
    English label; callers render '&nbsp;' in the same tag for the rest, so
    the label's border-bottom rule still draws under every row and the
    continuation rows read as part of the same block instead of an
    unrelated tail.
    """
    target_len = max(target_len, 1)
    pairs = list(zip(source_words, xlits))
    first = []
    length = 0
    i = 0
    while i < len(pairs):
        if first and length >= target_len:
            break
        first.append(pairs[i])
        length += len(pairs[i][1]) + 1
        i += 1
    return [first] + [[pair] for pair in pairs[i:]]

# ============================================================ e-Sword

# Headings and set-off text, shared with the forward interlinear.
ESWORD_HEADING_CSS = """\
.acrostic, .ihdg, .subhdg {color:#777; font-style:italic; font-weight:bold;}
.acrostic {text-align:center;} .ihdg {font-weight:normal;} .subhdg {font-style:normal;}
.pshdg, .inscrip, .selah {font-style:italic;}
"""

# The e-Sword and MySword interlinears have no red letters: they have enough
# colors already. The line between the English and the rest is half-transparent,
# to be faint on a dark background too.
#
# Colors name the element around them (lm hb, not hb): when comparing Bibles,
# e-Sword applies the CSS of each to all of them. It has no theme classes either,
# so the teal and green are shades with the same contrast (4.3) on white and on
# its dark background (#121212).
#
# e-Sword replaces <num> with a link of its own. The ::before rules stretch that
# link over all of <wd> (word, transliteration, number), whichever element
# inside <sb> turns out to be the link. Nothing between <wd> and the link may be
# positioned, or it would fill that instead. (Sizing it from the number's own
# row fell short on a device: e-Sword's row is lower than a browser's.)
_ESWORD_INTERLINEAR_CSS = """
ilb, ilbc {display:inline-block; vertical-align:top; margin: 0 0.1em 0.75em;}
ilbc {margin-left:0;}
ilb > *, ilbc > * {display:block; text-align:center; width:100%; max-width:100%;}
trn {border-bottom:1px solid gray; text-align:center; width:100%; border-bottom:2px solid rgba(128,128,128,0.4); margin-bottom:.1em;}
lm {display:inline-block; text-align:center; padding: 0.2em; gap: 3px; font-size:.85em; line-height: 1.0em;} 
ltn {color:#328b14; padding-bottom: 0.2em;}
lm mb {max-width:100%;} lm > * {display:block} lm hb, lm gk {color:#098696;}
sb > *, mb > * {vertical-align:normal; font-size:.7em; padding:0; line-height:.8em;}
wd {position:relative;} wd > * {display:block;} lm mb {margin-top:3px;}
sb, sb * {position:static !important;}
sb > *::before, sb a::before {content:""; position:absolute; top:0; left:0; right:0; bottom:0;}
sb > nn::before {content:none;}
""" + ESWORD_HEADING_CSS

class ESwordReverseInterlinearFormatter(_ESwordXrefMixin, VerseFormatter):
    abbreviation   = "BRI+"
    module_name    = "Berean Reverse Interlinear Bible"
    info_file      = "BRI.html"
    file_extension = ".bbli"
    css            = _ESWORD_INTERLINEAR_CSS
    bracket_replacement = ('<i>', '</i>')

    def render_verse(self, tokens, header=None, note_id_map=None,
                     xrefs=None, xref_placement=0) -> str:
        """Each aligned token becomes a <qi> column: English on top, source words below.

        Leading punctuation (plain token with skip_space_after) is accumulated in
        `pending` and prepended to the next aligned token's <e>.
        Trailing punctuation glued to an aligned token is absorbed into its <e>.
        """
        note_id_map = note_id_map or {}
        xrefs       = xrefs or []
        parts       = []
        skip        = set()
        pending     = ''

        if header:
            parts.append(self.render_header(header))
        if xref_placement == 1:
            parts.append(self.render_crossref(xrefs))

        for i, token in enumerate(tokens):
            if i in skip:
                continue

            is_plain = token.is_plain_text or not token.source_words

            if is_plain:
                english_text = self.transform_english(token.english, token.par_class)
                if token.skip_space_after:
                    pending += english_text
                else:
                    text    = pending + english_text
                    pending = ''
                    parts.append(f'<ilb><eng>{text}</eng><lg></lg></ilb>')
            else:
                english = pending + self.transform_english(token.english, token.par_class)
                pending = ''

                j        = i + 1
                cur_skip = token.skip_space_after
                while cur_skip and j < len(tokens):
                    next_tok = tokens[j]
                    if next_tok.is_plain_text or not next_tok.source_words:
                        english += self.transform_english(next_tok.english, next_tok.par_class)
                        skip.add(j)
                        cur_skip = next_tok.skip_space_after
                        j += 1
                    else:
                        break

                xlits = [self.transliterate(sw.text, sw.lang, sw.is_proper, provided=sw.stem.translit,
                                               parsing=sw.parsing)
                         for sw in token.source_words]
                groups = _group_source_words(token.source_words, xlits,
                                               max(_visible_len(english), self.min_lemma_row_len))

                for gi, group in enumerate(groups):
                    segments = []
                    for sw, xlit in group:
                        morph_tags = ''.join(f'<tvm>{code}</tvm>' for code in sw.morph_codes) or '&nbsp;'
                        lang_class = 'gk' if sw.lang == 'G' else 'hb'
                        strongs = sw.stem.strongs
                        num_tag = f'<num>{strongs}</num>' if strongs else '<nn>&nbsp;</nn>'
                        segments.append(
                            f'<lm><wd><{lang_class}>{sw.text}</{lang_class}><ltn>{xlit}</ltn>'
                            f'<sb>{num_tag}</sb></wd><mb>{morph_tags}</mb></lm>'
                        )
                    label = english if gi == 0 else '&nbsp;'
                    tag   = 'ilb' if gi == 0 else 'ilbc'
                    parts.append(f'<{tag}><trn>{label}</trn><lg>{"".join(segments)}</lg></{tag}>')
                for note in token.notes:
                    seq = note_id_map.get(note['noteId'], note['noteId'])
                    parts.append(f' <not>N{seq}</not>')

        if xref_placement == 2:
            parts.append(self.render_crossref(xrefs))

        return ''.join(parts)

# ============================================================ MySword

# <lm> is Hebrew, transliteration, number, tags. The transliteration has no
# element of its own: MySword's popup only gets its previous/next arrows if the
# word is plain text right before its tags (found on-device).
# - vertical-align on .morph: MySword puts a full-size space between tags, which
#   would push the line down for words with several.
# - .strong::before stretches the number's link up over the word, since the
#   number alone is a small target right above the tags. ".strong a" is in case
#   the class is on a wrapper instead of the link.
# Both are in MYSWORD_TAG_CSS, which the forward interlinear shares.
#
# Text colors are MySword's own classes (bluegreen, purple), which its themes
# define, so that they change with a dark theme. Added words are only faded.
MYSWORD_TAG_CSS = """\
lm .strong {display:block; position:relative; line-height:1.2;}
lm .strong::before, lm .strong a::before {content:""; position:absolute; left:0; right:0; bottom:0; height:4.5em;}
lm .morph {vertical-align:top; line-height:1.2; margin-top:3px; padding-bottom:6px; display:inline-block;}
"""

_MYSWORD_INTERLINEAR_CSS = """
ilb, ilbc {display:inline-flex; flex-direction:column; align-items:stretch; vertical-align:top; margin:0.2em 0.2em 0.75em;}
ilbc {margin-left:0;}
ilb t, ilbc t {width: 100%; text-align:center; border-bottom:2px solid rgba(128,128,128,0.4);}
ilb > lg, ilbc > lg {display:inline-flex; flex-direction:row; justify-content:center; gap:8px;}
lm {display:inline-block; text-align:center; white-space:nowrap;}
lm ro {display:block;} ilb i, ilbc i {opacity:0.75;}
.strong, .morph {font-size:0.7em}
.acrostic, .ihdg, .subhdg {color:#777; font-style:italic; font-weight:bold;}
.acrostic {text-align:center;} .ihdg {font-weight:normal;} .subhdg {font-style:normal;}
.pshdg, .inscrip, .selah {font-style:italic;}
""" + MYSWORD_TAG_CSS

_MYSWORD_INTERLINEAR_RULES = ""  # GBF tags handled natively by MySword

class MySwordReverseInterlinearFormatter(_MySwordXrefMixin, VerseFormatter):
    abbreviation   = "BRI+"
    module_name    = "Berean Reverse Interlinear Bible"
    info_file      = "BRI.html"
    file_extension = ".bbl.mybible"
    css            = _MYSWORD_INTERLINEAR_CSS
    verse_rules    = _MYSWORD_INTERLINEAR_RULES
    bracket_replacement = ('<i>', '</i>')

    def render_header(self, raw: str) -> str:
        """Unlike the other MySword formatters (which dump every header class
        into <TS>, undifferentiated -- see _MySwordXrefMixin), the interlinear
        keeps acrostic/ihdg/subhdg as inline spans+<br/> instead (same markup
        the base class's default policy uses for e-Sword): those read as part
        of the verse's own running text here, not a section title, so folding
        them into MySword's native title bar alongside real headings would
        lose that. hdg/suphdg still go through <TS> -- that's the only way
        MySword shows a heading at all, unlike e-Sword's always-on pericopes.
        """
        parts = []
        for cls, text in parse_headers(raw):
            if cls in _INLINE_HEADER_CLASSES:
                parts.append(f'<span class="{cls}">{text}</span><br/>')
            else:
                parts.append(f"<TS>{text}<Ts>")
        return ''.join(parts)

    def render_verse(self, tokens, header=None, note_id_map=None,
                     xrefs=None, xref_placement=0) -> str:
        """Render tokens with GBF tags for MySword interlinear display."""
        note_id_map = note_id_map or {}
        xrefs = xrefs or []
        parts = []
        if header:
            parts.append(self.render_header(header))
        if xref_placement == 1:
            parts.append(self.render_crossref(xrefs))

        for i, token in enumerate(tokens):
            next_token = tokens[i + 1] if i + 1 < len(tokens) else None

            if token.is_plain_text or not token.source_words:
                parts.append(self.transform_english(token.english, token.par_class))
                for note in token.notes:
                    seq = note_id_map.get(note['noteId'], note['noteId'])
                    parts.append(f"<RF q=N{seq}>{note['text']}<Rf> ")
            else:
                english = self.transform_english(token.english, token.par_class)
                xlits = [self.transliterate(sw.text, sw.lang, sw.is_proper, provided=sw.stem.translit,
                                               parsing=sw.parsing)
                         for sw in token.source_words]
                groups = _group_source_words(token.source_words, xlits,
                                               max(_visible_len(english), self.min_lemma_row_len))

                for gi, group in enumerate(groups):
                    segments = []
                    for sw, xlit in group:
                        strongs = sw.stem.strongs
                        strong_tag = f'<W{strongs}>' if strongs else '<span class="strong">&nbsp;</span>'
                        morph_tags = ''.join(f'<WT{code}>' for code in sw.morph_codes) or '&nbsp;'
                        segments.append(f'<lm class="purple"><ro class="bluegreen">{sw.text}</ro>{xlit}{strong_tag}{morph_tags}</lm>')
                    label = english if gi == 0 else '&nbsp;'
                    tag   = 'ilb' if gi == 0 else 'ilbc'
                    parts.append(f"<{tag}><t>{label}</t><lg>{''.join(segments)}</lg></{tag}>")
                for note in token.notes:
                    parts.append(f"<RF q={note_id_map.get(note['noteId'], note['noteId'])}>{note['text']}<Rf>")

            # A Psalm superscription (pshdg) runs across several tokens (see
            # table_composer.py's forward par_class tracking) -- add a break
            # once at the end of that run, not after every token in it, so
            # the poem body starts on its own line instead of running on.
            if token.par_class == 'pshdg' and (next_token is None or next_token.par_class != 'pshdg'):
                parts.append('<br/>')

            if not token.skip_space_after and next_token is not None:
                parts.append(' ')

        if xref_placement == 2:
            parts.append(self.render_crossref(xrefs))

        return ''.join(parts)

# ============================================================ MyBible

# Between Hebrew words that share a column: two no-break spaces, because
# MyBible drops ordinary ones there. The marks keep the words left to right.
# Use such marks nowhere else: MyBible's Windows and web versions draw them as
# boxes among English, and it sets the direction of each piece of text itself.
_MYBIBLE_SEPARATOR = '\u200e\u00a0\u00a0\u200e'
# Greek words share one <n>, because MyBible trims spaces only at its ends. They
# need no marks for their order, and Windows draws any there as small arrows.
_MYBIBLE_GREEK_SEPARATOR = '\u00a0\u00a0'

# The tables' marks where editions divide a word differently (Ἁρ¦μαγεδών, μή‿).
_WORD_DIVISION_RE = re.compile('[¦‿]')


def mybible_text(sw: SourceWord) -> str:
    """A source word in its own script, as the MyBible modules show it."""
    return _WORD_DIVISION_RE.sub('', sw.text)


def mybible_morph_key(codes: Sequence[str]) -> str:
    """A source word's morphology codes as the one key MyBible looks up:
    CW, V-HW-3MS -> CW+V-HW-3MS, with non-breaking hyphens. MyBible splits
    <m> on ordinary hyphens and explains only the first part it finds."""
    return '+'.join(codes).replace('-', '\u2011')


def mybible_links(sw: SourceWord) -> str:
    """A source word's Strong's number and morphology tags for MyBible; empty
    without a number, because <m> describes the number before it."""
    number = re.search(r'\d+', sw.stem.strongs or '')
    if not number:
        return ''
    morph = f"<m>{mybible_morph_key(sw.morph_codes)}</m>" if sw.morph_codes else ''
    return f'<S>{int(number.group())}</S>{morph}'


def mybible_transliteration(profile: VerseFormatter, sw: SourceWord) -> str:
    """A source word's transliteration, in the spelling the mode is set to.
    Composed, because MyBible moves the breathing mark to the other end of
    BSB's ’ă·šer if the ă is two characters."""
    return unicodedata.normalize('NFC', profile.transliterate(
        sw.text, sw.lang, sw.is_proper, provided=sw.stem.translit, parsing=sw.parsing))


class MyBibleReverseInterlinearFormatter(_MyBibleXrefMixin, VerseFormatter):
    """MyBible (MP) builds the columns itself: a column is some English plus
    everything up to the next English. A word's <n>s, after its links, fill
    the rows in order: the original word, then its transliteration. Before
    6.3.0 there was only one row, which shows them one after the other."""

    abbreviation   = "BRI+"
    module_name    = "Berean Reverse Interlinear Bible"
    list_title     = ("Berean Reverse Interlinear Bible (BSB 2026 with Hebrew and Greek, "
                      "Strong's numbers and grammar)")
    info_file      = "BRI_MyBible.html"
    history_file   = "BRI_MyBible.history.txt"
    style_file     = "mybible.style.json"    # its <n> is Hebrew: larger, upright, Tahoma
    summary        = ("The Berean Standard Bible in English word order, with the Hebrew, Aramaic "
                      "or Greek behind each word, and its Strong's number and grammar.")
    file_extension = ".SQLite3"
    bracket_replacement = ('<i>', '</i>')
    explanation_rows = ('Hebrew/Greek', 'Transliteration')

    def transform_english(self, text: str, par_class: str = None, is_red: bool = False) -> str:
        """As the base class, with <i> for its <span>s: no CSS here."""
        text = super().transform_english(text)
        if text and par_class in _ITALIC_PAR_CLASSES:
            text = f"<i>{re.sub('</?i>', '', text)}</i>"
        if text and is_red:
            text = f'<J>{text}</J>'
        return text

    def _source_words(self, words: Sequence[SourceWord]) -> str:
        """The words behind one column's English: links, then rows."""
        greek  = all(sw.lang == 'G' for sw in words)
        groups = [list(words)] if greek else self._share_links(words)
        gap    = _MYBIBLE_GREEK_SEPARATOR if greek else _MYBIBLE_SEPARATOR
        out = ''
        for n, group in enumerate(groups):
            links    = ''.join(mybible_links(sw) for sw in group)
            script   = gap.join(mybible_text(sw) for sw in group)
            # No direction marks in Latin script: see _MYBIBLE_SEPARATOR
            translit = _MYBIBLE_GREEK_SEPARATOR.join(mybible_transliteration(self, sw) for sw in group)
            if n:
                script, translit = gap + script, _MYBIBLE_GREEK_SEPARATOR + translit
            out += f"{links} <n>{script}</n><n>{translit}</n>"
        return out

    @staticmethod
    def _share_links(words: Sequence[SourceWord]) -> list[list[SourceWord]]:
        """The words in groups with one number each. Only a number starts the
        rows again, so a word without one (Genesis 1:11's bo) has to be in the
        same <n> as the next word that has, or else the one before."""
        groups: list[list[SourceWord]] = []
        waiting: list[SourceWord] = []
        for sw in words:
            waiting.append(sw)
            if mybible_links(sw):
                groups.append(waiting)
                waiting = []
        if waiting and groups:
            groups[-1] += waiting
        elif waiting:
            groups.append(waiting)
        return groups

    def render_verse(self, tokens, header=None, note_id_map=None,
                     xrefs=None, xref_placement=0) -> str:
        """Verse text only: headings and cross-references are rows of their
        own in MyBible (see MyBibleWriter), so they are ignored here."""
        note_id_map = note_id_map or {}
        out = ''
        i = 0
        while i < len(tokens):
            token   = tokens[i]
            english = self.transform_english(token.english, token.par_class, token.is_red)
            notes   = list(token.notes)
            last    = token
            i += 1
            if token.source_words and not token.is_plain_text:
                # Glued-on punctuation belongs to this column's English, not
                # to a new column after it.
                while (last.skip_space_after and i < len(tokens)
                       and (tokens[i].is_plain_text or not tokens[i].source_words)):
                    last = tokens[i]
                    english += self.transform_english(last.english, last.par_class, last.is_red)
                    notes += last.notes
                    i += 1
                out += f'{english}{self._source_words(token.source_words)}'
                space = ' '
            else:
                out += english
                space = '' if last.skip_space_after else ' '
            out += ''.join(f"<f>[{note_id_map.get(note['noteId'], note['noteId'])}]</f>"
                           for note in notes)
            # A Psalm superscription gets its own line, as in the other apps.
            if last.par_class == 'pshdg' and i < len(tokens) and tokens[i].par_class != 'pshdg':
                space = '<br/>'
            out += space
        return out.strip()
