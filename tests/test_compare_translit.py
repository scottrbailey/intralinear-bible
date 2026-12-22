"""
Tests for utils/compare_translit.py's disagreement flag, which marks rows
where brill_simple and bt_phonetic differ in syllable count or stress.
Run with: pytest tests/test_compare_translit.py
"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "utils"))
sys.path.insert(0, str(ROOT))
from compare_translit import bt_syllables, disagreement, ours_syllables  # noqa: E402


class TestSyllables:

    @pytest.mark.parametrize("xlit,expected", [
        ("mo·a·dím", (3, 0)),
        ("yyó·mer", (2, 1)),
        ("am", (1, None)),
        ("chay·to", (2, None)),
    ])
    def test_ours(self, xlit: str, expected: tuple) -> None:
        assert ours_syllables(xlit) == expected

    @pytest.mark.parametrize("xlit,expected", [
        ("MOH-ah-deem", (3, 2)),
        ("me-LAHKHT", (2, 0)),
        ("TOHV", (1, 0)),
        ("ḤAHD-rah", (2, 1)),
        ("ḥai-TOH-", (2, 0)),     # trailing maqaf hyphen
    ])
    def test_bt(self, xlit: str, expected: tuple) -> None:
        assert bt_syllables(xlit) == expected


class TestDisagreement:

    @pytest.mark.parametrize("original,ours,bt,expected", [
        ("מִקְנֶֽה", "miq·néh", "mik-NEH", ""),
        ("מִקְנֶֽה", "miq·néh", "MIK-neh", "stress"),
        ("הָיְתָ֥ה", "ha·yᵉ·táh", "hai-TAH", "syllables"),
        ("קֵ֥דְמָ", "qéd·ma", "KEH-deh-mah", "syllables,stress"),
        ("עָם֙", "am", "AHM", ""),                       # one syllable: no stress check
        ("חַֽיְתוֹ־", "chay·to", "ḥai-TOH-", ""),          # maqaf word: unstressed by design
    ])
    def test_flags(self, original: str, ours: str, bt: str, expected: str) -> None:
        assert disagreement(original, ours, bt) == expected
