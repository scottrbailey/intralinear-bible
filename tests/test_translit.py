"""
Tests for Hebrew and Greek transliteration.
Run with: pytest tests/test_translit.py
"""
import unicodedata
import pytest
import translit

def nfc(s: str) -> str:
    return unicodedata.normalize('NFC', s)


@pytest.fixture(scope="module")
def tl():
    fn = translit.make_transliterator("phonetic_dot")
    return lambda word: fn(word, "phonetic_dot")


@pytest.fixture(scope="module")
def gk():
    """Greek transliterator (phonetic_dot scheme, proper-noun casing)."""
    fn = translit.make_transliterator("phonetic_dot")
    return lambda word, proper=True: nfc(fn(word, "G", is_proper=proper))


# ── Qamats gadol vs qamats qatan ────────────────────────────────────────────

class TestQamatsGadol:
    """Monosyllabic words with qamats must be gadol (ā, rendered 'a'), never qatan (ō, 'o').
    A monosyllabic word is inherently accented, so qamats qatan is impossible.
    All examples carry cantillation or meteg to make the accent explicit;
    the output carries no stress mark, since a one-syllable word has nothing
    to contrast it with (see TestMonosyllableStress)."""

    CASES = [
        # (Hebrew, strongs, expected_substr, label)
        ("שָׁ֔ם",   "H8033", "sham",  "sham — there"),
        ("רָֽע",    "H7451", "ra",    "ra — evil"),
        ("נָ֥ע",    "H5303", "na",    "na — wanderer"),
        ("נָ֖ד",    "H5110", "nad",   "nad — wanderer"),
        ("אָ֣ז",    "H0227", "az",    "az — then"),
        ("חָ֥ם",    "H2526", "cham",  "Ham — proper name"),
        ("נָ֣א",    "H4994", "na",    "na — please"),
        ("הָ֑ם",    "H1990", "ham",   "Ham — place name"),
        ("דָּֽן",   "H1835", "dan",   "Dan — proper name"),
        ("גָ֑ד",    "H1409", "gad",   "Gad — proper name"),
        ("גָ֑ל",    "H1530", "gal",   "gal — wave"),
        ("בָ֞ר",    "H1250", "var",   "bar — grain"),
        ("עָֽז",    "H5794", "az",    "az — strong"),
    ]

    @pytest.mark.parametrize("hebrew,strongs,substr,label", CASES)
    def test_monosyllabic_qamats_is_gadol(self, tl, hebrew, strongs, substr, label):
        result = tl(hebrew)
        assert substr in result, (
            f"{strongs} {label}: expected '{substr}' in output, got {result!r}"
        )


class TestQamatsQatanLegitimate:
    """Multi-syllable words where qamats qatan IS correct (closed, unaccented syllable).
    We should NOT regress these."""

    CASES = [
        # הָיְתָ֥ה — was the original bug trigger; first qamats is gadol
        ("הָיְתָ֥ה", "H1961", "táh", "hayetah — she was (accent on last syllable)"),
        # כָּל־ in construct with following word often appears; standalone test
        ("כָּל־", "H3605", "kol", "kol — all/every; occurs only before maqaf"),
    ]

    @pytest.mark.parametrize("hebrew,strongs,substr,label", CASES)
    def test_qamats_qatan_preserved(self, tl, hebrew, strongs, substr, label):
        result = tl(hebrew)
        assert substr in result, (
            f"{strongs} {label}: expected '{substr}' in output, got {result!r}"
        )


# ── Pe / Samekh paragraph-marker detection ──────────────────────────────────

class TestPeSamekh:
    """Pe (פ) and Samekh (ס) are paragraph markers ONLY when they appear as
    standalone tokens (no other Hebrew consonant in the same token).  When they
    appear inside a real word they must be transliterated normally."""

    CASES = [
        # Final samekh — vowel carried by previous syllable or by meteg/cantillation
        ("חָמָֽס",   "H2555", "s",  "Hamas — violence (final samekh)"),
        ("תִירָֽס",  "H8494", "s",  "Tiras — proper name (final samekh+meteg)"),
        ("כּוֹס",    "H3563", "s",  "kos — cup (final samekh no vowel)"),
        ("אָפֵ֖ס",   "H0656", "s",  "afes — to cease (final samekh)"),
        ("מַס",      "H4522", "s",  "mas — tribute (final samekh bare)"),
        # Medial samekh with dagesh forte — geminate splits across the syllable
        # boundary (matches kap·pᵉ / him·mol), so the doubled consonant is
        # separated by the syllable separator: sꞏs not ss.
        ("יְכֻסּ֗וּ", "H3680", "sꞏs", "yekhusu — will cover (medial samekh dagesh forte)"),
        # Initial samekh
        ("סוּתֽ",    "H5497", "s",  "suth — garment (initial samekh)"),
        ("אֲסוּרִ֑ים", "H0631", "s", "asurim — prisoners (medial samekh)"),
        # Initial pe
        ("פ֥וּט",    "H6316", "f",  "Put — proper name (initial pe)"),
        ("פּ֥וֹטִיפַר", "H6318", "p", "Potiphar (initial pe+dagesh)"),
        # Medial pe with dagesh forte — same geminate split as above: pꞏp not pp.
        ("צִפּ֥וֹר",  "H6833", "pꞏp", "tsippor — bird (medial pe dagesh forte)"),
    ]

    @pytest.mark.parametrize("hebrew,strongs,substr,label", CASES)
    def test_pe_samekh_in_word_not_skipped(self, tl, hebrew, strongs, substr, label):
        result = tl(hebrew)
        assert substr in result, (
            f"{strongs} {label}: expected '{substr}' in output, got {result!r}"
        )

    def test_standalone_pe_skipped(self, tl):
        """Standalone פ (Petuchah marker) with no vowel should produce empty output."""
        standalone_pe = "פ"  # bare pe, no vowel, no adjacent consonants
        result = tl(standalone_pe)
        assert result == "", f"Standalone pe should be empty, got {result!r}"

    def test_standalone_samekh_skipped(self, tl):
        """Standalone ס (Setumah marker) with no vowel should produce empty output."""
        standalone_samekh = "ס"
        result = tl(standalone_samekh)
        assert result == "", f"Standalone samekh should be empty, got {result!r}"


# ── Doubled-consonant syllable separator ────────────────────────────────────

class TestDoubledConsonant:
    """A word-initial doubled consonant should NOT produce a spurious syllable dot."""

    def test_mayim_no_leading_dot(self, tl):
        """מַיִם (H4325, water) — begins with mem-dagesh: should be 'mmá·yim', not 'm·má·yim'."""
        result = tl("מַּ֫יִם")
        assert not result.startswith("m·"), (
            f"Spurious leading syllable dot: {result!r}"
        )


# ── Dagesh lene after shin/sin + silent sheva ───────────────────────────────

class TestDageshLeneAfterShinSin:
    """A BGDKPT dagesh after shin/sin with silent sheva is lene, not forte.
    Regression: the shin/sin dot was mistaken for a vowel, so the consonant
    was doubled (mishp·pa·tím, vehammishppatim)."""

    CASES = [
        # (Hebrew, scheme, expected)
        ("וְהַמִּשְׁפָּטִ֑ים", "brill_simple", "vᵉ·ham·mish·pa·tím"),
        ("מִשְׂפָּט",        "brill_simple", "mis·pát"),
        ("יִשְׁבְּרוּ",       "brill_simple", "yish·bᵉ·rú"),
        ("וְהַמִּשְׁפָּטִ֑ים", "sbl_simple",   "vehammishpatim"),
        ("מִשְׂפָּט",        "sbl_simple",   "mispat"),
        ("יִשְׁבְּרוּ",       "sbl_simple",   "yishberu"),
    ]

    @pytest.mark.parametrize("heb,scheme,expected", CASES)
    def test_no_doubling(self, heb: str, scheme: str, expected: str) -> None:
        assert translit.hebrew_translit(heb, scheme) == expected


class TestTrailingMaqaf:
    """A trailing maqaf (kept on BSB's tokens) is dropped in every scheme.
    Regression: it came through as a dangling hyphen (al-, vay·hi-)."""

    @pytest.mark.parametrize("scheme", list(translit.SCHEMES))
    @pytest.mark.parametrize("heb", ["עַל־", "וַֽיְהִי־", "כָּל־", "אֶת־"])
    def test_dropped(self, heb: str, scheme: str) -> None:
        with_maqaf = translit.hebrew_translit(heb, scheme)
        assert "-" not in with_maqaf, with_maqaf

    def test_internal_maqaf_kept(self) -> None:
        """Compound names (lemma headwords) keep their joining hyphen."""
        assert "-" in translit.hebrew_translit("אִי־כָבוֹד", "brill_simple")


class TestMonosyllableStress:
    """A one-syllable word gets no stress mark, even with cantillation or
    meteg. Regression: ét, shám, ál-."""

    @pytest.mark.parametrize("heb,expected", [
        ("אֵ֥ת",  "et"),
        ("שָׁ֔ם", "sham"),
        ("עַֽל־", "al"),
    ])
    def test_no_stress(self, tl, heb: str, expected: str) -> None:
        assert tl(heb) == expected

    def test_polysyllable_keeps_stress(self, tl) -> None:
        assert tl("בְּרֵאשִׁ֖ית") == "beꞏreꞏshít"


class TestMetegVsSilluq:
    """U+05BD is meteg (secondary stress: no mark) except as silluq, the sole
    accent of a verse-final word (primary stress: marked). Regression:
    meteg was marked as stress (há·a·dám, váy·hi)."""

    @pytest.mark.parametrize("heb,expected", [
        ("הָֽאָדָ֔ם",  "ha·a·dám"),    # meteg beside a real accent
        ("וַֽיְהִי־",   "vay·hi"),      # meteg on a maqaf-joined word
        ("לֵאמֹֽר",    "le·mór"),      # silluq: the word's only accent
        ("הָאָֽרֶץ׃",  "ha·á·retz"),   # silluq before sof pasuq
    ])
    def test_stress(self, heb: str, expected: str) -> None:
        assert translit.hebrew_translit(heb, "brill_simple") == expected


class TestPositionalAccents:
    """Accents written on a word's first or last letter whatever its stress
    (pashta, segolta, telisha, zarqa, dehi, yetiv, geresh muqdam) don't mark
    their own syllable. Regression: stress lost (vay·hi) or on the first
    syllable (át·tem)."""

    @pytest.mark.parametrize("heb,expected", [
        ("וַֽיְהִי֙",   "vay·hí"),      # pashta on a silent final yod
        ("רוּחַ֙",     "rú·ach"),      # furtive patach skipped
        ("אַ֭תֶּם",     "at·tém"),      # dehi (prepositive)
        ("מֵ֩תָה֩",    "mé·tah"),      # telisha written twice: first copy
        ("שָׁ֝א֗וּל",   "sha·úl"),      # geresh muqdam + revia
    ])
    def test_stress(self, heb: str, expected: str) -> None:
        assert translit.hebrew_translit(heb, "brill_simple") == expected


class TestSegolateStress:
    """With only a positional accent, a segolate is stressed on its
    next-to-last syllable; other words default to the last."""

    @pytest.mark.parametrize("heb,expected", [
        ("יֹּאמֶר֩", "yyó·mer"),    # silent aleph between the vowels
        ("קֹ֙דֶשׁ",  "qó·desh"),
        ("סֵפֶר֙",   "sé·fer"),
        ("זֶ֙רַע",   "zé·ra"),      # patach beside a guttural
        ("מֹשֶׁה֙",  "mo·shéh"),    # open final syllable
        ("אַתֶּם֙",  "at·tém"),     # dagesh: not a segolate
        ("בָּבֶל֙",  "ba·vél"),     # qamats + segol: left at the default
    ])
    def test_stress(self, heb: str, expected: str) -> None:
        assert translit.hebrew_translit(heb, "brill_simple") == expected


class TestTwoOrdinaryAccents:
    """With two ordinary accents, the last is the main one."""

    @pytest.mark.parametrize("heb,expected", [
        ("מ֣וֹעֲדִ֔ים", "mo·a·dím"),
        ("אַ֨בְרָהָ֔ם", "av·ra·hám"),
    ])
    def test_stress(self, heb: str, expected: str) -> None:
        assert translit.hebrew_translit(heb, "brill_simple") == expected


class TestConsonantalYod:
    """A yod with its own vowel or a dagesh is a consonant, even after
    hiriq. Regression: it was dropped as a vowel letter (a·do·ni·hu,
    tzi·on, chiz·qih)."""

    @pytest.mark.parametrize("heb,expected", [
        ("אֲדֹנִיָּ֨הוּ֙", "a·do·niy·yá·hu"),
        ("צִיּ֑וֹן",     "tziy·yón"),
        ("אִ֭יּוֹב",     "iy·yóv"),
        ("חִזְקִיָּ֖ה",  "chiz·qiy·yáh"),
    ])
    def test_kept(self, heb: str, expected: str) -> None:
        assert translit.hebrew_translit(heb, "brill_simple") == expected

    def test_vowel_letter_yod_still_dropped(self) -> None:
        assert translit.hebrew_translit("אֱלֹהִ֑ים", "brill_simple") == "e·lo·hím"


class TestStressOnSilentLetter:
    """An accent on a letter written as nothing (ayin, aleph) moves to the
    syllable whose vowel follows. Regression: ye·o·ru."""

    def test_ayin(self) -> None:
        assert translit.hebrew_translit("יֵע֨וֹרוּ֙", "brill_simple") == "ye·ó·ru"


class TestQamatsBeforeSheva:
    """A qamats before a simple sheva: gadol (vocal sheva) with a meteg or an
    accent, qatan (silent sheva) without -- except in verb forms, which are
    gadol regardless, since WLC often omits the meteg there. Regression:
    cha·khᵉ·máh for חָכְמָה."""

    @pytest.mark.parametrize("heb,expected", [
        ("חָכְמָ֖ה",    "chokh·máh"),
        ("חָ֭כְמָה",    "chokh·máh"),     # dehi doesn't mark the syllable
        ("אָזְנֵ֣י",    "oz·né"),
        ("קָרְבַּ֥ן",   "qor·bán"),
        ("יָרָבְעָ֖ם",  "ya·rov·ám"),
        ("קָדְשֽׁ",     "qodsh"),         # suffix split off
        ("אָֽכְלָ֖ה",   "a·khᵉ·láh"),     # meteg: gadol
        ("לָ֣ךְ",       "lakh"),          # sheva on the last letter
    ])
    def test_no_parsing(self, heb: str, expected: str) -> None:
        assert translit.hebrew_translit(heb, "brill_simple") == expected

    @pytest.mark.parametrize("heb,parsing,expected", [
        ("הָיְתָ֥ה",     "V-Qal-Perf-3fs",   "ha·yᵉ·táh"),
        ("הָיְתָ֥ה",     "Vqp3fs",           "ha·yᵉ·táh"),
        ("יָדְע֖וּ",     "Vqp3cp",           "ya·dᵉ·ú"),
        ("יִכָּשְׁל֖וּ",  "VNi3mp",           "yik·ka·shᵉ·lú"),
        ("מְשָׁרְתִ֖ים",  "Vprmpa",           "mᵉ·sha·rᵉ·tím"),
        ("זָכְרָה",      "V-Qal-Imp-ms | Pn", "zokh·ráh"),    # imperative: qatan
        ("הָקְטַ֖ל",     "V-Hofal-Perf-3ms", "hoq·tál"),     # Hophal: qatan
        ("חָכְמָ֖ה",     "N-fs",             "chokh·máh"),
    ])
    def test_with_parsing(self, heb: str, parsing: str, expected: str) -> None:
        fn = translit.make_transliterator("brill_simple", "SIMPLE",
                                          syllable_sep="·", stress_marker="\u0301")
        assert fn(heb, "H", parsing=parsing) == expected


class TestIsGadolVerb:

    @pytest.mark.parametrize("parsing,expected", [
        ("V-Qal-Perf-3fs", True),
        ("Conj-w | V-Qal-ConjPerf-3cp V-FAI-3P", True),
        ("V-Qal-Imperf-3mp", True),      # Imperf is not Imp
        ("V-Nifal-Imperf-3mp", True),
        ("Vqp3fs", True),
        ("V-Qal-Imp-ms", False),
        ("V-Qal-Inf", False),
        ("V-Hofal-Perf-3ms", False),
        ("Vqc", False),
        ("VHp3ms", False),
        ("N-fs", False),
        ("Ncfsa", False),
        ("", False),
    ])
    def test_tags(self, parsing: str, expected: bool) -> None:
        assert translit.is_gadol_verb(parsing) is expected


class TestSourceWordParsing:
    """SourceWord.parsing is the source's own tag, with nothing appended.
    Regression: our dictionary key was joined on the end, so the rules that
    match the end of a BSB tag never fired in a build (qé·dᵉ·mah)."""

    @pytest.mark.parametrize("text,parsing,morph,expected", [
        ("קֵ֣דְמָה",    "Adv | 3fs", "ADV-3FS",  "qéd·mah"),
        ("לָ֥יְלָה",    "N-ms",      "N-MS",     "láy·lah"),
        ("הִשָּׁ֤בְעָה", "V-Nifal-Imp-ms | 3fs", "V-NM-MS|PPRO-AF3S", "hish·shá·vᵉ·ah"),
    ])
    def test_table_composer(self, text: str, parsing: str, morph: str, expected: str) -> None:
        from table_composer import _to_source_word
        row = {"bsb_sort": 1, "source_text": text, "strongs": "1", "language": "H",
               "english": "", "parsing_short": parsing, "parsing_full": "",
               "morph": morph, "translit": ""}
        word = _to_source_word(row, {})
        assert word.parsing == parsing
        fn = translit.make_transliterator("brill_simple", "SIMPLE",
                                          syllable_sep="·", stress_marker="\u0301")
        assert fn(word.text, "H", parsing=word.parsing) == expected

    def test_no_parsing(self) -> None:
        from models import SourceToken, SourceWord
        stem = SourceToken(id="1", text="x", strongs="", gloss="", token_class="", pos="",
                           noun_type="", morph="NP", lang="H")
        assert SourceWord(tokens=[stem], stem=stem, text="x", lang="H").parsing == ""


class TestPenultPerfect:
    """Perfect 1cs/2ms/1cp are stressed before the ending. With only a
    positional accent the pointing doesn't say so; the parsing does.
    Regression: va·khi·tí for בָ֭כִיתִי."""

    @pytest.fixture
    def fn(self):
        return translit.make_transliterator("brill_simple", "SIMPLE",
                                            syllable_sep="·", stress_marker="\u0301")

    @pytest.mark.parametrize("heb,parsing,expected", [
        ("בָ֭כִיתִי",   "Vqp1cs",          "va·khí·ti"),
        ("בָ֭כִיתִי",   "V-Qal-Perf-1cs",  "va·khí·ti"),
        ("אָ֭חַזְתָּ",   "Vqp2ms",          "a·cház·ta"),
        ("אָמַרְנוּ֩",   "Vqp1cp",          "a·már·nu"),
        ("בֵּ֝רַֽכְנוּ",  "V-Piel-Perf-1cp", "be·rákh·nu"),
        ("בָ֭כִיתִי",   "Vqq1cs",          "va·khi·tí"),   # weqatal: ending
        ("בָ֭כִיתִי",   "",                "va·khi·tí"),   # no parsing: default
        ("שָׁמַרְתִּ֣י",  "Vqp1cs",          "sha·mar·tí"),  # ordinary accent wins
    ])
    def test_stress(self, fn, heb: str, parsing: str, expected: str) -> None:
        assert fn(heb, "H", parsing=parsing) == expected

    @pytest.mark.parametrize("parsing,expected", [
        ("V-Qal-Perf-1cs", True),
        ("V-Hifil-Perf-2ms", True),
        ("V-Qal-Perf-1cp", True),
        ("V-Qal-ConjPerf-1cp", True),
        ("V-Qal-ConjPerf-1cs", False),
        ("V-Qal-Perf-3fs", False),
        ("V-Qal-Perf-2mp", False),
        ("Vqp1cs", True),
        ("VNp2ms", True),
        ("Vqq1cp", True),
        ("Vqq2ms", False),
        ("Vqi1cs", False),
        ("Ncmsa", False),
        ("", False),
    ])
    def test_tags(self, parsing: str, expected: bool) -> None:
        assert translit.is_penult_perfect(parsing) is expected


class TestShevaAfterStressedLongVowel:
    """A sheva after an unstressed long vowel is vocal (הָיְתָה ha·yᵉ·táh);
    after the stressed vowel it is silent, closing the syllable.
    Regression: lá·yᵉ·lah for לָ֑יְלָה, om for עָם֙."""

    @pytest.mark.parametrize("heb,parsing,expected", [
        ("לָ֑יְלָה",     "",       "láy·lah"),
        ("הַלָּ֑יְלָה",   "",       "hal·láy·lah"),
        ("אָֽרְצָה",     "",       "ár·tzah"),      # silluq
        ("מִצְרָֽיְמָה",  "",       "mitz·ráy·mah"),
        ("שָׁ֑וְא",      "",       "shav"),
        ("וַיֵּ֕שְׁתְּ",   "",       "vay·yésht"),    # final cluster
        ("הָיְתָ֥ה",     "Vqp3fs", "ha·yᵉ·táh"),    # pretonic: vocal
        ("אָֽכְלָ֖ה",    "",       "a·khᵉ·láh"),    # meteg: vocal
        ("אָ֣הֳלֵי",     "",       "ó·ho·le"),      # before hateph qamats: qatan
        ("עָם֙",        "",       "am"),           # stressed qamats is gadol
        ("לָהּ֙",       "",       "lah"),
    ])
    def test_sheva(self, heb: str, parsing: str, expected: str) -> None:
        assert translit.hebrew_translit(heb, "brill_simple", parsing=parsing) == expected


class TestShevaBeforeSameConsonant:
    """A sheva on the first of two identical letters is vocal. Regression:
    the check compared the sheva mark, not its letter, and never matched."""

    @pytest.mark.parametrize("heb,expected", [
        ("הִנְנִ֨י",   "hi·nᵉ·ní"),
        ("הַלְלוּ",   "ha·lᵉ·lú"),
        ("יְחֹ֣קְקוּ",  "yᵉ·chó·qᵉ·qu"),
    ])
    def test_vocal(self, heb: str, expected: str) -> None:
        assert translit.hebrew_translit(heb, "brill_simple") == expected


class TestHophalPrefix:
    """A Hophal's prefix qamats is qatan, meteg or not. Regression:
    ha·chor·vát for הָֽחָרְבַֽת."""

    @pytest.mark.parametrize("heb,parsing,expected", [
        ("הָֽחָרְבַֽת",  "VHp3fs",           "ho·chor·vát"),
        ("הָשַּׁמָּ֖ה",   "VHc Sp3fs",        "hosh·sham·máh"),
        ("תָֽעָבְדֵ֔ם",  "VHi2ms Sp3mp",     "to·ov·dém"),
        ("הָקְטַ֖ל",    "V-Hofal-Perf-3ms", "hoq·tál"),
        ("יוּמָ֑ת",     "VHi3ms",           "yu·mát"),     # hollow verb: shureq prefix
        ("הָֽחָרְבַֽת",  "",                 "ha·chor·vát"),  # no parsing: meteg decides
    ])
    def test_prefix(self, heb: str, parsing: str, expected: str) -> None:
        assert translit.hebrew_translit(heb, "brill_simple", parsing=parsing) == expected

    @pytest.mark.parametrize("parsing,expected", [
        ("V-Hofal-Perf-3ms", True),
        ("VHp3ms", True),
        ("VHi2ms Sp3mp", True),
        ("Vhp3ms", False),           # Hiphil
        ("V-Hifil-Perf-3ms", False),
        ("Ncmsa", False),
        ("", False),
    ])
    def test_tags(self, parsing: str, expected: bool) -> None:
        assert translit.is_hophal(parsing) is expected


class TestQamatsBeforeMaqaf:
    """Qamats closed by a consonant before maqaf is qatan (כָּל־ kol); a
    silent final ה or א leaves it open and gadol. Regression: moh, at·toh."""

    @pytest.mark.parametrize("heb,expected", [
        ("כָּל־",       "kol"),
        ("חָק־",        "choq"),
        ("מָה־",        "mah"),
        ("אַתָּה־",      "at·tah"),
        ("תַֽאֲוָה־",    "ta·a·vah"),
        ("וַיִּקְרָא־",   "vay·yiq·ra"),
    ])
    def test_maqaf(self, heb: str, expected: str) -> None:
        assert translit.hebrew_translit(heb, "brill_simple") == expected


class TestShevaAfterSilentAleph:
    """A silent aleph between a long vowel and a sheva doesn't make the
    sheva silent: the vowel before it decides. Regression: vay·yom·rú."""

    @pytest.mark.parametrize("heb,expected", [
        ("וַיֹּאמְר֣וּ",  "vay·yo·mᵉ·rú"),
        ("יֹאכְל֖וּ",    "yo·khᵉ·lú"),
        ("רֹאשְׁךָ֔",    "ro·shᵉ·khá"),
        ("בְּרֵאשִׁ֖ית",  "bᵉ·re·shít"),    # aleph before a full vowel: unchanged
    ])
    def test_sheva(self, heb: str, expected: str) -> None:
        assert translit.hebrew_translit(heb, "brill_simple") == expected


class TestShortImperfectQamats:
    """A wayyiqtol or jussive with the stress pulled back has qamats qatan
    in its closed final syllable; nouns and suffixes keep qamats gadol.
    Regression: vay·yá·mat for וַיָּ֕מָת."""

    @pytest.mark.parametrize("heb,parsing,expected", [
        ("וַיָּ֕מָת",     "C Vqw3ms",               "vay·yá·mot"),
        ("וַיָּ֥קָם",     "V-Qal-ConsecImperf-3ms", "vay·yá·qom"),
        ("תָּ֥שָׁב",      "Vqj3fs",                 "tá·shov"),
        ("וַיָּ֕מָת",     "",                       "vay·yá·mat"),  # no parsing: unchanged
        ("בָּ֖רָק",       "Ncmsa",                  "bá·raq"),
        ("נְטַעְתָּם֙",    "Vqp2ms Sp3mp",           "nᵉ·tá·tam"),
        ("וַֽיְהַֽלְלָהּ",  "C Vpw3ms Sp3fs",         "vay·há·lᵉ·lah"),  # mappiq he
        ("יָהּ",         "Np",                     "yah"),
    ])
    def test_qamats(self, heb: str, parsing: str, expected: str) -> None:
        assert translit.hebrew_translit(heb, "brill_simple", parsing=parsing) == expected

    @pytest.mark.parametrize("parsing,expected", [
        ("C Vqw3ms", True),
        ("Vqj3fs", True),
        ("Vhw3ms", True),
        ("V-Qal-ConsecImperf-3ms", True),
        ("V-Qal-Imperf.Jus-3ms", True),
        ("V-Qal-ConjImperf.Jus-3ms", True),
        ("V-Qal-Imperf-3ms", False),
        ("Vqi3ms", False),
        ("Ncmsa", False),
        ("", False),
    ])
    def test_tags(self, parsing: str, expected: bool) -> None:
        assert translit.is_short_imperfect(parsing) is expected


class TestRetractedWayyiqtol:
    """A wayyiqtol with only a positional accent pulls its stress back onto
    an open penult when the last syllable is closed. Regression:
    vay·yi·vén for וַיִּבֶן֩."""

    @pytest.mark.parametrize("heb,parsing,expected", [
        ("וַיִּבֶן֩",     "C Vqw3ms",               "vay·yí·ven"),
        ("וַיָּקָם֩",     "C Vqw3ms",               "vay·yá·qom"),
        ("וַיִּיצֶר֩",    "C Vqw3ms",               "vay·yí·tzer"),   # vowel-letter yod between
        ("וַיִּשָּׁבַע֙",  "C VNw3ms",               "vay·yish·shá·va"),
        ("וַיָּקָם֩",     "V-Qal-ConsecImperf-3ms", "vay·yá·qom"),
        ("וַיִּשְׁבֹּת֙",  "C Vqw3ms",               "vay·yish·bót"),  # closed penult
        ("וַיָּבֹא֙",     "C Vqw3ms",               "vay·ya·vó"),     # open last syllable
        ("וַיֹּאמְרוּ֙",   "C Vqw3mp",               "vay·yo·mᵉ·rú"),
        ("וַֽיַּעֲמֹד֙",   "C Vqw3ms",               "vay·ya·a·mód"),  # hateph penult
        # Regression: a last-syllable tsere means no retraction (it would be segol)
        ("וַיִּקָּבֵר֙",   "C VNw3ms",               "vay·yiq·qa·vér"),
        ("וַיְמָאֵן֙",     "C Vpw3ms",               "vay·ma·én"),
        ("וַתְּמַהֵר֙",    "C Vpw3fs",               "vat·tᵉ·ma·hér"),
        ("וָֽאֹמַר֙",     "C Vqw1cs",               "va·o·már"),      # 1cs
        ("וַיַּנִּיחֵם֙",  "C Vhw3ms Sp3mp",         "vay·yan·ni·chém"),  # suffix
        ("יָשֵׂם֩",       "Vqj3ms",                 "ya·sém"),        # jussive, no waw
        ("וַיִּבֶן֩",     "",                       "vay·yi·vén"),    # no parsing
    ])
    def test_stress(self, heb: str, parsing: str, expected: str) -> None:
        assert translit.hebrew_translit(heb, "brill_simple", parsing=parsing) == expected

    @pytest.mark.parametrize("parsing,expected", [
        ("C Vqw3ms", True),
        ("VNw3fs", True),
        ("V-Hifil-ConsecImperf-3ms", True),
        ("C Vqw1cs", False),
        ("V-Qal-ConsecImperf-1cs", False),
        ("C Vhw3ms Sp3mp", False),
        ("V-Hifil-ConsecImperf-3ms | 3mp", False),
        ("Vqj3ms", False),
        ("", False),
    ])
    def test_tags(self, parsing: str, expected: bool) -> None:
        assert translit.is_retracting_wayyiqtol(parsing) is expected


class TestQuiescentAleph:
    """sbl_academic writes a quiescent aleph as ʾ; it closes the syllable
    before it. Regression: bə·rē·ʾšît."""

    @pytest.mark.parametrize("heb,expected", [
        ("בְּרֵאשִׁ֖ית", "bə·rēʾ·šît"),
        ("מְלָאכָ֖ה",  "mə·lāʾ·kāh"),
        ("לֵאמֹֽר",    "lēʾ·mōr"),
        ("הָֽאָדָ֔ם",  "hā·ʾā·dām"),   # aleph with its own vowel still opens
    ])
    def test_sbl_academic(self, heb: str, expected: str) -> None:
        assert translit.hebrew_translit(heb, "sbl_academic") == expected


class TestInternalMaqaf:
    """An internal maqaf (compound-name lemma headwords) is a word break:
    each side is syllabified on its own. Regression: be·t-el, i·sh-bo·shet."""

    @pytest.mark.parametrize("heb,scheme,expected", [
        ("בֵּית־אֵל",     "brill_simple", "bet-el"),
        ("אִישׁ־בֹּשֶׁת",  "brill_simple", "ish-bó·shet"),
        ("כָּל־הָאָרֶץ",  "brill_simple", "kol-ha·a·rétz"),
        ("כָּל־הָאָרֶץ",  "sbl_simple",   "kol-haarets"),
    ])
    def test_split_at_maqaf(self, heb: str, scheme: str, expected: str) -> None:
        assert translit.hebrew_translit(heb, scheme) == expected


class TestNonVowelPointsOnFinalHe:
    """Rafe and the extraordinary upper dot are not vowels: a final he carrying
    only those is still a silent mater, dropped by sbl_simple like its plain
    counterpart. Regression: they counted as the he's own vowel, so it was kept."""

    CASES = [
        # (marked form, plain form, label)
        ("הֵׄ֗מָּׄהׄ", "הֵ֗מָּה", "Num 3:39 — upper dots"),
        ("רְחֹקָ֜הׄ", "רְחֹקָ֜ה", "Num 9:10 — upper dot"),
        ("מַלְכָּהֿ", "מַלְכָּה", "rafe on final he"),
    ]

    @pytest.mark.parametrize("marked,plain,label", CASES)
    def test_matches_plain_form(self, marked: str, plain: str, label: str) -> None:
        assert (translit.hebrew_translit(marked, "sbl_simple")
                == translit.hebrew_translit(plain, "sbl_simple")), label

    def test_he_with_real_vowel_kept(self) -> None:
        """A final he with its own vowel stays consonantal."""
        assert translit.hebrew_translit("אֹתָהּ", "sbl_simple") == "otah"


class TestVowelSets:
    """FULL_VOWELS / VOWELS hold vowel signs and nothing else."""

    @pytest.mark.parametrize("mark", [
        "\u05BC", "\u05BD", "\u05BF", "\u05C1", "\u05C2", "\u05C4", "\u05C5",
    ])
    def test_non_vowels_excluded(self, mark: str) -> None:
        assert mark not in translit.VOWELS

    def test_sheva_only_in_vowels(self) -> None:
        assert translit.SHEVA in translit.VOWELS
        assert translit.SHEVA not in translit.FULL_VOWELS


class TestHasPrecedingVowelPoint:
    """has_preceding_vowel_point counts only real vowels."""

    @pytest.mark.parametrize("prefix,expected", [
        ("שְׁ", False),   # shin dot + sheva
        ("שְׂ", False),   # sin dot + sheva
        ("שׁ", False),    # shin dot alone
        ("בֿ", False),    # rafe
        ("שָׁ", True),    # shin dot + qamats
        ("מִּ", True),    # dagesh + hiriq
        ("כׇ", True),     # qamats qatan
    ])
    def test_marks(self, prefix: str, expected: bool) -> None:
        chars = list(prefix + "פּ")
        assert translit.has_preceding_vowel_point(chars, len(prefix)) is expected


# ── Greek syllabification ────────────────────────────────────────────────────

class TestGreekSyllabification:
    """Greek transliteration should include syllable separators (ꞏ) placed
    before the onset consonant(s) of each syllable, and a stress marker (´)
    on the accented vowel, derived from the original Greek diacritics."""

    SEP = 'ꞏ'   # sinological dot U+A78F
    ACC = '́'  # combining acute

    CASES = [
        # (Greek, expected_NFC, label)
        # Basic syllabification
        ('ποταμός',      'poꞏtaꞏmós',       'potamos — river, oxytone'),
        ('ἄνθρωπος',     'ánꞏthroꞏpos',     'anthropos — νθρ cluster: θρ onset, ν coda'),
        ('εὐαγγέλιον',   'euꞏanꞏgéꞏliꞏon', 'euangelion — gospel, 5 syllables'),
        ('αἷμα',         'haíꞏma',          'haima — blood, diphthong nucleus'),
        ('Ἰησοῦς',       'Iꞏeꞏsoús',        'Iesous — Jesus, 3 syllables'),
        ('πνεῦμα',       'pneúꞏma',         'pneuma — spirit, initial cluster'),
        ('λόγος',        'lóꞏgos',          'logos — word, paroxytone'),
        ('θεός',         'theꞏós',          'theos — God, hiatus not merged'),
        ('ἀγάπη',        'aꞏgáꞏpe',         'agape — love, proparoxytone'),
        ('κύριος',       'kýꞏriꞏos',        'kurios — lord, 3 syllables'),
        ('Ἰσραήλ',       'Isꞏraꞏél',        'Israel — 3 syllables'),
        # Dialytika: its own syllable, and ϋ after a vowel is u (regression)
        ('Μωϋσῆς',       'Moꞏuꞏsés',        'Mouses — Moses'),
        ('πραΰτητος',    'praꞏúꞏteꞏtos',    'prautetos — αΰ is not a diphthong'),
        ('Ἠσαΐας',       'Eꞏsaꞏíꞏas',       'Esaias — Isaiah'),
        ('ἰσχύϊ',        'iꞏschýꞏi',        'ischyi — υϊ is not a diphthong'),
        # Several words: no separator at the space, a stress in each (regression)
        ('Ἄρειος Πάγος', 'Áꞏreiꞏos Páꞏgos', 'Areios Pagos'),
        ('εἰ μή',        'ei mé',           'ei me'),
        ('μή¦γε',        'mé¦ge',           'me ge — divided differently by edition'),
        # Digraph fix: φ/χ/θ as single consonant must not be split
        ('Ἄφες',         'Áꞏphes',          'Aphes — φ single, goes with next syllable'),
        ('διαφέρετε',    'diꞏaꞏphéꞏreꞏte',  'diapherete — φ between vowels, not split'),
        ('καταφρονήσει', 'kaꞏtaꞏphroꞏnéꞏsei','kataphronEsei — φρ onset cluster intact'),
        ('ἀμφίβληστρον', 'amꞏphíꞏbleꞏstron', 'amphiblestron — μφ: φ onset, μ coda'),
        # Iota subscript: silent, so not written. Regression: bt spells it as an 'i'
        ('ᾠκοδόμησεν',   'oꞏkoꞏdóꞏmeꞏsen', 'okodomesen — ᾠ'),
        ('χρῄζετε',      'chréꞏzeꞏte',      'chrezete — ῄ'),
        ('ὥρᾳ',          'hóꞏra',           'hora — ᾳ'),
    ]

    @pytest.mark.parametrize("greek,expected,label", CASES)
    def test_syllabification(self, gk, greek, expected, label):
        result = gk(greek)
        assert result == expected, (
            f"{label}: got {result!r}, expected {expected!r}"
        )

    @pytest.mark.parametrize("greek,provided,expected", [
        ("Τρῳάδα", "Trōada", "Trō·á·da"),   # regression: Trōa·dá
        ("ἐρήμῳ", "erēmō", "e·rḗ·mō"),
    ])
    def test_iota_subscript_with_provided(self, greek: str, provided: str, expected: str) -> None:
        fn = translit.make_transliterator("brill_simple", None)
        assert unicodedata.normalize("NFC", fn(greek, "G", provided=provided)) == expected

    def test_no_sep_monosyllable(self, gk):
        """Monosyllabic words should have no syllable separator."""
        result = gk('ἐν')   # 'en' — in/on
        assert self.SEP not in result, f"Unexpected sep in monosyllable: {result!r}"

    def test_lowercase_common_noun(self, gk):
        """Common nouns (is_proper=False) should start lowercase."""
        result = gk('λόγος', proper=False)
        assert result[0].islower(), f"Common noun not lowercased: {result!r}"


class TestGreekInscriptions:
    """Words the text prints in capitals stay in capitals. Regression: only
    the first letter was lowercased (oU·TOS, on the sign on the cross)."""

    @pytest.mark.parametrize("greek,provided,expected", [
        ("ΟΥΤΟΣ", "HOUTOS", "HOU·TOS"),   # capitals have no breathing: h from the source
        ("Ο", "HO", "HO"),
        ("ΙΗΣΟΥΣ", "IĒSOUS", "I·E·SOUS"),
        ("ΘΕΩ", "THEŌ", "THE·O"),
        ("Ὁ", "Ho", "ho"),                # one letter, starting a sentence
        ("Ἢ", "Ē", "é"),
    ])
    def test_capitals(self, greek: str, provided: str, expected: str) -> None:
        fn = translit.make_transliterator("brill_simple", "SIMPLE")
        assert unicodedata.normalize("NFC", fn(greek, "G", provided=provided)) == expected


class TestGreekNames:
    """Greek names keep their capital. Regression: the table's Greek parsing
    doesn't mark names, so every word was lowercased."""

    @pytest.mark.parametrize("text,lemma,expected", [
        ("Ἰησοῦς", "I·e·soús", "I·e·soús"),
        ("Παῦλος", "Paú·los", "Paú·los"),
        ("Ἀρχὴ", "ar·ché", "ar·ché"),      # starts a sentence
        ("Θεὸς", "the·ós", "the·ós"),      # capital in the text only
        ("κυρίᾳ", "Ky·rí·a", "ky·rí·a"),   # capital in the dictionary only
        ("Παῦλος", "", "paú·los"),         # no dictionary form
    ])
    def test_capital(self, text: str, lemma: str, expected: str) -> None:
        from table_composer import _to_source_word
        row = {"bsb_sort": 1, "source_text": text, "strongs": "1", "language": "G",
               "english": "", "parsing_short": "N-NMS", "parsing_full": "Noun - Nominative",
               "morph": "N-NMS", "translit": ""}
        word = _to_source_word(row, {"G1": lemma})
        fn = translit.make_transliterator("brill_simple", "SIMPLE")
        assert unicodedata.normalize("NFC", fn(word.text, "G", word.is_proper)) == expected


class TestUnaccentedDefaultStress:
    """A word with no accent at all (a dictionary headword) gets the default
    stress: last syllable, or the one before it in a segolate. A word before
    maqaf stays unstressed."""

    @pytest.mark.parametrize("hebrew,expected", [
        ("דָּבָר",    "da·vár"),
        ("אֱלֹהִים",  "e·lo·hím"),
        ("חָכְמָה",   "chokh·máh"),
        ("מֶלֶךְ",    "mé·lekh"),
        ("אָב",      "av"),       # one syllable: qamats gadol, no mark
        ("כָּל־",     "kol"),      # before maqaf: unstressed, qatan
    ])
    def test_default(self, hebrew, expected):
        assert translit.hebrew_translit(hebrew, "brill_simple") == expected


class TestPatachYodSegolate:
    """Patach + yod-hiriq at the end (בַּיִת, the dual -ַיִם) is a segolate:
    stressed on the patach when no ordinary accent says otherwise."""

    @pytest.mark.parametrize("hebrew,expected", [
        ("בַּיִת",     "bá·yit"),
        ("אַיִל",     "á·yil"),
        ("מִצְרַיִם",  "mitz·rá·yim"),
        ("יָדַיִם",    "ya·dá·yim"),
        ("מִצְרַיִם֒", "mitz·rá·yim"),   # positional accent (zarqa)
        ("שָׁ֭מַיִם",  "sha·má·yim"),    # prepositive dehi
    ])
    def test_penult(self, hebrew, expected):
        assert translit.hebrew_translit(hebrew, "brill_simple") == expected


class TestDivineNamePrefixUnstressed:
    """A prefix on the Tetragrammaton is cut off from its accent by the
    divine-name substitution; it must not get the no-accent default stress,
    nor read its meteg as silluq. It is kept apart from the substitute by
    the scheme's syllable separator (regression: laYᵉ·hó·vah)."""

    @pytest.mark.parametrize("hebrew,expected", [
        ("וּבַיהוָ֥ה",  "u·va·Yᵉ·hó·vah"),
        ("וְלֵיהוִ֥ה",  "vᵉ·le·Yᵉ·hó·vah"),
        ("לַֽיהוָ֖ה",   "la·Yᵉ·hó·vah"),
        ("וּבַֽיהוָ֑ה",  "u·va·Yᵉ·hó·vah"),    # meteg on the prefix: not silluq
        ("וְ֝לַֽיהוָ֗ה",  "vᵉ·la·Yᵉ·hó·vah"),   # prepositive geresh muqdam on the prefix
        ("יְהוָ֥ה",     "Yᵉ·hó·vah"),        # no prefix, no separator
        ("אֶת־יְהוָ֖ה",  "et-Yᵉ·hó·vah"),     # maqaf kept before the substitute
    ])
    def test_prefix(self, hebrew: str, expected: str) -> None:
        assert translit.hebrew_translit(hebrew, "brill_simple") == expected

    def test_scheme_without_separator(self) -> None:
        assert translit.hebrew_translit("לַֽיהוָ֖ה", "sbl_simple") == "laYehovah"


class TestNesigahSheva:
    """A conjunctive accent pulled back by nesigah (before a word stressed on
    its first syllable) stresses an open syllable: the sheva after it stays
    vocal. A pausal or disjunctive stress is the word's own: silent."""

    @pytest.mark.parametrize("hebrew,parsing,expected", [
        ("וְהָ֥יְתָה",   "Conj-w | V-Qal-ConjPerf-3fs", "vᵉ·há·yᵉ·tah"),
        ("וַיֹּ֣אמְרוּ", "Conj-w | V-Qal-ConsecImperf-3mp", "vay·yó·mᵉ·ru"),
        ("יֹ֥שְׁבֵי",    "V-Qal-Prtcpl-mpc", "yó·shᵉ·ve"),
        ("יָ֣דְךָ",      "N-fs | 2ms", "yá·dᵉ·kha"),
    ])
    def test_vocal(self, hebrew, parsing, expected):
        assert translit.hebrew_translit(hebrew, "brill_simple", parsing=parsing) == expected

    @pytest.mark.parametrize("hebrew,parsing,expected", [
        ("לָ֑יְלָה",     "N-ms", "láy·lah"),         # atnach: pausal, own stress
        ("לָ֥יְלָה",     "N-ms", "láy·lah"),         # unstressed -āh: not nesigah
        ("בַּלָּ֥יְלָה", "Prep-b, Art | N-ms", "bal·láy·lah"),
        ("קֵ֣דְמָה",     "N-ms | 3fs", "qéd·mah"),   # BSB directional he
        ("קֵ֣דְמָה",     "Ncmsa Sd", "qéd·mah"),     # macula directional he
        ("מֵהָ֣לְאָה",   "Prep-m | Adv", "me·hál·ah"),
    ])
    def test_silent(self, hebrew, parsing, expected):
        assert translit.hebrew_translit(hebrew, "brill_simple", parsing=parsing) == expected


class TestUnstressedFinalAh:
    @pytest.mark.parametrize("hebrew,parsing,expected", [
        ("קֵדְמָה",  "N-ms | 3fs", True),
        ("סוּסָהּ",  "N-ms | 3fs", False),   # mappiq: "her horse"
        ("סוּסֶיהָ", "N-mp | 3fs", False),   # vowel after the he
        ("קֵדְמָה",  "Conj-w | Adv | 3fs", True),
        ("קֵדְמָה",  "Ncmsa Sd", True),
        ("הִשָּׁבְעָה", "V-Nifal-Imp-ms | 3fs", False),
        ("הִשָּׁבְעָה", "Conj-w | V-Nifal-Imp-ms | 3fs", False),
        ("לַיְלָה",  "N-ms", True),
        ("הָיְתָה",  "V-Qal-Perf-3fs", False),
        ("תּוֹרָה",  "N-fs", False),
    ])
    def test_detect(self, hebrew, parsing, expected):
        assert translit.has_unstressed_final_ah(parsing, list(hebrew)) is expected


class TestShevaAfterShureq:
    """A shureq (vav + dagesh, no vowel point) is a long vowel: the sheva
    after it is vocal. Regression: the dagesh was skipped when collecting
    the previous letter's vowels, so the conjunction וּ closed its syllable
    (uv·dé·rekh)."""

    @pytest.mark.parametrize("hebrew,expected", [
        ("וּבְדֶ֣רֶךְ",  "u·vᵉ·dé·rekh"),
        ("וּבְמוֹשַׁ֥ב", "u·vᵉ·mo·sháv"),
        ("וּלְכָל־",     "u·lᵉ·khol"),
        ("וּשְׁמוּאֵל",  "u·shᵉ·mu·él"),
        ("יוּכְל֖וּ",    "yu·khᵉ·lú"),     # mid-word shureq
        ("בָּר֥וּךְ",    "ba·rúkh"),       # word-final sheva stays silent
        ("צִוָּה",       "tziv·váh"),      # vav with its own vowel: not a shureq
    ])
    def test_vocal(self, hebrew, expected):
        assert translit.hebrew_translit(hebrew, "brill_simple") == expected


class TestShevaBeforeDageshLene:
    """A dagesh in a BGDKPT letter after a sheva can only be lene, which
    follows a closed syllable: the sheva is silent even after a long vowel.
    Regression: the long-vowel rule made it vocal (su·mᵉ·po·nᵉ·yáh)."""

    @pytest.mark.parametrize("hebrew,expected", [
        ("סוּמְפֹּ֣נְיָ֔ה", "sum·po·nᵉ·yáh"),
        ("וּמָ֨רְדֳּכַ֔י",  "u·mor·do·kháy"),
        ("שֵׁשְׁבַּצַּ֣ר",  "shesh·batz·tzár"),
        ("בֹּ֣שְׁתִּי",     "bósh·ti"),       # shin-tav, but not "two"
        ("דָּ֫רָ֥שְׁתִּי",  "da·rásh·ti"),
    ])
    def test_silent(self, hebrew: str, expected: str) -> None:
        assert translit.hebrew_translit(hebrew, "brill_simple") == expected

    @pytest.mark.parametrize("hebrew,expected", [
        ("שְׁתַּ֧יִם",    "shᵉ·tá·yim"),
        ("וּשְׁתֵּ֤י",    "u·shᵉ·té"),
        ("וּשְׁתָּֽיִם",  "u·shᵉ·tá·yim"),   # pausal qamats
        ("יוּכְל֖וּ",     "yu·khᵉ·lú"),     # no dagesh: long-vowel rule still applies
    ])
    def test_vocal(self, hebrew: str, expected: str) -> None:
        assert translit.hebrew_translit(hebrew, "brill_simple") == expected
