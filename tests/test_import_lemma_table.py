"""Tests for utils/import_lemma_table.py's stress-from-the-text lookup."""

import sqlite3
import sys
import unicodedata
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "utils"))

import import_lemma_table as ilt  # noqa: E402
from translit import make_transliterator  # noqa: E402


@pytest.fixture
def tl():
    """Transliterator with syllable dots and an acute stress mark."""
    return make_transliterator('brill_simple', 'SIMPLE', syllable_sep='·', stress_marker='\u0301')


def _conn(rows: list[tuple[str, str, str]]) -> sqlite3.Connection:
    """In-memory db with a `tokens` table of (strongs, language, source_text)."""
    conn = sqlite3.connect(':memory:')
    conn.execute("CREATE TABLE tokens (strongs TEXT, language TEXT, source_text TEXT)")
    conn.executemany("INSERT INTO tokens VALUES (?, ?, ?)", rows)
    return conn


class TestBare:
    def test_strips_accents_meteg_and_maqaf(self):
        assert ilt._bare('אָמַ֖ר') == ilt._bare('אָמַר')
        assert ilt._bare('אָֽמַר׃') == ilt._bare('אָמַר')
        assert ilt._bare('כָּל־') == ilt._bare('כָּל')

    def test_keeps_vowels(self):
        assert ilt._bare('אָמַר') != ilt._bare('אֹמֵר')


class TestTextStressTranslits:
    def test_takes_stress_from_accented_occurrence(self, tl):
        # Headword אֵלֶּה has no accent; the default would stress the last
        # syllable, the text stresses the first.
        conn = _conn([('428', 'H', 'אֵ֣לֶּה')])
        assert ilt.text_stress_translits(conn, {'428': 'אֵלֶּה'}, tl) == {'428': 'él·leh'}
        assert tl('אֵלֶּה', 'H') == 'el·léh'

    def test_majority_vote(self, tl):
        conn = _conn([('310', 'H', 'אַחַ֣ר')] * 3 + [('310', 'H', 'אַ֣חַר')])
        assert ilt.text_stress_translits(conn, {'310': 'אַחַר'}, tl)['310'] == 'a·chár'

    @pytest.mark.parametrize("text", [
        'וְאָמַ֖ר',   # prefix: different pointing
        'אָמַר־',     # before maqaf: unstressed
        'אָמַר',      # no accent
        'אָמַ֙ר',     # positional accent only (pashta)
    ])
    def test_ignored_occurrences(self, tl, text):
        conn = _conn([('559', 'H', text)])
        assert ilt.text_stress_translits(conn, {'559': 'אָמַר'}, tl) == {}

    def test_strongs_with_letter_suffix_matches(self, tl):
        conn = _conn([('0428a', 'H', 'אֵ֣לֶּה')])
        assert ilt.text_stress_translits(conn, {'428': 'אֵלֶּה'}, tl) == {'428': 'él·leh'}

    def test_no_tokens_table(self, tl):
        conn = sqlite3.connect(':memory:')
        assert ilt.text_stress_translits(conn, {'428': 'אֵלֶּה'}, tl) == {}


class TestBuildUsesTextStress:
    def test_build_prefers_text_then_default(self, tmp_path, tl):
        heb = tmp_path / 'heb.xml'
        heb.write_text(
            '<lexicon xmlns="http://openscriptures.github.com/morphhb/namespace">'
            '<entry id="H428"><w>אֵלֶּה</w></entry>'
            '<entry id="H1697"><w>דָּבָר</w></entry></lexicon>', encoding='utf-8')
        db = tmp_path / 'bsb.db'
        conn = sqlite3.connect(db)
        conn.execute("CREATE TABLE tokens (strongs TEXT, language TEXT, source_text TEXT, "
                     "translit TEXT, parsing_short TEXT)")
        conn.execute("INSERT INTO tokens VALUES ('428', 'H', 'אֵ֣לֶּה', '', 'Pro')")
        conn.commit()
        conn.close()
        ilt.build_lemma_table(heb, tmp_path / 'missing.xml', db, transliterate=tl)
        got = dict(sqlite3.connect(db).execute(
            "SELECT strongs, transliteration FROM strongs_lemma"))
        assert got == {'428': 'él·leh', '1697': 'da·vár'}

    def test_greek_names_keep_their_capital(self, tmp_path: Path, tl) -> None:
        """Regression: every Greek headword was lowercased."""
        greek = tmp_path / 'greek.xml'
        greek.write_text(
            '<strongsdictionary><entries>'
            '<entry strongs="03972"><greek unicode="Παῦλος"/></entry>'
            '<entry strongs="00086"><greek unicode="ᾅδης"/></entry>'
            '</entries></strongsdictionary>', encoding='utf-8')
        db = tmp_path / 'bsb.db'
        ilt.build_lemma_table(tmp_path / 'missing.xml', greek, db, transliterate=tl)
        got = {strongs: unicodedata.normalize('NFC', xlit) for strongs, xlit in
               sqlite3.connect(db).execute("SELECT strongs, transliteration FROM strongs_lemma")}
        assert got == {'3972': 'Paú·los', '86': 'há·des'}
