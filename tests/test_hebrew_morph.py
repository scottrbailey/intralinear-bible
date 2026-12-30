"""
Tests for the short Hebrew morphology keys (hebrew_morph.py), how
utils/import_bsb_table.py writes them, and how the interlinear formatters
link them. Regressions covered: raw BSB parsing leaking into modules as dead
links ("Interjection ", " 1cs"), empty tags on the first word of names such
as Tubal-cain, and the article defined as the conjunctive waw.
Run with: pytest tests/test_hebrew_morph.py
"""
import csv
import json
import re
import sqlite3
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "utils"))

import hebrew_morph as hm  # noqa: E402
import import_bsb_table as importer  # noqa: E402
from models import AlignedToken, MappingDirection, SourceToken, SourceWord  # noqa: E402
from table_composer import TableComposer  # noqa: E402
from verse_formatter import intralinear  # noqa: E402
from verse_formatter.forward_interlinear import (  # noqa: E402
    ESwordForwardInterlinearFormatter, MySwordForwardInterlinearFormatter)
from verse_formatter.intralinear import (  # noqa: E402
    ESwordLemmaDetailFormatter, ESwordLemmaFormatter, ESwordScriptFormatter)
from verse_formatter.reverse_interlinear import (  # noqa: E402
    ESwordReverseInterlinearFormatter, MySwordReverseInterlinearFormatter)

RMAC = json.loads((ROOT / "data" / "rmac.json").read_text(encoding="utf-8"))
DICTIONARY = hm.build_dictionary(RMAC)
VERB_KEYS = {k for k in set(DICTIONARY) - set(RMAC) if k.startswith("V-")}
SAMPLE = ROOT / "data" / "sample" / "bsb_tables.tsv"


def _known_parsings() -> set[str]:
    """Every parsing string in the crosswalk's Hebrew rows and the sample."""
    with open(ROOT / "data" / "rmac_morph.csv", encoding="utf-8-sig", newline="") as f:
        known = {r["RMAC"] for r in csv.DictReader(f) if r["language"] == "hebrew"}
    with open(SAMPLE, encoding="utf-8", newline="") as f:
        rows = list(csv.reader(f, delimiter="\t"))[1:]
    return known | {r[importer.COL_PARSING_SHORT].strip() for r in rows} - {""}


class TestVerbKey:
    @pytest.mark.parametrize("parsing, key", [
        ("V-Hifil-ConsecImperf-3ms", "V-HW-3MS"),
        ("V-Hofal-Perf-3fs", "V-OP-3FS"),
        ("V-Qal-ConjPerf-1cs", "V-QV-1CS"),
        ("V-Qal-ConjImperf-3mp", "V-QI-3MP"),       # the "and" has its own tag
        ("V-Qal-ConjImperf.Jus-1cs", "V-QJ-1CS"),   # had no Greek code at all
        ("V-Piel-Imperf.Cohort-1cp", "V-PC-1CP"),
        ("V-Qal-Imperf.h-1cs", "V-QH-1CS"),
        ("V-Qal-Inf", "V-QN"),
        ("V-Qal-InfAbs", "V-QA"),
        ("V-Qal-QalPassPrtcpl-msc", "V-QS-MSC"),
        ("V-Hifil-Perf-3mp", "V-HP-3MP"),           # Aramaic, not in rmac_morph.csv
    ])
    def test_key(self, parsing: str, key: str) -> None:
        assert hm.verb_key(parsing) == key
        assert key in DICTIONARY

    @pytest.mark.parametrize("parsing", [
        "V-Pual-Imperf", "V-Qal-Perf-9zz", "V-Nosuch-Perf-3ms", "N-ms"])
    def test_unknown_form_is_none(self, parsing: str) -> None:
        assert hm.verb_key(parsing) is None

    def test_greek_verb_is_not_hebrew(self) -> None:
        assert not hm.is_hebrew_verb("V-AIA-3S")


class TestDictionary:
    def test_new_keys_do_not_redefine_greek_codes(self) -> None:
        grid = [hm._join_verb_key(stem, conjugation, tail) for stem in hm.STEMS
                for conjugation, tails in hm._TAILS.items() for tail in tails]
        assert len(grid) == len(set(grid)) == 864
        assert not set(grid) & set(RMAC)

    def test_keys_unique_ignoring_case(self) -> None:
        """MySword's dictionary table is `primary key collate nocase`."""
        assert len({k.lower() for k in DICTIONARY}) == len(DICTIONARY)

    def test_old_codes_kept_for_older_modules(self) -> None:
        assert set(RMAC) <= set(DICTIONARY)

    def test_new_keys_are_short(self) -> None:
        assert max(len(k) for k in set(DICTIONARY) - set(RMAC)) <= 8

    def test_verb_definition_leads_with_wayyiqtol(self) -> None:
        d = DICTIONARY["V-HW-3MS"]
        assert "Hifil wayyiqtol, 3rd person masculine singular" in d
        assert "Wayyiqtol (consecutive imperfect)" in d
        assert "aorist active indicative (V-AAI-3S)" in d

    def test_first_person_jussive_has_no_greek_line(self) -> None:
        assert "Greek" not in DICTIONARY["V-QJ-1CS"]

    def test_every_other_verb_has_a_greek_equivalent(self) -> None:
        missing = [k for k in VERB_KEYS if "Nearest Greek" not in DICTIONARY[k]]
        assert all(re.fullmatch(r"V-.J-1C[SP]", k) for k in missing), missing

    def test_article_is_not_the_waw(self) -> None:
        assert "article" in DICTIONARY["ART"] and "waw" not in DICTIONARY["ART"]

    @pytest.mark.parametrize("code", ["PREP-3MS", "N-FSC-3MS", "OM-3MS"])
    def test_fused_suffix_is_mentioned(self, code: str) -> None:
        assert "3rd person masculine singular" in DICTIONARY[code]

    @pytest.mark.parametrize("code,meaning", [
        ("N-FD", "Noun - feminine dual"),
        ("N-MD", "Noun - masculine dual"),
        ("N-CD", "Noun - common dual"),
        ("N-MDD", "Noun - masculine dual determinate"),
        ("N-CDC-3MS", "Noun - common dual construct, with 3rd person masculine singular suffix"),
        ("NUMBER-FD", "Number - feminine dual"),
        ("NP-MB", "Proper name, masculine"),
    ])
    def test_dual_endings_are_spelled_out(self, code: str, meaning: str) -> None:
        assert hm.short_meaning(DICTIONARY[code]) == meaning

    def test_no_definition_ends_in_raw_letters(self) -> None:
        raw = {k for k, d in DICTIONARY.items() if re.search(r"- [a-z]{2,3}</p>", d)}
        assert not raw

    @pytest.mark.parametrize("code, meaning", [
        # Regression: person and case were the "Voice"
        ("V-AIA-3S", "Verb, Aorist, Active, Indicative, 3rd person, Singular"),
        ("V-PPA-NMS", "Verb, Present, Active, Participle, Nominative, Singular, Masculine"),
        ("V-ANA", "Verb, Aorist, Active, Infinitive"),
        ("V-PIM-P-3S", "Verb, Present, Middle or Passive, Indicative, 3rd person, Singular"),
        ("V-AOM-3S", "Verb, Aorist, Middle, Optative, 3rd person, Singular"),  # was an imperative
        ("RELPRO-NMS", "Relative Pronoun - Nominative Masculine Singular"),     # was "Personal"
        ("ADJ-NMS-C", "Adjective, Nominative Masculine Singular, Comparative"),
        ("DIR", "Directional or paragogic he"),
    ])
    def test_corrected_entries(self, code: str, meaning: str) -> None:
        assert hm.short_meaning(DICTIONARY[code]) == meaning

    def test_every_label_has_the_right_kind_of_value(self) -> None:
        for code, d in DICTIONARY.items():
            assert not re.search(r":</b>\s*(<br/>|</p>)", d), code      # an empty value
            assert not re.search(r"Voice:</b> (\d|Nominative|Genitive|Dative|Accusative|Vocative)", d), code

    def test_definitions_use_balanced_basic_html(self) -> None:
        for key, d in DICTIONARY.items():
            for tag in ("p", "b", "i"):
                assert d.count(f"<{tag}>") == d.count(f"</{tag}>"), key


class TestResolveMorph:
    @pytest.mark.parametrize("parsing, morph", [
        ("Conj-w | V-Hifil-ConsecImperf-3ms | 3mp", "CW|V-HW-3MS|3MP"),
        ("Conj-w, Prep-l, Art | N-ms", "CW|PREP-L|ART|N-MS"),
        ("DirObjM | 3ms", "OM-3MS"),
        ("Adv-NegPrt", "NEG"),
        ("N-proper-ms", "NP-MS"),
        ("N-proper-fs | 3fs", "NP-FS|DIR"),
        ("Number-oms", "NU-OMS"),
        ("N-fsc | 3ms", "N-FSC-3MS"),
        ("Interjection | 1cs", "INJ|1CS"),
        ("Conj-w | N-cpc | 3fp", "CW|N-CPC|3FP"),
        ("Number-cpc | 3mp", "NU-CPC|3MP"),
        ("N-fsc | 2fs2", "N-FSC-2FS"),
        ("V-Qal-Imperf-3mp | Pn", "V-QI-3MP"),
        ("Conj-w, Pr | V-Qal-ConjPerf-1cs", "CW|PRO-R|V-QV-1CS"),
        ("Pg, Prep-k | Pro-ms", "INTERROG|PREP-K|PRO-MS"),
        ("V-PIM/P-1P", "V-PIM-P-1P"),               # Greek
        ("Pd | N-ms", None),
        ("Art | N-proper-gms", None),
        ("", None),
    ])
    def test_resolve(self, parsing: str, morph: str | None) -> None:
        assert importer._resolve_morph(parsing) == morph

    @pytest.mark.parametrize("parsing, text, strongs, morph", [
        # Regression: only names were told apart from a "her" suffix
        ("N-fs | 3fs", "אָ֑רְצָה", "776", "N-FS|DIR"),
        ("N-ms | 3fs", "יָ֖מָּה", "3220", "N-MS|DIR"),
        ("Art | N-ms | 3fs", "הַמִּדְבָּֽרָה׃ס", "4057", "ART|N-MS|DIR"),
        ("N-ms | 3fs", "וּמִמַּ֣עֲרָבָ֔הּ", "4628", "N-MS-3FS"),     # Isaiah 45:6
        ("N-fsc | 3fs", "אַרְצָהּ", "776", "N-FSC-3FS"),
        ("N-ms | 3ms", "", None, "N-MS|3MS"),
        ("Adv | 3fs", "שָׁ֖מָּה", "8033", "ADV|DIR"),
        ("Prep-m | Adv | 3fs", "מִלְמָ֑עְלָה", "4605", "PREP-M|ADV|DIR"),
        ("Adv | 3fs", "קֵ֖דְמָה", "6924", "ADV|DIR"),
        ("Adv | 3fs", "אֵינֶ֛נָּה", "369", "ADV-3FS"),
        ("Adv | 3fs", "סְבִיבֹתֶ֖יהָ", "5439", "ADV-3FS"),
        ("Adv | 3fs", "עֲדֶֽנָה׃", "5728", "ADV"),
    ])
    def test_directional_he(self, parsing: str, text: str, strongs: str | None, morph: str) -> None:
        assert importer._resolve_morph(parsing, text, strongs) == morph

    def test_import_uses_the_word_itself(self, tmp_path: Path) -> None:
        rows = SAMPLE.read_text(encoding="utf-8").splitlines(keepends=True)
        i = next(i for i, r in enumerate(rows) if "\tN-ms\t" in r)
        cells = rows[i].split("\t")
        cells[importer.COL_SOURCE_TEXT] = "שָׁ֖מָּה"
        cells[importer.COL_PARSING_SHORT], cells[importer.COL_STR_HEB] = "Adv | 3fs", "8033"
        rows[i] = "\t".join(cells)
        source = tmp_path / "t.tsv"
        source.write_text("".join(rows), encoding="utf-8")
        importer.import_bsb_table(source, tmp_path / "t.db")
        with sqlite3.connect(tmp_path / "t.db") as db:
            assert db.execute("SELECT morph FROM tokens WHERE strongs = '8033'").fetchall() == [("ADV|DIR",)]

    def test_codes_of_both_languages_are_reported(self) -> None:
        conn = sqlite3.connect(":memory:")
        conn.execute("CREATE TABLE tokens (language TEXT, morph TEXT)")
        conn.executemany("INSERT INTO tokens VALUES (?, ?)", [
            ("H", "V-QP-3MS|PPRO-AM3S"), ("A", "PREP"), ("G", "PPRO-AM3S"), ("G", "PREP"), ("G", None)])
        assert importer._codes_in_both_languages(conn) == {"PPRO-AM3S"}

    def test_every_code_has_an_entry(self) -> None:
        for parsing in _known_parsings():
            for code in (importer._resolve_morph(parsing) or "").split("|"):
                assert not code or code in DICTIONARY, (parsing, code)

    def test_known_parsings_resolve(self) -> None:
        unresolved = {p for p in _known_parsings() if importer._resolve_morph(p) is None}
        assert unresolved == {"Pd | V-Qal-Imperf-2fs", "V-Pual-Imperf"}


class TestCompoundNames:
    @staticmethod
    def _tag(words: list[tuple]) -> tuple[int, list[str | None]]:
        """Run the pass over (verse, parsing) words given in Hebrew order but
        stored in reverse bsb_sort order, as English order often is."""
        conn = sqlite3.connect(":memory:")
        conn.execute("CREATE TABLE tokens (bsb_sort INTEGER PRIMARY KEY, verse_id INTEGER, "
                     "source_sort REAL, language TEXT, parsing_short TEXT, morph TEXT)")
        for i, (verse, parsing) in enumerate(words):
            conn.execute("INSERT INTO tokens VALUES (?, ?, ?, 'H', ?, ?)",
                         (100 - i, verse, i, parsing, importer._resolve_morph(parsing)))
        count = importer._tag_compound_names(conn)
        return count, [m for (m,) in conn.execute("SELECT morph FROM tokens ORDER BY source_sort")]

    def test_first_half_of_a_name(self) -> None:
        assert self._tag([(1, "DirObjM"), (1, None), (1, "N-proper-ms")]) == (
            1, ["OM", "NP", "NP-MS"])

    def test_every_leading_word_of_a_longer_name(self) -> None:
        count, morphs = self._tag([(1, None), (1, None), (1, None), (1, "N-proper-ms")])
        assert count == 3 and morphs[:3] == ["NP"] * 3

    def test_directional_name(self) -> None:
        assert self._tag([(1, None), (1, "N-proper-fs | 3fs")])[1] == ["NP", "NP-FS|DIR"]

    def test_blank_before_an_ordinary_word_stays_untagged(self) -> None:
        assert self._tag([(1, None), (1, "N-ms")]) == (0, [None, "N-MS"])

    def test_name_in_the_next_verse_does_not_count(self) -> None:
        assert self._tag([(1, None), (2, "N-proper-ms")])[0] == 0


@pytest.mark.parametrize("formatter, before", [
    (MySwordReverseInterlinearFormatter, "</ro>"),
    (MySwordForwardInterlinearFormatter, '<lm class="trans">'),
])
def test_mysword_word_is_plain_text_right_before_its_tags(formatter: type, before: str) -> None:
    # MySword's popup has no previous/next arrows if any markup is in between
    out = TestFormatterTags._render(formatter, "INJ|1CS")
    assert re.search(before + r"[^<>]+<WH2005><WTINJ><WT1CS></lm>", out)


@pytest.mark.parametrize("formatter", [MySwordReverseInterlinearFormatter,
                                       MySwordForwardInterlinearFormatter])
def test_mysword_keeps_each_tag_on_one_line(formatter: type) -> None:
    # V-QP-3MS used to break at its hyphen when two words shared a column
    [rule] = re.findall(r"^lm \{(.*?)\}", formatter.css, re.M)
    assert "white-space:nowrap" in rule


@pytest.mark.parametrize("formatter, classes", [
    (MySwordReverseInterlinearFormatter, ("bluegreen", "purple")),
    (MySwordForwardInterlinearFormatter, ("hebrew", "trans", "eng")),
])
def test_mysword_text_colors_come_from_the_theme(formatter: type, classes: tuple[str, ...]) -> None:
    # Regression: fixed colors were too dark to read in MySword's dark theme
    out = TestFormatterTags._render(formatter, "INJ|1CS")
    for name in classes:
        assert f'class="{name}"' in out
    for selector, rule in re.findall(r"([^{}]+)\{([^{}]*)\}", formatter.css):
        assert not re.search(r"(?<!-)color:", rule) or "hdg" in selector, selector


@pytest.mark.parametrize("formatter", [
    ESwordReverseInterlinearFormatter, ESwordForwardInterlinearFormatter,
    MySwordReverseInterlinearFormatter, MySwordForwardInterlinearFormatter])
def test_no_red_letters_and_a_faint_line(formatter: type) -> None:
    stem = SourceToken(id="1", text="x", strongs="G1", gloss="", token_class="", pos="",
                       noun_type="", morph="N-MS", lang="G", translit="x")
    word = SourceWord(tokens=[stem], stem=stem, text="x", lang="G")
    token = AlignedToken(english="Follow Me", source_words=[word], skip_space_after=False, is_red=True)
    out = formatter().render_verse([token])
    assert "Follow Me" in out
    assert not re.search("<(red|FR)>", out)
    assert "2px solid rgba(128,128,128,0.4)" in formatter.css
    assert not re.search(r"2px solid #", formatter.css)


def test_mysword_forward_hebrew_verse_runs_right_to_left() -> None:
    out = TestFormatterTags._render(MySwordForwardInterlinearFormatter, "INJ|1CS")
    assert out.startswith('<rtl class="rtl">')
    assert re.search(r"^\.rtl \{direction:rtl;", MySwordForwardInterlinearFormatter.css, re.M)


def test_esword_forward_hebrew_runs_right_to_left_without_a_wrapper() -> None:
    # The second selector is for e-Sword's own verse marker
    out = TestFormatterTags._render(ESwordForwardInterlinearFormatter, "INJ|1CS")
    # The mark keeps e-Sword's verse marker to the right of a heading
    assert out.startswith('\u200f<fib class="hx">')    # "heb" made e-Sword enlarge the text
    assert (":has(> fib.hx), :has(> * > fib.hx) {direction:rtl;"
            in ESwordForwardInterlinearFormatter.css)


@pytest.mark.parametrize("lang", ["H", "G"])
@pytest.mark.parametrize("formatter", [
    ESwordLemmaFormatter, ESwordLemmaDetailFormatter, ESwordScriptFormatter,
    ESwordReverseInterlinearFormatter, ESwordForwardInterlinearFormatter])
def test_esword_notes_are_not_inside_our_markup(formatter: type, lang: str) -> None:
    # Regression: BFI+ wrapped each verse in a <p>, and e-Sword then looked up
    # every note under the chapter's first verse ("not available")
    stem = SourceToken(id="1", text="x", strongs=f"{lang}1", gloss="", token_class="", pos="",
                       noun_type="", morph="N-MS", lang=lang, translit="x")
    word = SourceWord(tokens=[stem], stem=stem, text="x", lang=lang)
    token = AlignedToken(english="x", source_words=[word], skip_space_after=False,
                         notes=[{"noteId": "F1", "text": "n"}])
    out = formatter().render_verse([token, token], note_id_map={"F1": 1},
                                   xrefs=[{"key": "1", "text": "Joh 1:1"}], xref_placement=1)
    for ref in re.finditer("<not>", out):
        before = out[:ref.start()]
        assert len(re.findall(r"<\w", before)) == before.count("</"), before


def test_esword_interlinears_style_headings_alike() -> None:
    # Regression: BFI+'s sub-headings were plain text
    for formatter in (ESwordReverseInterlinearFormatter, ESwordForwardInterlinearFormatter):
        assert ".subhdg {color:#777; font-style:italic; font-weight:bold;}" in formatter.css


def test_esword_forward_original_leads_and_english_is_gray() -> None:
    css = ESwordForwardInterlinearFormatter.css
    [original] = re.findall(r"^src hb, src gk \{(.*?)\}", css, re.M)
    [english] = re.findall(r"^fib eng \{(.*?)\}", css, re.M)
    assert "color" not in original
    assert "color:#808080" in english


def test_esword_transliteration_is_the_same_size_in_both_interlinears() -> None:
    # Regression: BFI+'s was a tenth smaller than BRI+'s
    [forward] = re.findall(r"^src ltn \{(.*?)\}", ESwordForwardInterlinearFormatter.css, re.M)
    [block] = re.findall(r"^fib \{(.*?)\}", ESwordForwardInterlinearFormatter.css, re.M)
    [column] = re.findall(r"^lm \{(.*?)\}", ESwordReverseInterlinearFormatter.css, re.M)
    assert "font-size" not in forward
    assert "font-size:0.85em" in block and "font-size:.85em" in column


def test_esword_text_colors_stay_in_their_own_module() -> None:
    # Regression: comparing Bibles applies every module's CSS to all of them, so
    # BRI+ turned BFI+'s Greek teal, and BFI+ some of BRI+'s English gray
    for css in (ESwordReverseInterlinearFormatter.css, ESwordForwardInterlinearFormatter.css):
        for selectors, rule in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
            if re.search(r"(?<!-)color:", rule):
                assert not {"hb", "gk", "eng"} & {s.strip() for s in selectors.split(",")}, selectors


def _contrast(color: str, background: str) -> float:
    """WCAG contrast ratio of two #rrggbb colors."""
    def luminance(value: str) -> float:
        parts = [int(value[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        r, g, b = [p / 12.92 if p <= 0.03928 else ((p + 0.055) / 1.055) ** 2.4 for p in parts]
        return 0.2126 * r + 0.7152 * g + 0.0722 * b
    low, high = sorted((luminance(color), luminance(background)))
    return (high + 0.05) / (low + 0.05)


@pytest.mark.parametrize("formatter", [ESwordReverseInterlinearFormatter,
                                       ESwordForwardInterlinearFormatter])
def test_esword_text_colors_are_readable_in_light_and_dark_mode(formatter: type) -> None:
    # Regression: BRI+'s teal had a contrast of 2.5 in dark mode
    colors = re.findall(r"(?<!-)color:\s*([^;}]+)", formatter.css)
    assert colors
    for color in colors:
        value = "#" + color[1:] * 2 if len(color) == 4 else color
        assert _contrast(value, "#ffffff") > 3.8, color
        assert _contrast(value, "#121212") > 3.8, color


def test_btb_lines_are_readable_in_light_and_dark_mode() -> None:
    for color in (intralinear.COLOR_PRIMARY, intralinear.COLOR_HELPER):
        assert _contrast(color, "#ffffff") > 4.2, color
        assert _contrast(color, "#121212") > 4.2, color


def test_mysword_forward_transliteration_reads_left_to_right() -> None:
    # Inside the right-to-left verse, the first mark of ’ĕ·lō·hîm moved to its end
    [rule] = re.findall(r"^lm \{(.*?)\}", MySwordForwardInterlinearFormatter.css, re.M)
    assert "direction:ltr" in rule


def test_esword_link_box_holds_the_word_but_not_its_tags() -> None:
    out = TestFormatterTags._render(ESwordReverseInterlinearFormatter, "INJ|1CS")
    assert re.search(r"<lm><wd><hb>[^<]+</hb><ltn>[^<]+</ltn><sb><num>H2005</num></sb></wd><mb>", out)


def test_esword_word_without_a_number_has_no_link() -> None:
    # e-Sword's link is stretched over the word, so an empty one would be tappable
    word = SourceWord(tokens=[], stem=SourceToken(
        id="1", text="לָךְ", strongs="", gloss="", token_class="", pos="", noun_type="",
        morph="PREP-2MS", lang="H", translit="lāḵ"), text="לָךְ", lang="H")
    out = ESwordReverseInterlinearFormatter().render_verse(
        [AlignedToken(english="to you", source_words=[word], skip_space_after=False)])
    assert "<num>" not in out and "<sb><nn>&nbsp;</nn></sb></wd><mb><tvm>PREP-2MS" in out


def test_import_lists_untagged_words(tmp_path: Path, capsys: pytest.CaptureFixture) -> None:
    rows = SAMPLE.read_text(encoding="utf-8").splitlines(keepends=True)
    i = next(i for i, r in enumerate(rows) if "\tV-Qal-Perf-3ms\t" in r)
    rows[i] = rows[i].replace("\tV-Qal-Perf-3ms\t", "\tPd | N-ms\t")
    source = tmp_path / "t.tsv"
    source.write_text("".join(rows), encoding="utf-8")
    importer.import_bsb_table(source, tmp_path / "t.db")
    assert re.search(r"1  Pd \| N-ms  \(first: \S+ \d+:\d+\)", capsys.readouterr().out)


def test_forward_order_marks_words_without_english(tmp_path: Path) -> None:
    importer.import_bsb_table(SAMPLE, tmp_path / "t.db")
    composer = TableComposer(tmp_path / "t.db", direction=MappingDirection.SOURCE_TO_TARGET)
    tokens = next(tokens for ref, tokens, *_ in composer.iter_verses() if ref == "Gen.1.4")
    assert [(t.source_words[0].stem.strongs, t.english) for t in tokens[:3]] == [
        ("H7200", "saw"), ("H430", "And God"), ("H853", "-")]
    assert [t.english for t in tokens if t.source_words[0].stem.strongs == "H996"] == ["…", "from"]


def test_forward_order_has_the_same_red_letters(tmp_path: Path) -> None:
    # BSB marks red from the first English word, so an untranslated word before
    # it (Matthew 13:3, "Behold") is only red by belonging to that word
    path = tmp_path / "t.db"
    importer.import_bsb_table(SAMPLE, path)
    with sqlite3.connect(path) as db:
        silent, spoken = db.execute(
            "SELECT a.bsb_sort, b.bsb_sort FROM tokens a JOIN tokens b "
            "ON b.bsb_sort = a.bsb_sort + 1 AND b.verse_id = a.verse_id "
            "WHERE a.gloss_type = 'untranslated' AND a.punctuation IS NULL AND a.end_quote IS NULL "
            "AND b.gloss_type = 'text' AND a.language = 'G'").fetchone()
        db.execute("UPDATE tokens SET par_class = '<span class=|red|>' WHERE bsb_sort = ?", (spoken,))

    def red(direction: MappingDirection) -> set[str]:
        return {sw.stem.id for _, tokens, *_ in TableComposer(path, direction=direction).iter_verses()
                for token in tokens if token.is_red for sw in token.source_words}

    forward = red(MappingDirection.SOURCE_TO_TARGET)
    assert {str(silent), str(spoken)} <= forward
    assert forward == red(MappingDirection.TARGET_TO_SOURCE)


@pytest.mark.parametrize("formatter, opening", [
    (ESwordReverseInterlinearFormatter, "<tvm>"),
    (MySwordReverseInterlinearFormatter, "<WT"),
    (ESwordForwardInterlinearFormatter, "<tvm>"),
    (MySwordForwardInterlinearFormatter, "<WT"),
])
class TestFormatterTags:
    @staticmethod
    def _render(formatter: type, morph: str) -> str:
        stem = SourceToken(id="1", text="הִנְנִי", strongs="H2005", gloss="Behold",
                           token_class="Interjection | 1cs", pos="", noun_type="",
                           morph=morph, lang="H", after=" ", translit="hin·nî",
                           lemma_translit="")
        word = SourceWord(tokens=[stem], stem=stem, text=stem.text, lang="H")
        token = AlignedToken(english="Behold", source_words=[word], skip_space_after=False)
        return formatter().render_verse([token])

    def test_one_link_per_code(self, formatter: type, opening: str) -> None:
        out = self._render(formatter, "INJ|1CS")
        assert f"{opening}INJ" in out and f"{opening}1CS" in out

    def test_untagged_word_gets_no_link(self, formatter: type, opening: str) -> None:
        out = self._render(formatter, "")
        assert opening not in out and "Interjection" not in out
