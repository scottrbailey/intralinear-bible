"""
Tests for the corrected copy of the AHLB's MySword module.
Run with: pytest tests/test_build_ahlb_mysword.py

The lexicon and the book aren't in the repository, so these use made-up entries.
"""
import sqlite3
import sys
from pathlib import Path

import pytest

pytest.importorskip('PIL.Image')
pytest.importorskip('pymupdf')

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'utils'))

import build_ahlb_mysword  # noqa: E402
from build_ahlb_mysword import ABOUT_PAGE, build_mysword, notes_to_unicode  # noqa: E402

HEB = '<span class="heb" dir="rtl">{}</span>'
HEADING = '<p>\n<strong>Strongs #7: AHLB#: 1</strong></p>'
CUT = "<p>1001) <span class='semmod'>Rxb%</span> ab: F |kjv: dread| str: 7</p>"
WHOLE = "<p>1001) <span class='semmod'>Rxb</span> ab: Fear: [ms: <span class='semmod'>rVb</span>] |kjv: dread| str: 7</p>"
FOOTER = "<p>\n___________________</p><p>\nOther Topics:</p><p><a href='#d01-Title Page'>01-Title</a></p>"
ONE_LINK = "<p>\r\n___________________</p><p><a href='#d00-About this Lexicon'>About this lexicon</a></p>"


@pytest.mark.parametrize('note', ['df', 'ms', 'ar'])
def test_notes_become_unicode_and_other_hebrew_stays(note: str) -> None:
    word = "<span class='semmod'>Rxb%</span>"
    assert notes_to_unicode(f"{word} [{note}: <span class='semmod'>rVb</span>] {word}") == \
        f"{word} [{note}: {HEB.format('בשׂר')}] {word}"


def test_note_with_its_bracket_inside_the_span() -> None:
    assert notes_to_unicode("[df: <span class='semmod'>rVb] </span>[freq. 2]") == \
        f"[df: {HEB.format('בשׂר')}] [freq. 2]"


@pytest.fixture
def source(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    path = tmp_path / 'AHLB.dct.mybible'
    with sqlite3.connect(path) as conn:
        conn.execute('CREATE TABLE dictionary (word TEXT PRIMARY KEY, data TEXT)')
        conn.execute('CREATE TABLE details (title TEXT, version TEXT, versiondate TEXT, comments TEXT, customcss TEXT)')
        conn.executemany('INSERT INTO dictionary VALUES (?,?)', [
            ('H7', HEADING + CUT + FOOTER), ('H8', HEADING + '<p>1002) ac: Go</p>' + FOOTER),
            ('09-Alphabet', '<p>letter became the T, Theta, in Greek</p>')])
        conn.execute("INSERT INTO details VALUES ('AHLB', '1.0', '2012-10-10', 'Copyright', '.semmod{}')")
    monkeypatch.setattr(build_ahlb_mysword, 'restore_entries',
                        lambda articles, pdf: {a: WHOLE if a == CUT else a for a in articles})
    return path


def test_build_mysword(source: Path, tmp_path: Path) -> None:
    original = source.read_bytes()
    output = tmp_path / 'new' / 'AHLB.dct.mybible'
    assert build_mysword(source, tmp_path / 'book.pdf', output) == 3
    with sqlite3.connect(output) as conn:
        rows = dict(conn.execute('SELECT word, data FROM dictionary'))
        title, version, _, comments, css = conn.execute('SELECT * FROM details').fetchone()
    assert rows['H7'] == HEADING + notes_to_unicode(WHOLE) + ONE_LINK
    assert rows['H8'] == HEADING + '<p>1002) ac: Go</p>' + ONE_LINK
    assert 'the Θ, Theta' in rows['09-Alphabet']
    assert rows['09-Alphabet'].endswith(ONE_LINK)
    assert ONE_LINK not in rows[ABOUT_PAGE]
    assert "<a href='#d09-Alphabet'>Alphabet</a>" in rows[ABOUT_PAGE]
    assert '#dH7' not in rows[ABOUT_PAGE]
    assert (title, version) == ('AHLB', '1.1')
    assert comments.startswith('Copyright\nVersion 1.1: ')
    assert css.startswith('.semmod{}')
    assert source.read_bytes() == original


def test_does_not_overwrite_its_source(source: Path, tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        build_mysword(source, tmp_path / 'book.pdf', source)
