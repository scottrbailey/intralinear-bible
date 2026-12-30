"""
Tests for the links from MySword's morphology dictionaries to the
HebrewGrammar and GreekGrammar books (grammar_links.py).
grammar_pages.json lists the pages the books had in December 2026.
Run with: pytest tests/test_grammar_links.py
"""
import json
import re
import sqlite3
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from grammar_links import is_hebrew, link_grammar  # noqa: E402
from hebrew_morph import build_dictionary  # noqa: E402
from utils.build_rmac_module import build_modules  # noqa: E402

DICTIONARY = build_dictionary(json.loads((ROOT / "data" / "rmac.json").read_text(encoding="utf-8")))
PAGES = json.loads((ROOT / "tests" / "grammar_pages.json").read_text(encoding="utf-8"))
LINK_RE = re.compile(r"<a href='k-(\w+) ([^']+)'>([^<]+)</a>")


def links(code: str) -> list[tuple[str, str]]:
    return [(page, text) for _, page, text in LINK_RE.findall(link_grammar(code, DICTIONARY[code]))]


def pages(code: str) -> list[str]:
    return [page for page, _ in links(code)]


def test_every_link_opens_a_finished_page() -> None:
    linked = {m for code, d in DICTIONARY.items() for m in LINK_RE.findall(link_grammar(code, d))}
    assert linked
    missing = {(book, page) for book, page, _ in linked if page not in PAGES[book]}
    assert not missing
    assert not [page for _, page, _ in linked if "DRAFT" in page]


def test_links_leave_the_text_alone() -> None:
    for code, d in DICTIONARY.items():
        text = re.sub(r"</?a\b[^>]*>", "", link_grammar(code, d))
        assert re.sub(r"<br/> <b>Grammar:</b> Hebrew · Greek", "", text) == d, code


def test_no_page_is_linked_twice_in_an_entry() -> None:
    for code, d in DICTIONARY.items():
        found = [(book, page) for book, page, _ in LINK_RE.findall(link_grammar(code, d))]
        assert len(found) == len(set(found)), code


@pytest.mark.parametrize("code, expected", [
    ("V-HW-3MS", ["Verb", "Stem Hiphil", "Verb Sequential Imperfect", "Person Third",
                  "Gender Masculine", "Number Singular"]),
    # Both read "Qal passive participle"
    ("V-QS-MS", ["Verb", "Stem Qal", "Participle Passive", "Gender Masculine", "Number Singular"]),
    ("V-YR-MS", ["Verb", "Stem Qal Passive", "Participle Active", "Gender Masculine", "Number Singular"]),
    ("DIR", ["Suffix Directional He", "Suffix Paragogic He"]),
    ("OM", ["Particle Direct Object Marker"]),
    ("3MS", ["Suffix Pronominal", "Person Third", "Gender Masculine", "Number Singular"]),
    ("PRO-3MS", ["Pronoun Personal", "Person Third", "Gender Masculine", "Number Singular"]),
    ("PRO-MS", ["Pronoun Demonstrative", "Gender Masculine", "Number Singular"]),
    ("NU-MS", ["Adjective Cardinal Number", "Gender Masculine", "Number Singular"]),
    ("NU-OMS", ["Adjective Ordinal Number", "Gender Masculine", "Number Singular"]),
    ("N-MSD", ["Noun", "Gender Masculine", "Number Singular"]),     # no page for determinate
    ("V-AIA-3S", ["Verb", "Voice active", "Mood indicative", "Person third", "Number singular"]),
    ("V-RIM-P-3S", ["Verb", "Tense perfect", "Voice middle", "Voice passive", "Mood indicative",
                    "Person third", "Number singular"]),
    ("IPRO-NMS", ["Pronoun interrogative", "Pronoun indefinite", "Case nominative",
                  "Gender masculine", "Number singular"]),
])
def test_pages(code: str, expected: list[str]) -> None:
    assert pages(code) == expected


@pytest.mark.parametrize("code", ["ADV", "CONJ", "PREP"])
def test_code_of_both_languages_links_to_both_books(code: str) -> None:
    found = LINK_RE.findall(link_grammar(code, DICTIONARY[code]))
    assert [(book, text) for book, _, text in found] == [
        ("HebrewGrammar", "Hebrew"), ("GreekGrammar", "Greek")]


@pytest.mark.parametrize("code, hebrew", [
    ("N-MS", True), ("N-NMS", False), ("ART", True), ("ART-NMS", False), ("ADJ-FPC", True),
    ("ADJ-AFP", False), ("V-PI-3MS", True), ("V-PI-3S", False), ("V-HIFIL-INF", True),
    ("PRO-R", True), ("RELPRO-NMS", False), ("INTERROG", True), ("NP", True), ("3MS", True)])
def test_language(code: str, hebrew: bool) -> None:
    assert is_hebrew(code) is hebrew


def test_only_mysword_has_links(tmp_path: Path) -> None:
    esword, *mysword = build_modules(tmp_path)

    def linked(path: Path, sql: str) -> int:
        with sqlite3.connect(path) as db:
            return db.execute(sql).fetchone()[0]

    assert linked(esword, "SELECT COUNT(*) FROM Dictionary WHERE Definition LIKE '%<a %'") == 0
    for path in mysword:
        assert linked(path, "SELECT COUNT(*) FROM dictionary WHERE data LIKE '%k-HebrewGrammar%'")
        assert linked(path, "SELECT COUNT(*) FROM dictionary WHERE data LIKE '%k-GreekGrammar%'")
