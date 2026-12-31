"""
Convert Jeff A. Benner's Ancient Hebrew Lexicon of the Bible (AHLB) from its
MySword module to a MyBible (MP) Strong's lexicon.

The lexicon and its fonts are his (Copyright 2005 Jeff A. Benner) and are not
in this repository: give the script a copy of the MySword module and the
folder with its semear, semmid and semlate fonts.

What changes on the way:

- Modern Hebrew becomes Unicode. The source types it in Latin letters, in
  visual order, for a font to draw. It uses two different letter tables: one
  for the lexicon's own spellings and one for the "[df: ...]" (defective)
  spellings. MySword draws both with the first table's font, so most of its
  df spellings are wrong.
- The three ancient scripts have no Unicode characters, so they keep their
  fonts, embedded in the module's style.
- A root's article, which the source repeats for each of its Strong's
  numbers, is stored once as a content fragment and included in each entry.
- The links to the introduction's pages under every entry become one link.

Usage: python utils/build_ahlb_module.py AHLB.dct.mybible fonts/ [output file]
"""
import argparse
import base64
import re
import sqlite3
import sys
from collections import Counter
from collections.abc import Collection
from html import escape
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from heb_devotional.mybible import convert_links  # noqa: E402

FONTS = ('semear', 'semmid', 'semlate')

# The letters of the semmod font. Capitals are the forms that end a word.
_MAIN = dict(zip('abcdefghiklmnopqrstuwxyz', 'א ב ג ד ה ו ע ח י כ ל מ נ ע פ ק ר ש ת ט שׂ ס צ ז'.split()))
_FINALS = {'K': 'ך', 'M': 'ם', 'N': 'ן', 'P': 'ף'}
MAIN_LETTERS = _MAIN | {k.upper(): v for k, v in _MAIN.items()} | _FINALS | {'Y': 'ץ'}

# The letters of the [df: ...] spellings, found by matching them with the
# spellings of their Strong's numbers.
DF_LETTERS = dict(zip('abgdhwzxjyklmnoepuqrRsSvVt',
                      'א ב ג ד ה ו ז ח ט י כ ל מ נ ס ע פ צ ק ר ר ש ש ש שׂ ת'.split())) | _FINALS | {'U': 'ץ'}

# Text after which spellings use DF_LETTERS, up to the closing bracket. The
# second is a note under H6495.
_DF_START_RE = re.compile(r'\[df:|\[Written as two words in the Masoretic text')


def _hebrew_span(text: str) -> str:
    return f'<span class="heb" dir="rtl">{text}</span>'


# Hebrew in the introduction that is in neither table: three pointed words typed
# for yet another font (page 15), and a [df: ...] example that uses the main
# table (page 16).
_FIXES = {
    "<span class='semmod'>l<strong>O</strong>K</span>": _hebrew_span('כֹּל'),
    "<span class='semmod'>b<strong>O</strong>q][;y yeh<strong>o </strong>l./a</span>": _hebrew_span('אֱלֹהֵי יַעֲקֹב'),
    "<span class='semmod'>a<strong>o </strong>l.w</span>": _hebrew_span('וְלֹא'),
    "[df: <span class='semmod'>Pc</span>]": f"[df: {_hebrew_span('גף')}]",
}

# MyBible's mark for a Strong's lexicon's topics that aren't Strong's numbers.
TOPIC_MARK = '\u2042'
FRONT_PAGE = f'{TOPIC_MARK}AHLB'

_TITLE = 'Ancient Hebrew Lexicon of the Bible'
_NOTICE = ('Copyright © 2005 Jeff A. Benner. Any part of this book may be copied for '
           'non-profit educational purposes only, without prior permission.')
_CSS = (' .semear, .semmid, .semlate {font-size:125%;}'
        ' .heb {font-size:115%;}'
        ' img {background:#fff;}')
_VOID_TAGS = frozenset({'br', 'hr', 'img'})
_ENTRY_RE = re.compile(r'\s*(<p>.*?</p>)(.*?)(?:<p>\s*_{5,}.*)?\Z', re.S)


def decode_hebrew(text: str, letters: dict[str, str]) -> str:
    """Unicode for Hebrew typed in Latin letters in visual order. '%', which
    ends most words, draws nothing. Raises ValueError for a character that
    the letter table doesn't have."""
    try:
        return ''.join(ch if ch.isspace() else letters[ch] for ch in reversed(text.replace('%', '')))
    except KeyError as error:
        raise ValueError(f'No Hebrew letter for {error} in {text!r}') from None


class _Converter(HTMLParser):
    """Writes the source's HTML again with its tags properly nested and its
    modern Hebrew in Unicode."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.out: list[str] = []
        self._open: list[tuple[str, str | None]] = []   # tag, class
        self._in_df = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        css_class = dict(attrs).get('class')
        if css_class == 'semmod':
            attrs = [('class', 'heb'), ('dir', 'rtl')]
        self.out.append('<' + tag + ''.join(f' {k}="{escape(v or "")}"' for k, v in attrs) + '>')
        if tag not in _VOID_TAGS:
            self._open.append((tag, css_class))

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag: str) -> None:
        if tag == 'p':
            self._in_df = False
        if any(tag == name for name, _ in self._open):   # else it has nothing to close
            while self._close_last() != tag:
                pass

    def handle_data(self, data: str) -> None:
        css_class = next((c for _, c in reversed(self._open) if c), None)
        if css_class == 'semmod':
            # Some have the text's closing bracket inside.
            word = data.rstrip('] ')
            rest = data[len(word):]
            self.out.append(decode_hebrew(word, DF_LETTERS if self._in_df else MAIN_LETTERS))
            if rest:
                self.handle_endtag('span')
                self.handle_data(rest)
            return
        if css_class in FONTS:
            data = data.replace('%', '')
        starts = [match.start() for match in _DF_START_RE.finditer(data)]
        if starts or ']' in data:
            self._in_df = max(starts, default=-1) > data.rfind(']')
        self.out.append(escape(data, quote=False))

    def finish(self) -> str:
        """The converted HTML, with whatever was left open closed."""
        self.close()
        while self._open:
            self._close_last()
        return ''.join(self.out)

    def _close_last(self) -> str:
        tag = self._open.pop()[0]
        self.out.append(f'</{tag}>')
        return tag


def convert_html(html: str) -> str:
    """One piece of the MySword module's HTML as MyBible's."""
    for typed, fixed in _FIXES.items():
        html = html.replace(typed, fixed)
    converter = _Converter()
    converter.feed(html)
    return convert_links(converter.finish())


def split_entry(html: str) -> tuple[str, str]:
    """A Strong's entry's heading and its root's article, without the links to
    the introduction that follow them."""
    match = _ENTRY_RE.match(html)
    if match is None:
        raise ValueError(f'Not a lexicon entry: {html[:80]!r}')
    return match[1], match[2]


def font_css(fonts_dir: Path) -> str:
    """Style rules that hold the ancient scripts' fonts themselves."""
    rules = []
    for name in FONTS:
        data = base64.b64encode((fonts_dir / f'{name}.ttf').read_bytes()).decode('ascii')
        rules.append(f"@font-face {{font-family:'{name}'; src:url(data:font/ttf;base64,{data}) format('truetype');}}"
                     f" .{name} {{font-family:'{name}';}}")
    return ' '.join(rules)


def _front_page(topics: Collection[str]) -> str:
    links = ''.join(f'<p><a href="S:{TOPIC_MARK}{topic}">{topic.partition("-")[2]}</a></p>' for topic in topics)
    return f'<h2>{_TITLE}</h2><p>Jeff A. Benner</p>{links}<p>{_NOTICE}</p>'


def build_module(source: Path, fonts_dir: Path, output_path: Path, *,
                 only: Collection[str] | None = None, title: str = _TITLE,
                 front_page: str = '', extra_css: str = '') -> int:
    """Write the lexicon as a MyBible module and return its number of Strong's
    entries. The file name must end in '.dictionary.SQLite3'. For a test
    module, `only` limits it to some of the source's entries and `front_page`
    and `extra_css` add to the front page and the style."""
    with sqlite3.connect(f'{source.resolve().as_uri()}?mode=ro', uri=True) as src:
        rows = src.execute('SELECT word, data FROM dictionary ORDER BY rowid').fetchall()
    if only is not None:
        if missing := set(only) - {word for word, _ in rows}:
            raise ValueError(f'Not in {source.name}: {", ".join(sorted(missing))}')
        rows = [row for row in rows if row[0] in only]
    entries = {word: split_entry(html) for word, html in rows if re.fullmatch(r'H\d+', word)}
    topics = {word: html for word, html in rows if word not in entries}

    uses = Counter(article for _, article in entries.values())
    fragments = {article: f'root-{i}' for i, article in enumerate((a for a, n in uses.items() if n > 1), 1)}
    about = f'<p><a href="S:{FRONT_PAGE}">About this lexicon</a></p>'

    pages = [(FRONT_PAGE, front_page + _front_page(topics))]
    pages += [(TOPIC_MARK + word, convert_html(html) + about) for word, html in topics.items()]
    for word, (heading, article) in entries.items():
        body = (f'<!-- INCLUDE({fragments[article]}) TEXTUAL(true) -->' if article in fragments
                else convert_html(article))
        pages.append((word, convert_html(heading) + body + about))

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.unlink(missing_ok=True)
    conn = sqlite3.connect(output_path)
    conn.executescript('''
        CREATE TABLE info (name TEXT, value TEXT);
        CREATE TABLE dictionary (topic TEXT, definition TEXT NOT NULL, short_definition TEXT,
                                 lexeme TEXT, transliteration TEXT, pronunciation TEXT);
        CREATE UNIQUE INDEX dictionary_topic ON dictionary (topic ASC);
        CREATE TABLE content_fragments (id TEXT, fragment TEXT);
        CREATE UNIQUE INDEX content_fragments_index ON content_fragments (id);
    ''')
    conn.executemany('INSERT INTO info VALUES (?,?)', {
        'language':          'en',
        'articles_language': 'en',
        'description':       title,
        'detailed_info':     f'<h2>{_TITLE}</h2><p>Jeff A. Benner, 2005</p><p>{_NOTICE}</p>',
        'origin':            ('Jeff A. Benner, Ancient Hebrew Research Center. Converted with his permission from '
                              'the MySword module by https://github.com/scottrbailey/intralinear-bible'),
        'russian_numbering': 'false',
        'is_strong':         'true',
        'type':              'strong lexicon',
        'default_topic':     FRONT_PAGE,
        'html_style':        font_css(fonts_dir) + _CSS + extra_css,
    }.items())
    conn.executemany('INSERT INTO dictionary (topic, definition) VALUES (?,?)', pages)
    conn.executemany('INSERT INTO content_fragments VALUES (?,?)',
                     [(name, convert_html(article)) for article, name in fragments.items()])
    conn.commit()
    conn.execute('VACUUM')
    conn.close()
    return len(entries)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description="Convert the AHLB's MySword module to a MyBible Strong's lexicon.")
    parser.add_argument('source', type=Path, help='AHLB.dct.mybible')
    parser.add_argument('fonts', type=Path, help='folder with semear.ttf, semmid.ttf and semlate.ttf')
    parser.add_argument('output', type=Path, nargs='?',
                        default=ROOT / 'output' / 'mybible' / 'AHLB.dictionary.SQLite3')
    args = parser.parse_args()
    print(f'Wrote {build_module(args.source, args.fonts, args.output)} entries to {args.output}')
