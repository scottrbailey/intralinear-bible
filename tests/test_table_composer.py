"""Tests for the English text TableComposer puts together from the tables."""

import csv
import sqlite3
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'utils'))

import import_bsb_table as importer  # noqa: E402
from models import MappingDirection  # noqa: E402
from table_composer import TableComposer  # noqa: E402

SAMPLE = ROOT / 'data' / 'sample' / 'bsb_tables.tsv'
BOTH = pytest.mark.parametrize('direction', list(MappingDirection))


def words(db: Path, direction: MappingDirection) -> list[str]:
    return [token.english for _, tokens, *_ in TableComposer(db, direction=direction).iter_verses()
            for token in tokens]


@BOTH
@pytest.mark.parametrize('punctuation,end_quote,end_text,expected', [
    ('?', None, '”', 'WORD?”'),                     # Acts 1:6
    ('.', None, '’</span>”', 'WORD.’”'),            # Matthew 27:43
    ('.', '’', '”', 'WORD.’”'),                     # 1 Kings 21:19
    ('.”</span>', None, None, 'WORD.”'),
    (None, None, ' [of silver]', 'WORD [of silver]'),        # Exodus 38:28
    (None, None, 'Then she tightened [it]', 'WORD Then she tightened [it]'),   # Judges 16:14
])
def test_end_text_is_printed(tmp_path: Path, direction: MappingDirection, punctuation: str | None,
                             end_quote: str | None, end_text: str | None, expected: str) -> None:
    """Regression: closing quotes in the "End text" column were left out."""
    db = tmp_path / 't.db'
    importer.import_bsb_table(SAMPLE, db)
    with sqlite3.connect(db) as conn:
        conn.execute("UPDATE tokens SET beg_quote = NULL, english = 'WORD', punctuation = ?, end_quote = ?, "
                     "suffix_html = ? WHERE bsb_sort = (SELECT min(t.bsb_sort) FROM tokens t WHERE "
                     "t.gloss_type = 'text' AND NOT EXISTS (SELECT 1 FROM tokens c WHERE c.parent_id = t.bsb_sort))",
                     (punctuation, end_quote, end_text))
    assert expected in words(db, direction)


def _table(tmp_path: Path, changes: dict[int, str], column: int = importer.COL_BSB_VERSION) -> Path:
    """The sample imported with some rows' BSB version (or another column)
    replaced, by the row's position among the Greek ones."""
    with open(SAMPLE, encoding='utf-8', newline='') as f:
        table = list(csv.reader(f, delimiter='\t'))
    greek = [row for row in table[1:] if row[importer.COL_LANGUAGE] == 'Greek']
    for position, text in changes.items():
        greek[position][column] = text
    tsv, db = tmp_path / 't.tsv', tmp_path / 't.db'
    with open(tsv, 'w', encoding='utf-8', newline='') as f:
        csv.writer(f, delimiter='\t').writerows(table)
    importer.import_bsb_table(tsv, db)
    return db


@pytest.mark.parametrize('cell', [' (vvv ', ' ( vvv '])   # Acts 4:36, Luke 9:33
def test_parenthesis_glued_to_a_marker(tmp_path: Path, cell: str) -> None:
    """Regression: "(vvv meaning Son of Encouragement)" in Acts 4:36."""
    db = _table(tmp_path, {0: cell, 1: ' meaning '})
    assert '(meaning' in words(db, MappingDirection.TARGET_TO_SOURCE)
    for direction in MappingDirection:
        assert not [text for text in words(db, direction) if 'vvv' in text]


def test_marker_left_in_a_translated_cell(tmp_path: Path) -> None:
    """Regression: "she named vvv him Ben-oni" in Genesis 35:18."""
    db = _table(tmp_path, {1: ' vvv him '})
    for direction in MappingDirection:
        assert 'him' in words(db, direction)
        assert not [text for text in words(db, direction) if 'vvv' in text]


@BOTH
@pytest.mark.parametrize('cell,expected', [
    (' all His words <p class=|indent2|>and kind ', 'all His words and kind'),    # Psalm 145:13
    (' His adversaries<p class=|indent2|> [and repay] ', 'His adversaries [and repay]'),   # Deuteronomy 32:43
])
def test_paragraph_markup_in_a_translated_cell(tmp_path: Path, direction: MappingDirection,
                                               cell: str, expected: str) -> None:
    """Regression: a raw <p class=|indent2|> in the middle of the English."""
    text = words(_table(tmp_path, {1: cell}), direction)
    assert any(expected in t for t in text)
    assert not [t for t in text if '<' in t]


@BOTH
def test_verse_numbers_in_a_footnote_are_superscript(tmp_path: Path, direction: MappingDirection) -> None:
    """Regression: "12When Arphaxad was 135 years old" in Genesis 11:13's note."""
    db = _table(tmp_path, {1: 'LXX <i><span class=|fnv|>12</span>When. <span class=|fnv|>13</span>And</i>'},
                importer.COL_FOOTNOTES)
    notes = [note['text'] for _, tokens, *_ in TableComposer(db, direction=direction).iter_verses()
             for token in tokens for note in token.notes]
    assert 'LXX <i><sup>12</sup>When. <sup>13</sup>And</i>' in notes
    assert not [note for note in notes if 'span' in note]


def test_markers_stay_out_of_the_english_order(tmp_path: Path) -> None:
    # ". . ." means "translated with an earlier word". Only the forward
    # interlinear shows it, as "…"; BSB's own "..." is text.
    db = _table(tmp_path, {0: ' forever... ', 1: ' . . . '})
    text = words(db, MappingDirection.TARGET_TO_SOURCE)
    assert 'forever...' in text
    assert not [t for t in text if '. . .' in t or '…' in t]
    assert '…' in words(db, MappingDirection.SOURCE_TO_TARGET)
