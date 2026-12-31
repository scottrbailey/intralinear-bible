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
  fonts, in two ways. The module comes in a bundle that installs them, because
  the MyBible app doesn't show a font embedded in the module's style. The style
  has them too, because MyBible's web version doesn't find the installed ones.
- MyBible's lexicon window ignores margins, tables and picture sizes (also
  tried), so indents become spaces, a table's rows become lines, and small
  pictures get a wide white margin, which keeps them from filling the window.
  Only a paragraph's first line can be indented, so color marks the child roots.
- A root's article, which the source repeats for each of its Strong's
  numbers, is stored once as a content fragment and included in each entry.
- Greek letters that the source lost in the introduction are restored.
- With a PDF of the printed book, so is the text that the source lost from its
  articles (see ahlb_book.py). Without it the module has gaps.
- The links to the introduction's pages under every entry become one link.

Needs Pillow, and PyMuPDF for the book (pip install pillow pymupdf).
Usage: python utils/build_ahlb_module.py AHLB.dct.mybible fonts/ [output file] [--book book.pdf]
"""
import argparse
import base64
import io
import re
import sqlite3
import sys
import zipfile
from collections import Counter
from collections.abc import Collection
from html import escape
from html.parser import HTMLParser
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from heb_devotional.mybible import convert_links  # noqa: E402

FONTS = ('semear', 'semmid', 'semlate')

# The letters of the semmod font. Capitals are the forms that end a word.
_MAIN = dict(zip('abcdefghiklmnopqrstuwxyz', 'א ב ג ד ה ו ע ח י כ ל מ נ ע פ ק ר ש ת ט שׂ ס צ ז'.split()))
_FINALS = {'K': 'ך', 'M': 'ם', 'N': 'ן', 'P': 'ף'}
MAIN_LETTERS = _MAIN | {k.upper(): v for k, v in _MAIN.items()} | _FINALS | {'Y': 'ץ'}

# The letters of the [df: ...], [ms: ...] and [ar: ...] spellings, found by matching them with the
# spellings of their Strong's numbers.
DF_LETTERS = dict(zip('abgdhwzxjyklmnoepuqrRsSvVt',
                      'א ב ג ד ה ו ז ח ט י כ ל מ נ ס ע פ צ ק ר ר ש ש ש שׂ ת'.split())) | _FINALS | {'U': 'ץ'}


def hebrew_span(text: str) -> str:
    """Unicode Hebrew as the converted HTML has it."""
    return f'<span class="heb" dir="rtl">{text}</span>'


# Hebrew that is in neither table, or not in the one its place suggests: three
# pointed words typed for yet another font (page 15), a [df: ...] example that
# uses the main table (page 16), and a note under H6495 that uses the df one.
# Last, a misspelling: Baal without its ayin, in a table of names with ayin (page 7).
_FIXES = {
    "<span class='semmod'>l<strong>O</strong>K</span>": hebrew_span('כֹּל'),
    "<span class='semmod'>b<strong>O</strong>q][;y yeh<strong>o </strong>l./a</span>": hebrew_span('אֱלֹהֵי יַעֲקֹב'),
    "<span class='semmod'>a<strong>o </strong>l.w</span>": hebrew_span('וְלֹא'),
    "[df: <span class='semmod'>Pc</span>]": f"[df: {hebrew_span('גף')}]",
    "<span class='semmod'>xwq</span> <span class='semmod'>xqp</span>": hebrew_span('פקח קוח'),
    "<span class='semmod'>ew</span><span class='semmod'>S</span><span class='semmod'></td>"
    "<td>ex</span><span class='semmod'>S</span><span class='semmod'></span></td>":
        f"{hebrew_span('שׁשׂה')}</td><td>{hebrew_span('שׁסה')}</td>",
    "<span class='semmod'>ew</span><span class='semmod'>S</span>": hebrew_span('שׁשׂה'),
    "(<span class='semmod'>S</span>) and called": f"({hebrew_span('שׁ')}) and called",
    '|kjv: ee, chase': '|kjv: flee, chase',
    "<span class='semmod'>lfb</span></td><td>ba`al": hebrew_span('בעל') + '</td><td>ba`al',
}

# Greek that the MySword module lost, mostly to question marks. The names and
# the xi are as in the e-Sword module, which has them in Latin letters for a
# Greek font ('Astarwq'); the other letters follow from their sentences.
_GREEK = {
    'letter “Gamma” (G or ?)': 'letter “Gamma” (Γ or γ)',
    '<td>?aa?</td>': '<td>Βααλ</td>',
    '<td>?a?aaµ</td>': '<td>Βαλααμ</td>',
    '<td>?sta???</td>': '<td>Ασταρωθ</td>',
    '<td>G?µ?µµaf</td>': '<td>Γομορρας</td>',
    '<td>Gs?a?</td>': '<td>Γαζαν</td>',
    '<td>F????</td>': '<td>Φογωρ</td>',
    'became the Greek G (a reversal': 'became the Greek Γ (a reversal',
    'became the T, Theta': 'became the Θ, Theta',
    'to become the letter ß': 'to become the letter β',
    'origin of the Greek letter ?, The Roman D': 'origin of the Greek letter Δ, The Roman D',
    'to become the ? (reversed': 'to become the Ε (reversed',
    'the Greek and Roman ?.': 'the Greek and Roman Ι.',
    'origin of the Greek ? (upside down)': 'origin of the Greek Λ (upside down)',
    'becoming the ? and ?. The Greek letter ? became': 'becoming the ξ and Ξ. The Greek letter Ξ became',
    'became the Greek ? and the Latin O': 'became the Greek Ο and the Latin O',
    'became the Greek ? and the Latin P': 'became the Greek Π and the Latin P',
    'Greek letter ? and the Latin R': 'Greek letter Ρ and the Latin R',
    'Greek letter S and the Latin S': 'Greek letter Σ and the Latin S',
    'Greek letter ? and the Latin T': 'Greek letter Τ and the Latin T',
}

# A word cut into two spans, and a span that starts in one cell of a table and
# ends in the next.
_SPLIT_WORD = "</span><span class='semmod'>"
_CELLS_SHARE_SPAN_RE = re.compile(r"(<span class='semmod'>[A-Za-z]*)</td><td>([A-Za-z]+)</span>")

# MyBible's mark for a Strong's lexicon's topics that aren't Strong's numbers.
TOPIC_MARK = '\u2042'
FRONT_PAGE = f'{TOPIC_MARK}AHLB'

LEXICON_TITLE = 'Ancient Hebrew Lexicon of the Bible'
NOTICE = ('Copyright © 2005 Jeff A. Benner. Any part of this book may be copied for '
          'non-profit educational purposes only, without prior permission.')
_CSS = (' .semear, .semmid, .semlate {font-size:125%;}'
        ' .heb {font-size:115%;}')
_INDENTS = {'1.8': '&nbsp;' * 4, '3.6': '&nbsp;' * 8}
_PICTURE_WIDTH = 300
# A child root's line, up to its transliteration: 'A) <pictographs> (<Hebrew> GM)'.
# Words can have the same indent, but only roots have 'ac:' (action) next.
_CHILD_ROOT_RE = re.compile(r'(<p>(?:&nbsp;){4}\s*)((?:<strong>)?[A-N]\)[^()]*\([^()]*\))(?=\s*ac:)')
_CHILD_ROOT_COLOR = '2'   # the green of MyBible's current theme; its blue looks like a link
_HEBREW_START = '<span class="heb"'
_HEBREW_END_RE = re.compile(_HEBREW_START + r'[^>]*>[^<]*</span>\Z')
_INDENT_RE = re.compile(r'<p style="margin-left:(1\.8|3\.6)em">')
_EMPTY_SPAN_RE = re.compile(r'<span[^>]*></span>')
_TABLE_RE = re.compile(r'<table[^>]*>((?:(?!<table).)*?)</table>', re.S)
_ROW_EDGE_RE = re.compile(r'</?tr[^>]*>')
_CELL_RE = re.compile(r'<t[dh][^>]*>(.*?)</t[dh]>', re.S)
_PICTURE_RE = re.compile(r'<img src="data:image/\w+;base64,([^"]+)"[^>]*>')
_TABLE_PARTS = frozenset({'tr', 'td', 'th'})
_DF_NOTES = ('[df:', '[ms:', '[ar:')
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
        names = [name for name, _ in self._open]
        if tag in _TABLE_PARTS and 'table' in names:   # it can't close an outer table's
            names = names[len(names) - names[::-1].index('table'):]
        if tag in names:   # else it has nothing to close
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
        start, end = max(data.rfind(note) for note in _DF_NOTES), data.rfind(']')
        if start != end:
            self._in_df = start > end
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


def _table_lines(match: re.Match) -> str:
    """An innermost table as a paragraph with a line for each row."""
    rows = []
    for row in _ROW_EDGE_RE.split(match[1]):
        # The only paragraphs in a cell are the tables that were in it.
        cells = [cell.replace('<p>', '<br>').replace('</p>', '').strip() for cell in _CELL_RE.findall(row)]
        if any(cells):
            rows.append((cells, '<th' in row))
    if not rows:
        return ''
    titles = rows[0][0]
    lines = []
    for cells, is_heading in rows:
        line = ''
        for i, cell in enumerate(cells):
            if not cell:
                continue
            if _HEBREW_END_RE.search(line) and cell.startswith(_HEBREW_START):
                # With no Latin letter between them, two Hebrew cells would
                # change places. MyBible draws direction marks as arrows.
                line += f' | {titles[i]}: ' if len(titles) == len(cells) and cells is not titles \
                    and not titles[i].startswith('<') else ' or '
            elif line:
                line += ' | '
            line += re.sub(r'<br>', ' ', cell) if is_heading else cell
        lines.append(f'<b>{line}</b>' if is_heading else line)
    return f'<p>{"<br>".join(lines)}</p>'


def _widen_picture(match: re.Match) -> str:
    """The picture at the left of a white one of at least _PICTURE_WIDTH."""
    picture = Image.open(io.BytesIO(base64.b64decode(match[1]))).convert('RGBA')
    canvas = Image.new('RGB', (max(_PICTURE_WIDTH, picture.width), picture.height), 'white')
    canvas.paste(picture, (0, 0), picture)
    data = io.BytesIO()
    canvas.save(data, 'PNG', optimize=True)
    return f'<img src="data:image/png;base64,{base64.b64encode(data.getvalue()).decode("ascii")}">'


def fix_mistakes(html: str) -> str:
    """The MySword module's HTML without its known mistakes in single words."""
    for typed, fixed in (_FIXES | _GREEK).items():
        html = html.replace(typed, fixed)
    return html


def convert_html(html: str) -> str:
    """One piece of the MySword module's HTML as MyBible's."""
    html = fix_mistakes(html)
    html = _CELLS_SHARE_SPAN_RE.sub(r"\1</span></td><td><span class='semmod'>\2</span>", html)
    converter = _Converter()
    converter.feed(html.replace(_SPLIT_WORD, ''))
    html = _EMPTY_SPAN_RE.sub('', convert_links(converter.finish()))
    while _TABLE_RE.search(html):   # a cell can hold a table
        html = _TABLE_RE.sub(_table_lines, html)
    html = _INDENT_RE.sub(lambda match: '<p>' + _INDENTS[match[1]], html)
    html = _CHILD_ROOT_RE.sub(rf'\1<font color="{_CHILD_ROOT_COLOR}">\2</font>', html)
    return _PICTURE_RE.sub(_widen_picture, html)


def split_entry(html: str) -> tuple[str, str]:
    """A Strong's entry's heading and its root's article, without the links to
    the introduction that follow them."""
    match = _ENTRY_RE.match(html)
    if match is None:
        raise ValueError(f'Not a lexicon entry: {html[:80]!r}')
    return match[1], match[2]


def font_css(fonts_dir: Path | None = None) -> str:
    """Style rules for the ancient scripts. MyBible finds a font by its file
    name in user/fonts, where the bundle puts it. With the fonts' folder, the
    rules also have a copy of each font for MyBible's web version."""
    rules = []
    for name in FONTS:
        source = f'url("{name}.ttf")'
        if fonts_dir is not None:
            data = base64.b64encode((fonts_dir / f'{name}.ttf').read_bytes()).decode('ascii')
            source += f', url(data:font/ttf;base64,{data})'
        rules.append(f"@font-face {{font-family:'{name}'; src:{source};}} .{name} {{font-family:'{name}';}}")
    return ' '.join(rules)


def _front_page(topics: Collection[str]) -> str:
    links = ''.join(f'<p><a href="S:{TOPIC_MARK}{topic}">{topic.partition("-")[2]}</a></p>' for topic in topics)
    return f'<h2>{LEXICON_TITLE}</h2><p>Jeff A. Benner</p>{links}<p>{NOTICE}</p>'


def build_module(source: Path, output_path: Path, *,
                 fonts_dir: Path | None = None, book: Path | None = None,
                 only: Collection[str] | None = None, title: str = LEXICON_TITLE,
                 front_page: str = '', extra_css: str = '') -> int:
    """Write the lexicon as a MyBible module and return its number of Strong's
    entries. The file name must end in '.dictionary.SQLite3'. `fonts_dir` has
    the fonts to embed for MyBible's web version, and `book` is the PDF to
    restore the source's lost text from. For a test module, `only` limits it to
    some of the source's entries and `front_page` and `extra_css` add to the
    front page and the style."""
    with sqlite3.connect(f'{source.resolve().as_uri()}?mode=ro', uri=True) as src:
        rows = src.execute('SELECT word, data FROM dictionary ORDER BY rowid').fetchall()
    if only is not None:
        if missing := set(only) - {word for word, _ in rows}:
            raise ValueError(f'Not in {source.name}: {", ".join(sorted(missing))}')
        rows = [row for row in rows if row[0] in only]
    entries = {word: split_entry(html) for word, html in rows if re.fullmatch(r'H\d+', word)}
    topics = {word: html for word, html in rows if word not in entries}

    if book is not None:
        from ahlb_book import restore_entries   # needs PyMuPDF, which nothing else here does
        restored = restore_entries({article for _, article in entries.values()}, book)
        entries = {word: (heading, restored[article]) for word, (heading, article) in entries.items()}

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
        'detailed_info':     f'<h2>{LEXICON_TITLE}</h2><p>Jeff A. Benner, 2005</p><p>{NOTICE}</p>',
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


def bundle_module(module: Path, fonts_dir: Path) -> Path:
    """Zip a finished module with its fonts as <name>.bundle.zip beside it, the
    form in which MyBible installs both. Returns the bundle's path."""
    bundle = module.with_name(module.name.replace('.dictionary.SQLite3', '.bundle.zip'))
    with zipfile.ZipFile(bundle, 'w', zipfile.ZIP_DEFLATED) as zf:
        zf.write(module, arcname=module.name)
        for name in FONTS:
            zf.write(fonts_dir / f'{name}.ttf', arcname=f'user/fonts/{name}.ttf')
    return bundle


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description="Convert the AHLB's MySword module to a MyBible Strong's lexicon.")
    parser.add_argument('source', type=Path, help='AHLB.dct.mybible')
    parser.add_argument('fonts', type=Path, help='folder with semear.ttf, semmid.ttf and semlate.ttf')
    parser.add_argument('output', type=Path, nargs='?',
                        default=ROOT / 'output' / 'mybible' / 'AHLB.dictionary.SQLite3')
    parser.add_argument('--book', type=Path, help='PDF of the printed book, to restore lost text from')
    args = parser.parse_args()
    print(f'Wrote {build_module(args.source, args.output, fonts_dir=args.fonts, book=args.book)} entries to {args.output}')
    print(f'Bundled it as {bundle_module(args.output, args.fonts)}')
