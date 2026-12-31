"""
Tests for the AHLB's conversion from MySword to MyBible.
Run with: pytest tests/test_build_ahlb_module.py

The lexicon and its fonts aren't in the repository, so these use a few
made-up entries in its markup.
"""
import sqlite3
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'utils'))

from build_ahlb_module import (  # noqa: E402
    DF_LETTERS, FONTS, FRONT_PAGE, MAIN_LETTERS, TOPIC_MARK, build_module,
    convert_html, decode_hebrew, split_entry,
)

FOOTER = "<p>\n___________________</p><p>\nOther Topics:</p><p><a href='#d01-Title Page'>01-Title</a></p>"


def _entry(number: int, article: str) -> str:
    return f'<p>\n<strong>Strongs #{number}: AHLB#: 1</strong></p>{article}{FOOTER}'


@pytest.mark.parametrize('typed, letters, hebrew', [
    ('Nfmca%', MAIN_LETTERS, 'אגמון'),
    ('Tisar%', MAIN_LETTERS, 'ראשית'),
    ('lle', MAIN_LETTERS, 'הלל'),
    ('bfqoi iefla', MAIN_LETTERS, 'אלוהי יעקוב'),
    ('hrwVb', DF_LETTERS, 'בשׂורה'),
    ('tajx', DF_LETTERS, 'חטאת'),
    ('Urx', DF_LETTERS, 'חרץ'),
])
def test_decode_hebrew(typed: str, letters: dict[str, str], hebrew: str) -> None:
    assert decode_hebrew(typed, letters) == hebrew


def test_decode_hebrew_rejects_unknown_letters() -> None:
    with pytest.raises(ValueError, match="'V'"):
        decode_hebrew('Vra', MAIN_LETTERS)


def test_df_spellings_have_their_own_letters() -> None:
    html = convert_html("<p><span class='semmod'>Eba%</span> [df: <span class='semmod'>hba</span>] "
                        "<span class='semmod'>Eba%</span></p>")
    word = '<span class="heb" dir="rtl">אבה</span>'
    assert html == f'<p>{word} [df: {word}] {word}</p>'


def test_bracket_inside_a_df_spelling_moves_out_and_ends_it() -> None:
    html = convert_html("[df: <span class='semmod'>wla]</span> x <span class='semmod'>Fla%</span>")
    word = '<span class="heb" dir="rtl">אלו</span>'
    assert html == f'[df: {word}] x {word}'


def test_note_on_a_word_written_as_two_uses_the_df_letters() -> None:
    html = convert_html("[Written as two words in the Masoretic text - <span class='semmod'>xwq</span> "
                        "<span class='semmod'>xqp</span>]")
    assert 'קוח' in html and 'פקח' in html


def test_introduction_hebrew_in_neither_table() -> None:
    html = convert_html("<td><span class='semmod'>b<strong>O</strong>q][;y yeh<strong>o </strong>l./a</span></td>")
    assert html == '<td><span class="heb" dir="rtl">אֱלֹהֵי יַעֲקֹב</span></td>'
    assert 'גף' in convert_html("[df: <span class='semmod'>Pc</span>]")


def test_misnested_tags_are_repaired() -> None:
    assert convert_html("<strong>A) <span class='semear'>Mc%</strong></span> (x)") == \
        '<strong>A) <span class="semear">Mc</span></strong> (x)'
    assert convert_html("<table><tr><td><span class='semear'>bf</td></tr></table></span>&lt;") == \
        '<table><tr><td><span class="semear">bf</span></td></tr></table>&lt;'


def test_bible_links_are_converted() -> None:
    assert convert_html("<a href='#b5.6.4'>Deut 6.4</a>") == '<a href="B:50 6:4">Deut 6.4</a>'


def test_split_entry_drops_the_introduction_links() -> None:
    heading, article = split_entry(_entry(7, '<p>Root</p><p>Child</p>'))
    assert 'Strongs #7' in heading
    assert article == '<p>Root</p><p>Child</p>'


@pytest.fixture
def source(tmp_path: Path) -> Path:
    path = tmp_path / 'AHLB.dct.mybible'
    with sqlite3.connect(path) as conn:
        conn.execute('CREATE TABLE dictionary (word TEXT, data TEXT)')
        conn.executemany('INSERT INTO dictionary VALUES (?,?)', [
            ('01-Title Page', '<h2>Title</h2>'),
            ('H1', _entry(1, '<p>shared</p>')),
            ('H2', _entry(2, '<p>shared</p>')),
            ('H3', _entry(3, '<p>alone</p>')),
        ])
    for name in FONTS:
        (tmp_path / f'{name}.ttf').write_bytes(b'font')
    return path


def test_build_module(source: Path, tmp_path: Path) -> None:
    output = tmp_path / 'out' / 'AHLB.dictionary.SQLite3'
    assert build_module(source, tmp_path, output) == 3
    conn = sqlite3.connect(output)
    info = dict(conn.execute('SELECT * FROM info'))
    pages = dict(conn.execute('SELECT topic, definition FROM dictionary'))
    fragments = conn.execute('SELECT * FROM content_fragments').fetchall()
    conn.close()

    assert info['type'] == 'strong lexicon'
    assert info['default_topic'] in pages
    assert 'Copyright © 2005 Jeff A. Benner' in info['detailed_info']
    assert all(f"font-family:'{name}'" in info['html_style'] for name in FONTS)
    # MyBible follows a link in a Strong's lexicon only to these.
    assert all(topic[0] in f'HG{TOPIC_MARK}' for topic in pages)
    assert f'href="S:{TOPIC_MARK}01-Title Page"' in pages[FRONT_PAGE]
    assert 'Other Topics' not in ''.join(pages.values())
    # A shared article is stored once; one that isn't stays in its entry.
    assert fragments == [('root-1', '<p>shared</p>')]
    assert all('<!-- INCLUDE(root-1) TEXTUAL(true) -->' in pages[key] for key in ('H1', 'H2'))
    assert '<p>alone</p>' in pages['H3']


def test_build_module_only_some_entries(source: Path, tmp_path: Path) -> None:
    output = tmp_path / 'AHLB.dictionary.SQLite3'
    assert build_module(source, tmp_path, output, only=['H1']) == 1
    with pytest.raises(ValueError, match='H9'):
        build_module(source, tmp_path, output, only=['H9'])
