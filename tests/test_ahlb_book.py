"""
Tests for restoring the AHLB's lost text from the printed book.
Run with: pytest tests/test_ahlb_book.py

The book isn't in the repository, so these use made-up articles and a small
PDF page with its layout.
"""
import sys
from pathlib import Path

import pytest

pymupdf = pytest.importorskip('pymupdf')

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'utils'))

import ahlb_book  # noqa: E402
from ahlb_book import (  # noqa: E402
    Run, article_words, read_articles, restore_article, restore_entries, semitic_letters,
)

BOOK = [
    '<p><strong>1999) </strong>ac:<strong> Turn </strong>ab:<strong> Fear: </strong>A made-up root.</p>',
    "<p style='margin-left:1.8em'><strong>A)</strong> ab:<strong> Bear: </strong>Another line.</p>",
    "<p style='margin-left:3.6em'><strong>V)</strong><strong> - Dread:</strong> [freq. 2] |kjv: dread| str: 1</p>",
    "<p style='margin-left:3.6em'><strong>N</strong>m<strong>)</strong> Noun: [ms: <span class='semmod'>ba</span>] "
    '[freq. 3] |kjv: noun| str: 2</p>',
]


@pytest.mark.parametrize('glyphs, letters', [
    ('9V\x08', 'Ur'),      # \x08 is the mark that draws nothing
    (' ,MV\x08', 'Hir'),
    ('$HE\x03', 'Ada'),    # $ is a capital aleph
])
def test_semitic_letters(glyphs: str, letters: str) -> None:
    assert semitic_letters(glyphs) == letters


def test_article_words_ignore_the_two_sources_styles() -> None:
    module = "<p>A2001 &nbsp; <span class='semear'>Pla%</span>(x) - str: 5 </p>"
    book = "<p>2001 <span class='semear'>Pla</span> (x) \u2014 {str: 5}</p>"
    assert article_words(module) == article_words(book) == ['2001', 'Pla', 'x', 'str', '5']


def test_restores_a_cut_off_passage_that_swallowed_paragraphs() -> None:
    # Everything from 'ar:' to the next ']' is gone.
    article = ('<p>1999) ac:<strong> Turn </strong>ab:<strong> F |kjv: dread| str: 1 </strong></p>'
               '<p>Nm) Noun: [freq. 3] |kjv: noun| str: 2</p>')
    # 'freq. 2]' went too, up to its bracket.
    assert restore_article(article, BOOK) == ''.join(BOOK)


def test_keeps_the_text_of_paragraphs_that_lost_nothing() -> None:
    article = '<p><strong>1999)  </strong>ac: Turn ab: Fear: A made-up root. </p>' + ''.join(BOOK[1:])
    assert restore_article(article, BOOK) == article


@pytest.mark.parametrize('source, printed, expected', [
    # A lost indent
    ('<p><strong>V) </strong>Dread </p>', "<p style='margin-left:3.6em'><strong>V)</strong> Dread</p>",
     "<p style='margin-left:3.6em'><strong>V) </strong>Dread </p>"),
    # A line break after the indent, and a plain label
    ("<p style='margin-left:1.8em'>\r\nH) Dread </p>", "<p style='margin-left:1.8em'><strong>H)</strong> Dread</p>",
     "<p style='margin-left:1.8em'><strong>H)</strong> Dread </p>"),
    # A label with only its bracket in bold
    ('<p>af1<strong>) </strong>Dread </p>', '<p><strong>a</strong>f1<strong>)</strong> Dread</p>',
     '<p><strong>a</strong>f1<strong>) </strong>Dread </p>'),
    # An empty paragraph
    ('<p>Dread</p><p>&nbsp;</p>', '<p>Dread</p>', '<p>Dread</p>'),
])
def test_takes_the_books_layout(source: str, printed: str, expected: str) -> None:
    assert restore_article(source, [printed]) == expected


def test_keeps_a_paragraph_with_words_that_the_book_lacks() -> None:
    article = '<p>see also: AHLB#: 1234</p><p>1999) ac: Turn ab: Something new.</p>' + ''.join(BOOK[1:])
    assert restore_article(article, BOOK) == article


def test_article_that_the_book_lacks_stays() -> None:
    assert restore_article('<p>1998) ac: Turn</p>', []) == '<p>1998) ac: Turn</p>'


@pytest.fixture
def book(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A page with a root in each column, the first with a stray end mark."""
    pdf = tmp_path / 'book.pdf'
    with pymupdf.open() as doc:
        page = doc.new_page(width=432, height=648)
        for x, y, font, text in [
            (40, 30, 'helv', 'Running title'),
            (40, 100, 'hebo', '1001)'), (75, 100, 'helv', 'ac: Turn ab: Fear: A made-'),
            (40, 112, 'helv', 'up root.'),
            (58, 124, 'hebo', 'V)'), (75, 124, 'helv', 'Dread: [freq. 1] |kjv:'),
            (97, 130.5, 'helv', '~~~~~~~~'),
            (76, 137, 'helv', 'dread| {str: 7}'),
            (97, 149, 'helv', '~~~~~~~~'),
            (40, 161, 'helv', 'A heading'),
            (223, 100, 'hebo', '1002)'), (258, 100, 'helv', 'ac: Go'),
        ]:
            page.insert_text((x, y), text, fontname=font, fontsize=10)
        doc.save(pdf)
    monkeypatch.setattr(ahlb_book, 'LEXICON_PAGES', range(1, 2))
    return pdf


def test_read_articles(book: Path) -> None:
    articles = read_articles(book)
    assert list(articles) == ['1001', '1002']
    root, verb = articles['1001']
    assert root == '<p><strong>1001)</strong> ac: Turn ab: Fear: A made-up root.</p>'
    assert verb == "<p style='margin-left:1.8em'><strong>V)</strong> Dread: [freq. 1] |kjv: dread| str: 7</p>"


def test_restore_entries(book: Path) -> None:
    whole, cut = '<p><strong>1002)</strong> ac: Go</p>', '<p>1001) ac: Turn ab: F |kjv: dread| str: 7</p>'
    restored = restore_entries([whole, cut], book)
    assert restored[whole] == whole
    assert restored[cut] == ''.join(read_articles(book)['1001'])


def test_keeps_a_space_that_is_set_in_a_hebrew_font() -> None:
    line = [Run(40, 55, 100, 'Times', 'The'), Run(55, 59, 100, 'SemiticEarly', ' '),
            Run(59, 66, 100, 'SemiticEarly', 'V'), Run(66, 90, 100, 'Times', ' is')]
    assert ahlb_book._paragraph_html([line]).strip() == "The <span class='semear'>r</span> is"
