"""
Write a corrected copy of the MySword module of Jeff A. Benner's Ancient Hebrew
Lexicon of the Bible (AHLB).

It stays the same module, with the same name and fonts. What changes:

- The text and spellings that the module lost from its articles are restored
  from a PDF of the printed book, with the book's layout (see ahlb_book.py).
- The defective, Masoretic and Aramaic spellings ('[df: ...]', '[ms: ...]' and
  '[ar: ...]') become Unicode. They are typed for a font that the module
  doesn't have, so MySword drew most of them wrong.
- The introduction's lost Greek letters and a few misspellings are fixed.
- The 16 links to the introduction under every entry, a fifth of the module's
  size, become one link to a new page that has them. The introduction's pages
  have that link too.

The module and the book are his (Copyright 2005 Jeff A. Benner) and are not in
this repository. Needs Pillow and PyMuPDF (pip install pillow pymupdf).
Usage: python utils/build_ahlb_mysword.py AHLB.dct.mybible book.pdf [output file]
"""
import argparse
import re
import shutil
import sqlite3
from collections.abc import Iterable
from datetime import date
from pathlib import Path

from ahlb_book import restore_entries
from build_ahlb_module import (
    DF_LETTERS, LEXICON_TITLE, NOTICE, ROOT, decode_hebrew, fix_mistakes, hebrew_span, split_entry,
)

VERSION = '1.1'
_CHANGES = ('Version {}: text, spellings and layout that were missing from version {} restored from the '
            'printed book, the [df], [ms] and [ar] spellings changed to Unicode Hebrew, and the links to the '
            'other topics moved to a page of their own.')
_CSS = '\n.heb{font-size:115%;}'

# The new page's name sorts it before '01-Title Page'.
ABOUT_PAGE = '00-About this Lexicon'
_ABOUT_LINK = f"<p>\r\n___________________</p><p><a href='#d{ABOUT_PAGE}'>About this lexicon</a></p>"
_TOPIC_LINKS_RE = re.compile(r'<p>\s*_{5,}\s*</p>\s*<p>\s*Other Topics:.*\Z', re.S)

# Some notes have their closing bracket inside the span.
_BRACKET_IN_SPAN_RE = re.compile(r"(<span class='semmod'>[^<\]]*)(\]\s*)</span>")
_NOTE_RE = re.compile(r'\[(?:df|ms|ar):[^\]]*\]')
_TYPED_RE = re.compile(r"<span class='semmod'>([^<]*)</span>")


def notes_to_unicode(html: str) -> str:
    """HTML with the Hebrew of its df, ms and ar notes in Unicode."""
    html = _BRACKET_IN_SPAN_RE.sub(r'\1</span>\2', html)
    return _NOTE_RE.sub(
        lambda note: _TYPED_RE.sub(lambda word: hebrew_span(decode_hebrew(word[1], DF_LETTERS)), note[0]), html)


def _about_page(topics: Iterable[str]) -> str:
    links = ''.join(f"<p><a href='#d{topic}'>{topic.partition('-')[2]}</a></p>" for topic in topics)
    return f'<h2>{LEXICON_TITLE}</h2><p>Jeff A. Benner</p>{links}<p>{NOTICE}</p>'


def build_mysword(source: Path, book: Path, output_path: Path) -> int:
    """Write a corrected copy of the MySword module and return how many of its
    entries and pages changed. The file name must end in '.dct.mybible'."""
    if output_path.resolve() == source.resolve():
        raise ValueError('The corrected module would replace its source')
    output_path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, output_path)
    conn = sqlite3.connect(output_path)
    rows = dict(conn.execute('SELECT word, data FROM dictionary'))
    articles = {word: split_entry(html)[1] for word, html in rows.items() if re.fullmatch(r'H\d+', word)}
    restored = restore_entries(set(articles.values()), book)

    changed = []
    for word, html in rows.items():
        article = articles.get(word)
        new = html.replace(article, restored[article]) if article else html
        new = notes_to_unicode(fix_mistakes(new))
        new = _TOPIC_LINKS_RE.sub('', new) + _ABOUT_LINK
        if new != html:
            changed.append((new, word))
    conn.executemany('UPDATE dictionary SET data = ? WHERE word = ?', changed)
    conn.execute('INSERT INTO dictionary (word, data) VALUES (?, ?)',
                 (ABOUT_PAGE, _about_page(word for word in rows if word not in articles)))

    old_version, comments, css = conn.execute('SELECT version, comments, customcss FROM details').fetchone()
    conn.execute('UPDATE details SET version = ?, versiondate = ?, comments = ?, customcss = ?',
                 (VERSION, date.today().isoformat(), f'{comments}\n{_CHANGES.format(VERSION, old_version)}', css + _CSS))
    conn.commit()
    conn.execute('VACUUM')
    conn.close()
    return len(changed)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description="Write a corrected copy of the AHLB's MySword module.")
    parser.add_argument('source', type=Path, help='AHLB.dct.mybible')
    parser.add_argument('book', type=Path, help='PDF of the printed book')
    parser.add_argument('output', type=Path, nargs='?', default=ROOT / 'output' / 'mysword' / 'AHLB.dct.mybible')
    args = parser.parse_args()
    print(f'Changed {build_mysword(args.source, args.book, args.output)} entries and pages in {args.output}')
