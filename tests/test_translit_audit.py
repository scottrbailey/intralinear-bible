"""Tests for the corpus audits: utils/translit_audit.py (joined words,
pattern summary, reviewed list), compare_translit.py --joined's keys and
check_bgdkpt.py's contradictions."""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "utils"))

import translit_audit as ta  # noqa: E402
from check_bgdkpt import contradictions  # noqa: E402
from compare_translit import accent_class, difference, joined_key, prefix_group  # noqa: E402

HEADER = "xml:id\ttext\tafter\tmorph\n"


def _tsv(tmp_path: Path, rows: list[tuple[str, str, str]]) -> Path:
    """A minimal macula TSV of (text, after, morph) rows."""
    p = tmp_path / "m.tsv"
    p.write_text(HEADER + "".join(f"x\t{t}\t{a}\t{m}\n" for t, a, m in rows), encoding="utf-8")
    return p


class TestJoinedWords:
    def test_joins_tokens_and_restores_maqaf(self, tmp_path: Path) -> None:
        src = _tsv(tmp_path, [("וּ", "", "C"), ("בְדֶ֣רֶךְ", " ", "Ncbsa"),
                              ("כָּל", "\u05BE", "Ncmsc"), ("הָ", "", "Td"), ("אָֽרֶץ", " ", "Ncbsa")])
        words = ta.joined_words(src)
        assert [w.text for w in words] == ["וּבְדֶ֣רֶךְ", "כָּל\u05BE", "הָאָֽרֶץ"]
        assert words[0].morph == "C Ncbsa" and words[0].tokens == ["וּ", "בְדֶ֣רֶךְ"]

    def test_accents_ignored_merges_counts(self, tmp_path: Path) -> None:
        src = _tsv(tmp_path, [("אֶ֣רֶץ", " ", "Ncbsa"), ("אֶ֖רֶץ", " ", "Ncbsa")])
        assert len(ta.joined_words(src)) == 2
        (w,) = ta.joined_words(src, accents=False)
        assert w.occurrences == 2

    def test_prefixes_and_suffix(self) -> None:
        w = ta.JoinedWord("x", ["C", "R", "Ncmsc", "Sp3ms"], ["a", "b", "c", "d"])
        assert (w.stem_index, w.prefixes, w.suffix) == (2, "C R", "Sp")
        bare = ta.JoinedWord("x", ["Ncmsa"], ["a"])
        assert (bare.prefixes, bare.suffix) == ("-", "-")


class TestSummary:
    def _patterns(self) -> list:
        return ta.group([("A", 50, "a1"), ("A", 10, "a2"), ("B", 30, "b1"), ("C", 3, "c1")])

    def test_group_orders_by_occurrences(self) -> None:
        ps = self._patterns()
        assert [(p.key, p.occurrences, p.words) for p in ps] == [("A", 60, 2), ("B", 30, 1), ("C", 3, 1)]
        assert ps[0].examples == ["a1", "a2"]

    def test_new_reviewed_small(self) -> None:
        text = ta.summary("T", self._patterns(), {"B": {"verdict": "bt error", "count": 30}})
        assert "## `A`" in text                      # new, shown in full
        assert "- `B`: 30 (reviewed at 30) bt error" in text
        assert "- `C`: 3" in text                    # small new pattern, one line
        assert "GREW" not in text

    def test_grew(self) -> None:
        text = ta.summary("T", self._patterns(), {"A": {"verdict": "ok", "count": 20}})
        assert "GREW from 20" in text
        assert ta.grew(60, 20) and not ta.grew(30, 20)

    def test_load_reviewed(self, tmp_path: Path) -> None:
        p = tmp_path / "r.yaml"
        p.write_text('compare:\n  "K": {verdict: v, count: 5}\nbgdkpt: {}\n', encoding="utf-8")
        assert ta.load_reviewed(p, "compare") == {"K": {"verdict": "v", "count": 5}}
        assert ta.load_reviewed(p, "bgdkpt") == {}
        assert ta.load_reviewed(tmp_path / "missing.yaml", "compare") == {}


class TestCompareKeys:
    @pytest.mark.parametrize("text,expected", [
        ("יְהוָ֥ה", "divine-name"),
        ("הָ֣אִשָּׁ֔ה", "two-ordinary"),
        ("אִ֣ישׁ", "one-ordinary"),
        ("לָ֚מָּה", "positional-only"),
        ("אָֽנִי", "silluq"),
        ("חָֽטְאוּ\u05BE", "none"),
        ("אִישׁ", "none"),
    ])
    def test_accent_class(self, text: str, expected: str) -> None:
        assert accent_class(text) == expected

    @pytest.mark.parametrize("prefixes,expected", [
        ("-", "-"), ("C", "conj"), ("C R", "conj"), ("R", "prep"),
        ("Rd Td", "prep+art"), ("Td", "art"), ("Ti", "other"),
    ])
    def test_prefix_group(self, prefixes: str, expected: str) -> None:
        assert prefix_group(prefixes) == expected

    def test_difference_and_key(self) -> None:
        assert difference("", "uv·dé·rekh", "oo-veh-DEH-rekh") == "ours fewer syllables"
        assert difference("", "ha·yᵉ·táh", "hai-TAH") == "ours more syllables"
        assert difference("", "á·ni", "ah-NEE") == "stress"
        assert joined_key("stress", "silluq", "C R", "Sp") == \
            "stress | accents=silluq | prefix=conj | suffix=yes"


class TestBgdkpt:
    def test_shureq_conjunction_is_consistent(self) -> None:
        # Regression: read uv·de·rekh, the soft dalet contradicting it.
        w = ta.JoinedWord("וּבְדֶ֣רֶךְ", ["C", "Ncbsa"], ["וּ", "בְדֶ֣רֶךְ"])
        assert contradictions(w) == []

    def test_sheva_medium_flagged(self) -> None:
        w = ta.JoinedWord("מַלְכֵ֥י", ["Ncmpc"], ["מַלְכֵ֥י"])
        assert contradictions(w) == ["silent+no-dagesh | after=patach | stem | stem=N"]

    def test_region_into_suffix(self) -> None:
        w = ta.JoinedWord("אֶתְכֶ֥ם", ["To", "Sp2mp"], ["אֶת", "כֶ֥ם"])
        assert contradictions(w) == ["silent+no-dagesh | after=segol | stem>suffix | stem=T"]

    def test_consistent_silent_sheva(self) -> None:
        w = ta.JoinedWord("מִשְׁפָּ֣ט", ["Ncmsa"], ["מִשְׁפָּ֣ט"])
        assert contradictions(w) == []
