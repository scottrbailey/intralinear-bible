"""
Tests for the strongs_lemma safeguards: L1/L2 builds warn when lemma data is
missing, and utils/import_bsb_table.py rebuilds the table it would otherwise
wipe. Regression: re-running the BSB import silently dropped strongs_lemma,
and BTB-L2 came out with no helper text at all.
Run with: pytest tests/test_lemma_checks.py
"""
import sqlite3
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "utils"))

from main import lemma_warning  # noqa: E402
from table_composer import has_lemma_table  # noqa: E402
import import_bsb_table  # noqa: E402


def _writer(abbreviation: str) -> SimpleNamespace:
    """Stand-in for an e-Sword/MySword writer: just the profile abbreviation."""
    return SimpleNamespace(profile=SimpleNamespace(abbreviation=abbreviation))


def _db(path: Path, lemma_rows: int | None) -> Path:
    """A database with no strongs_lemma (None), or one with lemma_rows rows."""
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE tokens (id INTEGER)")
    if lemma_rows is not None:
        conn.execute("CREATE TABLE strongs_lemma (strongs TEXT, lang TEXT, transliteration TEXT)")
        conn.executemany("INSERT INTO strongs_lemma VALUES (?, 'H', 'x')",
                         [(str(n),) for n in range(lemma_rows)])
    conn.commit()
    conn.close()
    return path


class TestHasLemmaTable:

    def test_missing_file(self, tmp_path: Path) -> None:
        assert has_lemma_table(tmp_path / "nope.db") is False

    def test_no_table(self, tmp_path: Path) -> None:
        assert has_lemma_table(_db(tmp_path / "a.db", None)) is False

    def test_empty_table(self, tmp_path: Path) -> None:
        assert has_lemma_table(_db(tmp_path / "a.db", 0)) is False

    def test_populated(self, tmp_path: Path) -> None:
        assert has_lemma_table(_db(tmp_path / "a.db", 3)) is True


class TestLemmaWarning:

    def test_non_lemma_tier_never_warns(self, tmp_path: Path) -> None:
        config = {"composer": "table", "table_db": _db(tmp_path / "a.db", None)}
        assert lemma_warning(config, [_writer("BSRB")]) is None

    @pytest.mark.parametrize("tier", ["BTB-L1", "BTB-L2"])
    def test_warns_without_table(self, tmp_path: Path, tier: str) -> None:
        config = {"composer": "table", "table_db": _db(tmp_path / "a.db", None)}
        message = lemma_warning(config, [_writer(tier)])
        assert message is not None
        assert tier in message and "import_lemma_table.py" in message

    def test_silent_with_table(self, tmp_path: Path) -> None:
        config = {"composer": "table", "table_db": _db(tmp_path / "a.db", 3)}
        assert lemma_warning(config, [_writer("BTB-L1"), _writer("BTB-L2")]) is None

    def test_alignment_composer_warns(self) -> None:
        config = {"composer": "alignment", "table_db": Path("unused.db")}
        message = lemma_warning(config, [_writer("BTB-L2")])
        assert message is not None and "alignment" in message


class TestImportRebuildsLemmas:

    def test_reimport_keeps_strongs_lemma(self, tmp_path: Path) -> None:
        """Importing over an existing database must leave strongs_lemma in place."""
        db = tmp_path / "bsb_tables.db"
        source = ROOT / "data" / "sample" / "bsb_tables.tsv"
        import_bsb_table.import_bsb_table(source, db)
        assert has_lemma_table(db) is False  # the import alone wipes it
        import_bsb_table.rebuild_lemma_table(db)
        assert has_lemma_table(db) is True
