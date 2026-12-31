"""
Tests for the AHLB's conversion from MySword to MyBible.
Run with: pytest tests/test_build_ahlb_module.py

The lexicon and its fonts aren't in the repository, so these use a few
made-up entries in its markup.
"""
import base64
import io
import sqlite3
import sys
import zipfile
from pathlib import Path

import pytest

Image = pytest.importorskip('PIL.Image')

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'utils'))

from build_ahlb_module import (  # noqa: E402
    DF_LETTERS, FONTS, FRONT_PAGE, MAIN_LETTERS, TOPIC_MARK, build_module, bundle_module,
    convert_html, decode_hebrew, font_css, split_entry,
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


def test_note_on_a_word_written_as_two() -> None:
    html = convert_html("Masoretic text - <span class='semmod'>xwq</span> <span class='semmod'>xqp</span>]")
    assert '>פקח קוח<' in html


def test_introduction_hebrew_in_neither_table() -> None:
    html = convert_html("<td><span class='semmod'>b<strong>O</strong>q][;y yeh<strong>o </strong>l./a</span></td>")
    assert '<span class="heb" dir="rtl">אֱלֹהֵי יַעֲקֹב</span>' in html
    assert 'גף' in convert_html("[df: <span class='semmod'>Pc</span>]")


def test_baal_has_its_ayin() -> None:
    assert 'בעל' in convert_html("<table><tr><td><span class='semmod'>lfb</span></td><td>ba`al</td></tr></table>")
    assert 'בול' in convert_html("<span class='semmod'>lfb</span>")


def test_lost_greek_is_restored() -> None:
    assert convert_html('<table><tr><td>?sta???</td><td>Astaroth</td></tr></table>') == '<p>Ασταρωθ | Astaroth</p>'
    assert convert_html('becoming the ? and ?. The Greek letter ? became the Latin X.') == \
        'becoming the ξ and Ξ. The Greek letter Ξ became the Latin X.'
    assert convert_html('co:<strong> ? </strong>') == 'co:<strong> ? </strong>'   # his own "unknown"


def test_misnested_tags_are_repaired() -> None:
    assert convert_html("<strong>A) <span class='semear'>Mc%</strong></span> (x)") == \
        '<strong>A) <span class="semear">Mc</span></strong> (x)'
    assert convert_html("<table><tr><td><span class='semear'>bf</td></tr></table></span>&lt;") == \
        '<p><span class="semear">bf</span></p>&lt;'


def test_word_in_two_spans_is_joined() -> None:
    assert '>אשׂה<' in convert_html("<span class='semmod'>ew</span><span class='semmod'>a</span>")


def test_indents_become_spaces() -> None:
    assert convert_html("<p style='margin-left:1.8em'>A</p><p style='margin-left:3.6em'>B</p>") == \
        f"<p>{'&nbsp;' * 4}A</p><p>{'&nbsp;' * 8}B</p>"


def test_child_roots_are_colored_and_words_are_not() -> None:
    root = ("<p style='margin-left:1.8em'><strong>A) <span class='semear'>Mc%</strong></span> "
            "(<span class='semmod'>Mc%</span> GM) ac:<strong> Gather </strong></p>")
    assert ('&nbsp;<font color="2"><strong>A) <span class="semear">Mc</span></strong> '
            '(<span class="heb" dir="rtl">גם</span> GM)</font> ac:') in convert_html(root)
    word = root.replace('A)', 'V)').replace(' ac:', '<strong> - Drink: </strong>')
    assert '<font' not in convert_html(word)


def test_table_rows_become_lines() -> None:
    assert convert_html("<table><tr><th>Form</th><th>Old<br/>mood</th></tr>"
                        "<tr><td>Paal</td><td>Simple</td></tr><tr><td></td><td>x</td></tr></table>") == \
        '<p><b>Form | Old mood</b><br>Paal | Simple<br>x</p>'
    assert convert_html('<table><tr><td>a</td><td><table><tr><td>b</td></tr></table></td></tr></table>') == \
        '<p>a | <br>b</p>'


def test_stray_row_end_stays_inside_its_table() -> None:
    assert convert_html('<table><tr><td>a<table><tr><td>b</td></tr></tr></table></td></tr>'
                        '<tr><td>c</td><td>d</td></tr></table>') == '<p>a<br>b<br>c | d</p>'


def test_row_inside_a_row_is_kept() -> None:
    assert convert_html('<table><tr><tr><th></th></tr><td>a</td><td>b</td></tr></table>') == '<p>a | b</p>'


def test_neighboring_hebrew_cells_keep_a_latin_letter_between_them() -> None:
    first, second = '<span class="heb" dir="rtl">נשׂא</span>', '<span class="heb" dir="rtl">נסא</span>'
    row = "<tr><td><span class='semmod'>awn</td><td>axn</span></td></tr>"
    assert convert_html(f'<table>{row}</table>') == f'<p>{first} or {second}</p>'
    assert convert_html(f'<table><tr><td>Old</td><td>New</td></tr>{row}</table>') == \
        f'<p>Old | New<br>{first} | New: {second}</p>'


def test_pictographs_beside_hebrew_are_plain_cells() -> None:
    html = convert_html("<table><tr><td><span class='semlate'>a</span></td><td><span class='semmod'>a</span></td>"
                        "</tr></table>")
    assert html == '<p><span class="semlate">a</span> | <span class="heb" dir="rtl">א</span></p>'


def test_small_pictures_are_widened() -> None:
    data = io.BytesIO()
    Image.new('RGB', (40, 30), 'black').save(data, 'GIF')
    html = convert_html(f"<img src='data:image/gif;base64,{base64.b64encode(data.getvalue()).decode()}' />")
    picture = Image.open(io.BytesIO(base64.b64decode(html.split('base64,')[1].split('"')[0])))
    assert picture.size == (300, 30)
    assert picture.getpixel((10, 10)) == (0, 0, 0)
    assert picture.getpixel((200, 10)) == (255, 255, 255)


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
    assert build_module(source, output) == 3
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


def test_bundle_module(source: Path, tmp_path: Path) -> None:
    output = tmp_path / 'AHLB.dictionary.SQLite3'
    build_module(source, output)
    bundle = bundle_module(output, tmp_path)
    assert bundle.name == 'AHLB.bundle.zip'
    with zipfile.ZipFile(bundle) as zf:
        assert set(zf.namelist()) == {output.name, *(f'user/fonts/{name}.ttf' for name in FONTS)}


def test_build_module_only_some_entries(source: Path, tmp_path: Path) -> None:
    output = tmp_path / 'AHLB.dictionary.SQLite3'
    assert build_module(source, output, only=['H1']) == 1
    with pytest.raises(ValueError, match='H9'):
        build_module(source, output, only=['H9'])


@pytest.mark.parametrize('note', ['df', 'ms', 'ar'])
def test_spelling_notes_use_their_own_letters(note: str) -> None:
    html = convert_html(f"<p><span class='semmod'>eh%</span> [{note}: <span class='semmod'>hx</span>] "
                        "<span class='semmod'>eh%</span></p>")
    assert [part.split('<')[0] for part in html.split('dir="rtl">')[1:]] == ['חה', 'חה', 'חה']


@pytest.mark.parametrize('source, fixed', [
    ('|kjv: ee, chase, fain|', '|kjv: flee, chase, fain|'),
    ('became the Greek G (a reversal of', 'became the Greek Γ (a reversal of'),
    ('letter became the T, Theta, in', 'letter became the Θ, Theta, in'),
    ("(<span class='semmod'>S</span>) and called a", '(<span class="heb" dir="rtl">שׁ</span>) and called a'),
])
def test_small_repairs(source: str, fixed: str) -> None:
    assert fixed in convert_html(f'<p>{source}</p>')


def test_font_rules_name_the_file_first_and_embed_a_copy(tmp_path: Path) -> None:
    # The app needs the installed file, and the web version the copy.
    for name in FONTS:
        (tmp_path / f'{name}.ttf').write_bytes(name.encode())
    copy = base64.b64encode(b'semear').decode()
    assert f'src:url("semear.ttf"), url(data:font/ttf;base64,{copy});' in font_css(tmp_path)
    assert 'data:' not in font_css()
