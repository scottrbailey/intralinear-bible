"""
translit.py — Biblical language transliteration

Supports Hebrew/Aramaic and Greek for Old and New Testament texts.

Hebrew/Aramaic
--------------
Fully custom transliterator (HebrewTransliterator) driven by a scheme dict.
Handles dagesh lene/forte, matres lectionis, vocal/silent sheva, qamats
gadol vs. qatan, the Tetragrammaton, and syllable/stress marking.

Scheme dict keys:
  Hebrew char          — consonant without dagesh (spirant/default form)
  Hebrew char + DAGESH — consonant with dagesh (hard BGDKPT or forte doubling)
  Vowel point char     — vowel rendering
  'syllable_sep'       — character inserted between syllables (e.g. 'ꞏ', '·', '')
  'stress_marker'      — combining accent placed on the stressed vowel, or None
  'divine_name'        — substitution string for the Tetragrammaton

Built-in schemes: brill_simple, sbl_simple, sbl_academic, phonetic_dot.

Greek
-----
Consonant mapping delegated to the biblical_transliteration (bt) library.
When the Hebrew scheme defines syllable_sep and/or stress_marker, those same
characters are applied to the Greek output via add_greek_syllable_markers(),
which reads syllable boundaries and accent position from the original Greek
diacritics.  If the Hebrew scheme has no sep/stress (e.g. a raw bt scheme
name was passed), Greek output is returned as-is from bt.

Entry point: make_transliterator(hebrew_scheme, greek_scheme) → transliterate(text, lang, is_proper)
"""

import re
import unicodedata

import biblical_transliteration as bt
from typing import Optional


# ================== UNICODE CONSTANTS ==================

DAGESH     = '\u05BC'
SHIN_DOT   = '\u05C1'
SIN_DOT    = '\u05C2'
MAQAF      = '\u05BE'
SOF_PASUQ  = '\u05C3'
METEG      = '\u05BD'
PASEQ      = '\u05C0'  # vertical bar used as separator between words
NUN_HAFUKHA = '\u05C6'  # "inverted nun" bracket mark (e.g. around Num 10:34-36)

GUTTURALS  = {'\u05D0', '\u05D4', '\u05D7', '\u05E2', '\u05E8'}  # א ה ח ע ר
BEGADKEFAT = {'\u05D1', '\u05D2', '\u05D3', '\u05DB', '\u05E4', '\u05EA'}  # ב ג ד כ פ ת

SHEVA = '\u05B0'

# Full vowel signs: hataf vowels through qubuts (U+05B1–U+05BB) plus qamats
# qatan (U+05C7). Excludes sheva and every non-vowel point (dagesh, meteg,
# rafe, shin/sin dots, upper/lower dots).
FULL_VOWELS: frozenset[str] = frozenset(
    [chr(c) for c in range(0x05B1, 0x05BC)] + ['\u05C7']
)
# Any vowel sign, sheva included.
VOWELS: frozenset[str] = FULL_VOWELS | {SHEVA}

SHORT_VOWELS = {'\u05B7', '\u05B6', '\u05B4', '\u05BB'}  # patach, segol, hiriq, qibbuts
LONG_VOWELS  = {'\u05B5', '\u05B9', '\u05BA', '\u05B8'}   # tsere, holam, holam haser, qamats (gadol)

FINAL_FORMS = {
    '\u05DA': '\u05DB',  # Final Kaf  -> Kaf
    '\u05DD': '\u05DE',  # Final Mem  -> Mem
    '\u05DF': '\u05E0',  # Final Nun  -> Nun
    '\u05E3': '\u05E4',  # Final Pe   -> Pe
    '\u05E5': '\u05E6',  # Final Tsade -> Tsade
}


# ================== BASE SCHEME ==================

BASE = {
    # ---- Consonants (without dagesh = default/spirant form) ----
    '\u05D0': '\u2018',   # Aleph א
    '\u05D1': 'v',        # Bet ב spirant
    '\u05D1\u05BC': 'b',  # Bet ב hard
    '\u05D2': 'g',        # Gimel ג
    '\u05D3': 'd',        # Dalet ד
    '\u05D4': 'h',        # He ה
    '\u05D5': 'v',        # Vav ו
    '\u05D6': 'z',        # Zayin ז
    '\u05D7': 'ch',       # Chet ח
    '\u05D8': 't',        # Tet ט
    '\u05D9': 'y',        # Yod י
    '\u05DB': 'kh',       # Kaf כ spirant
    '\u05DB\u05BC': 'k',  # Kaf כ hard
    '\u05DC': 'l',        # Lamed ל
    '\u05DE': 'm',        # Mem מ
    '\u05E0': 'n',        # Nun נ
    '\u05E1': 's',        # Samekh ס
    '\u05E2': '\u2019',   # Ayin ע
    '\u05E4': 'f',        # Pe פ spirant
    '\u05E4\u05BC': 'p',  # Pe פ hard
    '\u05E6': 'tz',       # Tsade צ
    '\u05E7': 'q',        # Qof ק
    '\u05E8': 'r',        # Resh ר
    '\u05E9': 'sh',       # Shin ש (default, sin dot changes it)
    '\u05E9\u05C2': 's',  # Sin ש with sin dot
    '\u05EA': 't',        # Tav ת

    # ---- Vowels ----
    '\u05B0': '\u1D49',   # Sheva ə (superscript e)
    '\u05B1': 'e',        # Hataf Segol
    '\u05B2': 'a',        # Hataf Patach
    '\u05B3': 'o',        # Hataf Qamats
    '\u05B4': 'i',        # Hiriq
    '\u05B5': 'e',        # Tsere
    '\u05B6': 'e',        # Segol
    '\u05B7': 'a',        # Patach
    '\u05B8': 'a',        # Qamats gadol
    '\u05B9': 'o',        # Holam
    '\u05BA': 'o',        # Holam haser (for vav)
    '\u05BB': 'u',        # Qibbuts
    '\u05C7': 'o',        # Qamats qatan

    # ---- Scheme config ----
    'syllable_sep':  '',
    'stress_marker': None,
    'divine_name':   'Yehovah',
}


# ================== SCHEME DEFINITIONS ==================

SCHEMES = {
    'brill_simple': {
        **BASE,
        '\u05D0': '',         # Aleph dropped
        '\u05E2': '',         # Ayin dropped
        'stress_marker': '\u0301',
        'syllable_sep': '\u00B7',  # middle dot
        'divine_name': 'Yᵉ·hó·vah',
    },

    'sbl_simple': {
        **BASE,
        '\u05D0': '',         # Aleph dropped
        '\u05E2': '',         # Ayin dropped
        '\u05D7': 'ch',
        '\u05DB': 'k',
        '\u05DB\u05BC': 'k',
        '\u05E4': 'f',
        '\u05E4\u05BC': 'p',
        '\u05E6': 'ts',
        '\u05E5': 'ts',
        '\u05B0': 'e',        # Sheva -> plain e
        'drop_final_he': True,
    },

    'sbl_academic': {
        **BASE,
        '\u05D0': '\u02BE',   # Aleph ʾ
        '\u05D1': '\u1E87',   # Bet spirant ḇ — actually ḇ U+1E07... use v for now
        '\u05D1': 'v',        # Bet spirant (Brill compatible)
        '\u05D1\u05BC': 'b',
        '\u05D5': 'w',        # Vav -> w in academic
        '\u05D7': '\u1E25',   # Chet ḥ
        '\u05DB': 'k',
        '\u05DB\u05BC': 'k',
        '\u05E2': '\u02BF',   # Ayin ʿ
        '\u05E4': 'f',
        '\u05E4\u05BC': 'p',
        '\u05E6': '\u1E63',   # Tsade ṣ
        '\u05E5': '\u1E63',
        '\u05E9': '\u0161',   # Shin š
        '\u05B0': '\u0259',   # Sheva ə
        '\u05B1': '\u0115',   # Hataf Segol ĕ
        '\u05B2': '\u0103',   # Hataf Patach ă
        '\u05B3': '\u014F',   # Hataf Qamats ŏ
        '\u05B5': '\u0113',   # Tsere ē
        '\u05B8': '\u0101',   # Qamats ā
        '\u05B9': '\u014D',   # Holam ō
        '\u05BB': '\u00FB',   # Qibbuts û
        'syllable_sep': '\u00B7',
        'stress_marker': '\u0301',
        'divine_name': 'Ye·hó·vah',
    },

    'phonetic_dot': {
        **BASE,
        '\u05D0': '',         # Aleph dropped
        '\u05D4': 'h',        # He
        '\u05D7': 'ch',
        '\u05D8': 't',
        '\u05DB': 'kh',
        '\u05DB\u05BC': 'k',
        '\u05E2': '',         # Ayin dropped
        '\u05E4': 'f',
        '\u05E4\u05BC': 'p',
        '\u05E6': 'ts',
        '\u05E7': 'k',        # Qof -> k in phonetic
        '\u05B0': 'e',
        '\u05B4': 'i',
        '\u05B5': 'e',
        '\u05B7': 'a',
        '\u05B8': 'a',
        '\u05B9': 'o',
        '\u05BB': 'u',
        'syllable_sep': '\uA78F',  # sinological dot
        'stress_marker': '\u0301',   # combining acute on stressed vowel
        'divine_name':   'Adonai',
    },
}


# ================== HELPERS ==================

def is_hebrew(char: str) -> bool:
    return '\u05D0' <= char <= '\u05EA'

def is_combining(char: str) -> bool:
    # These are NOT combining marks despite being in the Hebrew block range
    if char in {PASEQ, SOF_PASUQ, MAQAF}:
        return False
    return '\u05B0' <= char <= '\u05C7' or '\u0591' <= char <= '\u05AF'

def get_marks(chars: list, i: int) -> list:
    """Collect combining marks following position i."""
    marks = []
    j = i + 1
    while j < len(chars) and is_combining(chars[j]):
        marks.append(chars[j])
        j += 1
    return marks

def prev_base_loc(chars: list, i: int) -> int:
    """Return index of nearest base character before i, skipping combining marks."""
    j = i - 1
    while j >= 0 and is_combining(chars[j]):
        j -= 1
    return j

def has_preceding_vowel_point(chars: list, i: int) -> bool:
    """Check if there's a full vowel point (not sheva) between the previous base char and i.
    Sheva is excluded because sheva nach closes a syllable and does not make dagesh forte.
    Only FULL_VOWELS count, so a shin/sin dot (or rafe, etc.) on the previous
    consonant does not turn a following dagesh lene into dagesh forte."""
    j = i - 1
    while j >= 0 and is_combining(chars[j]):
        if chars[j] in FULL_VOWELS:
            return True
        j -= 1
    return False


# ================== DIVINE NAME ==================

TETRA = ['\u05D9', '\u05D4', '\u05D5', '\u05D4']  # י ה ו ה

def find_tetragrammaton(chars: list) -> list:
    spans = []
    i = 0
    while i < len(chars):
        if chars[i] == TETRA[0]:
            positions = [i]
            ti = 1
            j = i + 1
            while j < len(chars) and ti < 4:
                if is_combining(chars[j]):
                    j += 1
                elif chars[j] == TETRA[ti]:
                    positions.append(j)
                    ti += 1
                    j += 1
                else:
                    break
            if ti == 4:
                end = positions[-1] + 1
                while end < len(chars) and is_combining(chars[end]):
                    end += 1
                spans.append((i, end))
                i = end
                continue
        i += 1
    return spans

def substitute_divine_name(text: str, substitute: str, sep: str = '') -> str:
    """Replace each Tetragrammaton in text with `substitute`. A prefix
    written onto it (לַיהוָה) is kept apart from the substitute by `sep`,
    the scheme's syllable separator, so it reads la·Yᵉ·hó·vah, not
    laYᵉ·hó·vah."""
    if not substitute:
        return text
    chars = list(text)
    spans = find_tetragrammaton(chars)
    if not spans:
        return text
    result = []
    last = 0
    for start, end in spans:
        result.append(text[last:start])
        k = start - 1
        while k >= 0 and is_combining(chars[k]):
            k -= 1
        if sep and k >= 0 and is_hebrew(chars[k]):
            result.append(sep)
        result.append(substitute)
        last = end
    result.append(text[last:])
    return ''.join(result)


# ================== MATER LECTIONIS ==================

def is_quiescent_aleph(chars: list, i: int) -> bool:
    """True if chars[i] is an aleph with no vowel of its own following a
    pointed consonant -- silent, closing the syllable before it (בְּרֵאשִׁית
    rēʾ·šît). The simple schemes drop it as a mater lectionis; sbl_academic
    writes it as ʾ, which must then close the syllable, not open the next."""
    if i <= 0 or i >= len(chars) or chars[i] != '\u05D0':
        return False
    prev_marks = []
    for j in range(i - 1, -1, -1):
        if is_hebrew(chars[j]):
            prev_marks.extend(chars[k] for k in range(j + 1, i) if is_combining(chars[k]))
            break
        elif is_combining(chars[j]):
            prev_marks.append(chars[j])
    aleph_marks = []
    k = i + 1
    while k < len(chars) and is_combining(chars[k]):
        aleph_marks.append(chars[k])
        k += 1
    # A following holam-vav or shureq is the aleph's own vowel (רָאוֹ rā·ʾō,
    # יָצְאוּ yā·ṣə·ʾû): the aleph is then a consonant, not quiescent.
    if k < len(chars) and chars[k] == '\u05D5':
        vav_marks = get_marks(chars, k)
        if ('\u05B9' in vav_marks or '\u05BA' in vav_marks
                or (DAGESH in vav_marks and not any(v in VOWELS for v in vav_marks))):
            return False
    return bool(prev_marks) and not any(v in VOWELS for v in aleph_marks)

def is_mater_lectionis(chars: list, i: int, scheme_name: str,
                       scheme: dict = None) -> bool:
    """Check if character at i is a mater lectionis (silent vowel letter)."""
    if i <= 0 or i >= len(chars):
        return False
    char = chars[i]

    # Collect preceding vowels
    prev_vowels = []
    for j in range(i - 1, -1, -1):
        if is_hebrew(chars[j]):
            for k in range(j + 1, i):
                if is_combining(chars[k]):
                    prev_vowels.append(chars[k])
            break
        elif is_combining(chars[j]):
            prev_vowels.append(chars[j])

    # Yod as mater lectionis
    if char == '\u05D9':
        is_word_initial = True
        for k in range(i - 1, -1, -1):
            if is_hebrew(chars[k]):
                is_word_initial = False
                break
            elif not is_combining(chars[k]):
                break
        if is_word_initial:
            return False
        # A yod with its own vowel or a dagesh is a consonant (אֲדֹנִיָּהוּ).
        yod_marks = get_marks(chars, i)
        if DAGESH in yod_marks or any(v in VOWELS for v in yod_marks):
            return False
        if '\u05B4' in prev_vowels:  # hiriq
            return True
        if '\u05B5' in prev_vowels:  # tsere
            return True
        if '\u05B6' in prev_vowels:  # segol
            return True

    # Aleph as mater (Simple/Phonetic only — SBL always emits ʾ)
    if char == '\u05D0' and scheme_name != 'sbl_academic':
        if is_quiescent_aleph(chars, i):
            return True

    # He as mater (silent final he — he with NO vowel point of its own)
    # We only drop final he if the scheme explicitly requests it via 'drop_final_he'
    # By default we preserve it (gives hinneh, leokhlah, laylah)
    # This avoids false positives like dropping consonantal -āh suffixes
    if char == '\u05D4':
        # Check if this is word-final
        is_final = True
        for k in range(i + 1, len(chars)):
            if is_hebrew(chars[k]):
                is_final = False
                break
            elif not is_combining(chars[k]):
                break

        if is_final:
            he_marks = []
            for k in range(i + 1, len(chars)):
                if is_combining(chars[k]):
                    he_marks.append(chars[k])
                else:
                    break

            # He with mappiq (dagesh) is always consonantal
            if DAGESH in he_marks:
                return False

            # He with its OWN vowel point is a consonantal suffix (-ah, -āh)
            he_vowels = [m for m in he_marks if m in VOWELS]
            if he_vowels:
                return False  # consonantal suffix, keep it

            # Final he with no vowel — preserve by default
            # Only drop if scheme explicitly sets 'drop_final_he': True
            if scheme and scheme.get('drop_final_he', False) and prev_vowels:
                return True  # silent mater lectionis — drop only if scheme opts in

    return False


# ================== VOCAL SHEVA ==================

_VERB_RE = re.compile(r'\bV-|(?:^|\s)H?V[a-zA-Z]')   # BSB V-Qal-..., macula Vqp3fs
# Verb forms whose stem vowel is a short o: Qal infinitive construct and
# imperative (qoṭl-), and the Hophal (hoq-). (`Imp\b`, not `Imperf`.)
_QATAN_VERB_RE = re.compile(
    r'\bV-(?:Qal-(?:Inf|Imp)\b|Hofal|Hophal)'
    r'|(?:^|\s)H?V(?:q[cv]|H)')


def is_gadol_verb(parsing: str) -> bool:
    """True if a token's parsing (BSB `V-Qal-Perf-3fs`, macula `Vqp3fs`, or
    several of either, space-separated) marks a verb whose qamats before a
    sheva is gadol, with the sheva vocal, as it is in nearly every verb form:
    Qal perfect (הָיְתָה ha·yᵉ·tāh), Niphal imperfect (יִכָּשְׁלוּ), Piel
    participle (מְשָׁרְתִים), Aramaic participles. WLC often omits the meteg
    that marks it. Not the Qal infinitive construct or imperative, nor the
    Hophal: their qamats is qatan (זָכְרָה zokh·rāh, הָקְטַל hoq·ṭal).
    Nouns can't be told apart by pointing either way (חָכְמָה chokh·māh)."""
    return (bool(parsing) and bool(_VERB_RE.search(parsing))
            and not _QATAN_VERB_RE.search(parsing))


# Perfect 1cs, 2ms and 1cp: stressed on the syllable before the ending
# (קָטַ֫לְתִּי qā·ṭál·tî, קָטַ֫לְנוּ qā·ṭál·nû). Weqatal 1cs/2ms shift it to the
# ending (וְקָטַלְתִּ֫י), so only 1cp is included there.
_PENULT_PERFECT_RE = re.compile(
    r'\bV-\w+-(?:Perf-(?:1cs|2ms|1cp)|ConjPerf-1cp)\b'   # BSB: V-Qal-Perf-1cs
    r'|(?:^|\s)H?V\w(?:p(?:1cs|2ms|1cp)|q1cp)',           # macula: Vqp1cs, Vqq1cp
    re.IGNORECASE)


# Wayyiqtol and jussive: the short imperfect, whose final vowel shortens when
# the stress moves forward (וַיָּ֫קָם way·yā·qom, יָ֫קֹם).
_SHORT_IMPERFECT_RE = re.compile(
    r'\bV-\w+-(?:ConsecImperf|(?:Conj)?Imperf\.Jus)\b'   # BSB
    r'|(?:^|\s)H?V\w[wj]')                                # macula: Vqw3ms, Vqj3fs


def is_short_imperfect(parsing: str) -> bool:
    """True if a token's parsing (BSB or macula, see is_gadol_verb) marks a
    wayyiqtol or jussive. Its unstressed final qamats is qatan (וַיָּ֫מָת
    way·yā·mot); a noun's is not (בָּ֖רָק bā·rāq)."""
    return bool(parsing) and bool(_SHORT_IMPERFECT_RE.search(parsing))


# Wayyiqtol that may pull its stress back: not 1cs (וָאֹמַר wā·ʾō·mar), and
# not with a pronominal suffix (וַיּוֹשִׁיעֵם), which keeps the stress.
_WAYYIQTOL_RE = re.compile(r'\bV-\w+-ConsecImperf-(?!1cs)'     # BSB
                           r'|(?:^|\s)H?V\ww(?!1cs)')           # macula: Vqw3ms
_SUFFIX_RE = re.compile(r'(?:^|\s)Sp|\|\s*[123][cmf][sp]')      # Sp3mp; | 3mp


# An unstressed final -āh: directional he (קֵ֫דְמָה, "eastward"), and the
# same old ending on a masculine noun or adverb (לַ֫יְלָה, הָ֫לְאָה). macula
# tags directional he Sd; BSB tags it "| 3fs" like a "her" suffix, told
# apart by the pointing: the suffix has a mappiq (סוּסָהּ) or a vowel after
# the he (סוּסֶיהָ), the directional he neither (see _bare_final_he). For the
# noun/adverb class (masculine, so -āh isn't the feminine ending) only
# words with a sheva after the stressed syllable are affected, which are
# the לַיְלָה family and הָלְאָה; עַתָּה (ʿat·tā́) has no sheva to change.
_DIRECTIONAL_MACULA_RE = re.compile(r'(?:^|\s)Sd\b')
# Not on a verb: there it's a real object suffix, or the paragogic he of an
# imperative (הִשָּׁ֤בְעָה לִּי), whose stress is only pulled back by nesigah.
_DIRECTIONAL_BSB_RE = re.compile(r'(?:^|\|)(?!\s*V-)[^|]*\|\s*3fs\s*$')
_MASC_OR_ADVERB_RE = re.compile(r'(?:^|[\s|])(?:N-ms|Adv|Ncms\w*|D)\s*$')


def _bare_final_he(chars: list) -> bool:
    """True if the text's last letter is a he with no vowel and no mappiq
    (accents allowed: a postpositive one can sit on it, קֵדְמָה֙)."""
    last = max((k for k, c in enumerate(chars) if is_hebrew(c)), default=None)
    if last is None or chars[last] != '\u05D4':
        return False
    marks = get_marks(chars, last)
    return DAGESH not in marks and not any(v in VOWELS for v in marks)


def has_unstressed_final_ah(parsing: str, chars: list) -> bool:
    """True if the text's last word ends in an unstressed -āh: a directional
    he (macula Sd; BSB "| 3fs" with a bare final he, see _bare_final_he), or
    a masculine noun or adverb ending in qamats + bare he (לַיְלָה)."""
    if not parsing:
        return False
    if _DIRECTIONAL_MACULA_RE.search(parsing):
        return True
    if not _bare_final_he(chars):
        return False
    if _DIRECTIONAL_BSB_RE.search(parsing):
        return True
    if not _MASC_OR_ADVERB_RE.search(parsing):
        return False
    letters = [k for k, c in enumerate(chars) if is_hebrew(c)]
    return len(letters) >= 2 and '\u05B8' in get_marks(chars, letters[-2])  # qamats


# Conjunctive accents: the ones that can carry a stress pulled back by
# nesigah (see nesigah_positions).
CONJUNCTIVE_ACCENTS = frozenset({
    0x05A3,  # munach
    0x05A4,  # mahpakh
    0x05A5,  # merkha
    0x05A6,  # merkha kefula
    0x05A7,  # darga
    0x05A8,  # qadma
    0x05AA,  # yerah ben yomo (galgal)
})


def is_retracting_wayyiqtol(parsing: str) -> bool:
    """True if a token's parsing marks a wayyiqtol (not 1cs, no pronominal
    suffix) that pulls its stress back onto an open penult when the last
    syllable is closed: וַיִּ֫בֶן way·yí·ven, וַיָּ֫קָם way·yā́·qom. Used only
    where the accent doesn't say (a positional accent alone)."""
    return (bool(parsing) and bool(_WAYYIQTOL_RE.search(parsing))
            and not _SUFFIX_RE.search(parsing))


def is_penult_perfect(parsing: str) -> bool:
    """True if a token's parsing (BSB or macula, see is_gadol_verb) marks a
    perfect stressed before its ending: 1cs and 2ms (not weqatal), and 1cp.
    Used only where the accent doesn't say, i.e. a positional accent alone
    (בָ֭כִיתִי ba·khí·ti)."""
    return bool(parsing) and bool(_PENULT_PERFECT_RE.search(parsing))


_HOPHAL_RE = re.compile(r'\bV-Ho(?:f|ph)al\b|(?:^|\s)H?VH')   # BSB V-Hofal-..., macula VHp3ms
_HOPHAL_PREFIXES = set('\u05D4\u05D9\u05EA\u05D0\u05E0\u05DE')  # ה י ת א נ מ


def is_hophal(parsing: str) -> bool:
    """True if a token's parsing (BSB `V-Hofal-Perf-3ms`, macula `VHp3ms`)
    marks a Hophal, whose prefix qamats is always qatan (הָקְטַל hoq·ṭal,
    הָֽחָרְבַת ho·chor·vat), meteg or not."""
    return bool(parsing) and bool(_HOPHAL_RE.search(parsing))


def _hophal_prefix(chars: list) -> int | None:
    """The Hophal prefix letter: the word's first letter with a full vowel,
    if that vowel is qamats on ה י ת א נ or מ (a sheva prefix such as וְ is
    skipped). A shureq first means a hollow-verb Hophal (יוּמָת yû·māt),
    whose qamats is gadol."""
    for k, ch in enumerate(chars):
        if not is_hebrew(ch):
            continue
        marks = get_marks(chars, k)
        if ch == '\u05D5' and DAGESH in marks and k > 0:
            return None  # shureq
        if any(v in FULL_VOWELS for v in marks):
            return k if ch in _HOPHAL_PREFIXES and '\u05B8' in marks else None
    return None


def _is_shtayim(chars: list, i: int, tav: int) -> bool:
    """True for the shin-tav of שְׁתַּיִם/שְׁתֵּי(ם) "two": shin at i, then
    a tav (at `tav`) with patach, tsere or (pausal) qamats and a yod after
    it. Not בֹּשְׁתִּי or דָּרַשְׁתִּי, roots ending in shin before -ti."""
    if chars[i] != '\u05E9' or chars[tav] != '\u05EA':
        return False
    if not ({'\u05B7', '\u05B8', '\u05B5'} & set(get_marks(chars, tav))):
        return False
    nxt = next((k for k in range(tav + 1, len(chars)) if is_hebrew(chars[k])), None)
    return nxt is not None and chars[nxt] == '\u05D9'


def is_vocal_sheva(chars: list, i: int, gadol_verb: bool = False,
                   stress_at: frozenset[int] | set[int] = frozenset()) -> bool:
    """Determine if sheva at position i is vocal (na) or silent (nach).
    stress_at: consonants carrying the word's main stress (stress_positions);
    a sheva after a stressed long vowel is silent."""
    # Word-final sheva is always silent
    is_final = True
    for k in range(i + 1, len(chars)):
        if is_hebrew(chars[k]):
            is_final = False
            break
        elif chars[k] == '/':
            continue
        elif not is_combining(chars[k]):
            break
    if is_final:
        return False

    # Word-initial sheva is vocal
    is_word_initial = True
    for k in range(i - 1, -1, -1):
        if is_hebrew(chars[k]):
            is_word_initial = False
            break
        elif chars[k] == MAQAF:
            break
        elif not is_combining(chars[k]):
            break
    if is_word_initial:
        return True

    # Dagesh in a BGDKPT letter after the sheva can only be lene (forte
    # needs a full vowel before it), and lene follows a closed syllable:
    # the sheva is silent whatever the vowel before it (סוּמְפּוֹנְיָה
    # sum·po·nᵉ·yah). The pointing settles it, so it comes before the
    # vowel rules below. שְׁתַּיִם/שְׁתֵּי is the famous exception, vocal
    # with a hard tav, prefixed or not (וּשְׁתֵּי u·shᵉ·te).
    after = next((k for k in range(i + 1, len(chars)) if not is_combining(chars[k])), None)
    if (after is not None and chars[after] in BEGADKEFAT and DAGESH in get_marks(chars, after)
            and not _is_shtayim(chars, i, after)):
        return False

    # Collect previous consonant's vowels
    prev_vowels = []
    prev_k = None
    for k in range(i - 1, -1, -1):
        if is_hebrew(chars[k]):
            if is_quiescent_aleph(chars, k):
                continue  # silent: the vowel before it decides (וַיֹּאמְרוּ yō·mᵉ·rû)
            prev_k = k
            end = i
            for m in range(k + 1, i):
                if is_hebrew(chars[m]):
                    end = m
                    break
            for m in range(k + 1, end):
                if is_combining(chars[m]) and chars[m] != DAGESH:
                    prev_vowels.append(chars[m])
            break

    # A shureq (vav + dagesh, no vowel point) is a long vowel, though its
    # only mark is the dagesh skipped above: the conjunction וּ before a
    # sheva (וּבְדֶרֶךְ u·vᵉ·de·rekh) or a shureq mid-word.
    shureq = (prev_k is not None and chars[prev_k] == '\u05D5'
              and DAGESH in get_marks(chars, prev_k)
              and not any(v in VOWELS for v in prev_vowels))

    # Consecutive sheva: second is vocal
    if '\u05B0' in prev_vowels:
        return True

    # Sheva before identical consonant is vocal
    next_consonant = None
    for k in range(i + 1, len(chars)):
        if is_hebrew(chars[k]):
            next_consonant = chars[k]
            break
        elif not is_combining(chars[k]):
            break
    # Current base char: i is the consonant carrying the sheva
    base = chars[i] if is_hebrew(chars[i]) else None
    if next_consonant and base and next_consonant == base:
        return True

    # Qamats before a sheva: Tiberian pointing puts a meteg (or the accent)
    # on a qamats gadol in an open syllable (אָֽכְלָה ā·khᵉ·lāh); without one
    # the qamats is qatan, a short vowel in a closed syllable, and the sheva
    # is silent (חָכְמָה chokh·māh). A positional accent says nothing about
    # its syllable, so it doesn't count. Most verb forms are the exception:
    # gadol with a vocal sheva, meteg or not (see is_gadol_verb).
    qamats_unmarked = (not gadol_verb and '\u05B8' in prev_vowels
                       and METEG not in prev_vowels
                       and not any(ord(v) in CANTILLATION and ord(v) not in POSITIONAL_ACCENTS
                                   for v in prev_vowels))
    if qamats_unmarked or any(v in SHORT_VOWELS for v in prev_vowels):
        # Exception: sheva after dagesh forte is always vocal
        current_marks = get_marks(chars, i)
        if DAGESH in current_marks and has_preceding_vowel_point(chars, i):
            return True
        return False
    if shureq or any(v in LONG_VOWELS for v in prev_vowels):
        # A long vowel leaves its syllable open and the sheva vocal
        # (הָיְתָה hā·yᵉ·tāh) -- unless it is the stressed vowel, which
        # closes its syllable: לָ֑יְלָה láy·lah. A sheva on a doubled
        # consonant stays vocal either way.
        if prev_k is not None and prev_k in stress_at:
            current_marks = get_marks(chars, i)
            return DAGESH in current_marks and has_preceding_vowel_point(chars, i)
        return True

    return False


# ================== QAMATS QATAN ==================

def is_qamats_qatan(chars: list, i: int, gadol_verb: bool = False,
                    stress_at: frozenset[int] | set[int] = frozenset(),
                    short_imperfect: bool = False) -> bool:
    """Determine if qamats at i is qamats qatan (o) rather than gadol (a).
    gadol_verb: the word is a verb form with qamats gadol (see is_gadol_verb).
    short_imperfect: the word is a wayyiqtol or jussive (is_short_imperfect).
    stress_at: consonants carrying the word's main stress; a stressed qamats
    is gadol (לָ֑יְלָה láy·lah), except before a hateph qamats (אָהֳלֵי)."""
    SHEWA       = '\u05B0'
    HATAF_QAMATS = '\u05B3'

    next_consonant_idx = None
    next_marks = []
    for k in range(i + 1, len(chars)):
        ch = chars[k]
        if ch in ' \t\n':
            break
        if ch == MAQAF:
            return True
        if is_hebrew(ch):
            next_consonant_idx = k
            for m in range(k + 1, len(chars)):
                if chars[m] == MAQAF:
                    # Qamats in a closed syllable before maqaf is qatan
                    # (כָּל־ kol); a silent final ה or א leaves it open and
                    # gadol (מָה־ mah, אַתָּה־ attah).
                    if ch in ('\u05D4', '\u05D0') and not any(
                            mk in VOWELS or mk == DAGESH for mk in next_marks):
                        return False
                    return True
                if is_combining(chars[m]):
                    next_marks.append(chars[m])
                else:
                    break
            break
        if not is_combining(ch):
            break

    if next_consonant_idx is None:
        return False
    if HATAF_QAMATS in next_marks:
        return True
    if i in stress_at:
        return False

    has_shewa      = SHEWA in next_marks
    has_full_vowel = any(v in next_marks for v in FULL_VOWELS)

    if has_shewa and not has_full_vowel:
        # If the shewa is vocal the current syllable is open → qamats must be gadol.
        if is_vocal_sheva(chars, next_consonant_idx, gadol_verb, stress_at):
            return False
        # Silent sheva closes the qamats's syllable -> qatan, unless the sheva
        # sits on the word's last letter (לָךְ lakh, where the qamats is the
        # word's stressed vowel). Another letter after it, whatever vowel it
        # carries (קָדְשׁוֹ qod·sho, a suffix split off as in קָדְשׁ), means
        # the syllable is a closed, unstressed one.
        for k in range(next_consonant_idx + 1, len(chars)):
            ch = chars[k]
            if ch in (' ', '\t', '\n', MAQAF):
                break
            if is_hebrew(ch) or ch in FULL_VOWELS:
                return True
        return False

    if not has_shewa and not has_full_vowel:
        is_next_final = True
        for k in range(next_consonant_idx + 1, len(chars)):
            if is_hebrew(chars[k]):
                is_next_final = False
                break
            if not is_combining(chars[k]):
                break
        if not is_next_final:
            return False
        if chars[next_consonant_idx] == '\u05D4':
            return False  # mater, or the -āh suffix with mappiq
        if chars[next_consonant_idx] in ('\u05D0', '\u05D9', '\u05D5'):
            return False  # silent aleph, or a diphthong (-āy, -āw): open/long
        # A stressed syllable cannot be qamats qatan
        current_marks = get_marks(chars, i)
        if has_cantillation(current_marks) or METEG in current_marks:
            return False
        # A wayyiqtol or jussive with the stress pulled back: its closed,
        # unstressed final syllable is qatan (וַיָּ֕מָת way·yā́·mot). A noun
        # with the stress pulled back keeps its long vowel (בָּ֖רָק).
        word_start = i
        while word_start > 0 and (is_hebrew(chars[word_start - 1])
                                  or is_combining(chars[word_start - 1])):
            word_start -= 1
        if short_imperfect and i not in stress_at and any(
                word_start <= p < next_consonant_idx for p in stress_at):
            return True
        consonants_before = 0
        for k in range(i - 1, -1, -1):
            if is_hebrew(chars[k]):
                consonants_before += 1
            elif not is_combining(chars[k]):
                break
        return consonants_before == 0

    return False


# ================== CANTILLATION ==================

# Primary stress cantillation marks (te'amim) — disjunctive accents
CANTILLATION = set(range(0x0591, 0x05AF + 1))

# Accents written on a fixed letter whatever syllable is stressed: the
# word's last letter (postpositive) or first letter (prepositive).
POSITIONAL_ACCENTS = frozenset({
    0x0592,  # segolta (post)
    0x0599,  # pashta (post)
    0x05A9,  # telisha qetana (post)
    0x05AE,  # zarqa (post)
    0x05A0,  # telisha gedola (pre)
    0x059A,  # yetiv (pre)
    0x05AD,  # dehi (pre)
    0x059D,  # geresh muqdam (pre)
})
FURTIVE_LETTERS = {'\u05D7', '\u05E2', '\u05D4'}  # ח ע ה(+mappiq)


def _base_of(chars: list, k: int, start: int) -> int:
    """Index of the consonant that the mark at k belongs to."""
    while k > start and is_combining(chars[k]):
        k -= 1
    return k


def _last_nucleus(chars: list, start: int, end: int) -> int | None:
    """Consonant carrying the word's last full vowel (a holam-vav or shureq
    vav counts as its own), skipping a word-final furtive patach."""
    last_letter = max((k for k in range(start, end) if is_hebrew(chars[k])), default=None)
    for k in range(end - 1, start - 1, -1):
        if not is_hebrew(chars[k]):
            continue
        marks = get_marks(chars, k)
        if (k == last_letter and chars[k] in FURTIVE_LETTERS
                and '\u05B7' in marks):
            continue
        if any(v in FULL_VOWELS for v in marks):
            return k
        if chars[k] == '\u05D5' and DAGESH in marks and k != start:
            return k  # shureq
    return None


def _nuclei(chars: list, start: int, end: int) -> list[int]:
    """Consonants carrying the word's full vowels, in order (a holam-vav or
    shureq vav counts as its own), less a word-final furtive patach."""
    last_letter = max((k for k in range(start, end) if is_hebrew(chars[k])), default=None)
    found = []
    for k in range(start, end):
        if not is_hebrew(chars[k]):
            continue
        marks = get_marks(chars, k)
        if (k == last_letter and chars[k] in FURTIVE_LETTERS
                and '\u05B7' in marks):
            continue
        if any(v in FULL_VOWELS for v in marks):
            found.append(k)
        elif chars[k] == '\u05D5' and DAGESH in marks and k != start:
            found.append(k)  # shureq
    return found


_SEGOLATE_FIRST = {'\u05B6', '\u05B5', '\u05B9', '\u05B7'}  # segol tsere holam patach
_GUTTURALS = {'\u05D0', '\u05D4', '\u05D7', '\u05E2'}


def _segolate_penult(chars: list, start: int, end: int, last: int) -> int | None:
    """If the word ends in a segolate (מֶלֶךְ, סֵפֶר, קֹדֶשׁ, נַעַר, זֶרַע,
    וַיֹּאמֶר, בַּיִת, and the dual -ַיִם), return the consonant of its stressed next-to-last syllable.

    `last` carries the final vowel. The shape: that vowel is segol (or
    patach beside a guttural), the final syllable is closed by one real
    consonant (not a mater ה/ו/י/א), `last` has no dagesh, and the letter
    before it carries segol, tsere, holam or patach. Qamats + segol is left
    out: it is as often final-stressed (בָּבֶל) as not (אָרֶץ)."""
    letters = [k for k in range(start, end) if is_hebrew(chars[k])]
    if last not in letters:
        return None
    idx = letters.index(last)
    closer = letters[idx + 1:]
    if idx < 1 or len(closer) != 1 or chars[closer[0]] in {'\u05D4', '\u05D5', '\u05D9', '\u05D0'}:
        return None
    if any(m in FULL_VOWELS for m in get_marks(chars, closer[0])):
        return None
    last_marks = get_marks(chars, last)
    if DAGESH in last_marks:
        return None
    prev = letters[idx - 1]
    if is_quiescent_aleph(chars, prev) and idx >= 2:
        prev = letters[idx - 2]  # silent aleph in between (וַיֹּאמֶר)
    v_prev = [m for m in get_marks(chars, prev) if m in FULL_VOWELS]
    v_final = [m for m in last_marks if m in FULL_VOWELS]
    if not v_prev or not v_final or v_prev[-1] not in _SEGOLATE_FIRST:
        return None
    if v_final[-1] == '\u05B6':
        return prev
    if v_final[-1] == '\u05B7' and (chars[last] in _GUTTURALS or chars[closer[0]] in _GUTTURALS):
        return prev
    if v_final[-1] == '\u05B4' and chars[last] == '\u05D9' and v_prev[-1] == '\u05B7':
        return prev  # patach + yod-hiriq: בַּיִת, אַיִל, the dual -ַיִם (מִצְרַיִם)
    return None


def _retracted_penult(chars: list, start: int, end: int, nuclei: list[int]) -> int | None:
    """The penult of a short imperfect whose stress moves forward: the last
    syllable closed by a real consonant, the one before it open and right
    next to it (nothing between them but a silent aleph or vowel-letter
    yod, no doubling).
    וַיִּבֶן way·yí·ven, וַיָּקָם way·yā́·qom, וַיִּלָּחֶם; not וַיִּשְׁבֹּת
    (closed penult), וַיָּבֹא or וַיֹּאמְרוּ (open last syllable), or
    וַיִּקָּבֵר (a last-syllable tsere: retraction would have made it segol)."""
    if len(nuclei) < 2:
        return None
    pen, ult = nuclei[-2], nuclei[-1]
    if any('\u05B1' <= m <= '\u05B3' for m in get_marks(chars, pen)):
        return None  # a hateph takes no stress (וַיַּעֲמֹד)
    closer = [k for k in range(ult + 1, end) if is_hebrew(chars[k])]
    if not closer or any(chars[k] in '\u05D0\u05D4\u05D5\u05D9' for k in closer):
        return None  # open last syllable (or a vowel letter ends it)
    between = [k for k in range(pen + 1, ult) if is_hebrew(chars[k])]
    if any(not (is_quiescent_aleph(chars, k)
                or (chars[k] == '\u05D9' and not get_marks(chars, k)))  # וַיִּיצֶר
           for k in between):
        return None
    if DAGESH in get_marks(chars, ult):
        return None  # doubling closes the penult
    if '\u05B5' in get_marks(chars, ult):
        return None  # a tsere would have shortened to segol (וַיִּקָּבֵר, וַיְמָאֵן)
    return pen


def _glued(chars: list, start: int, end: int) -> bool:
    """True if the Hebrew run chars[start:end] is joined to Latin text: the
    substituted divine name right after it, or after one separator
    character (לַ + · + Yᵉ·hó·vah), or right before it."""
    if start > 0 and chars[start - 1].isalpha():
        return True
    after = chars[end:end + 2]
    if after and after[0].isalpha():
        return True
    return (len(after) == 2 and after[1].isalpha() and not is_hebrew(after[1])
            and not after[0].isspace() and after[0] != MAQAF)


def _default_stress(chars: list, start: int, end: int, last_word: bool,
                    penult_perfect: bool, retracting: bool) -> int | None:
    """Where the stress falls when no accent says: the last syllable, or the
    one before it in a segolate, a perfect 1cs/2ms/1cp (penult_perfect) or a
    wayyiqtol that pulls its stress back (retracting); the last two only for
    the text's last word, the one the parsing describes."""
    nucleus = _last_nucleus(chars, start, end)
    nuclei = _nuclei(chars, start, end)
    retracted = (_retracted_penult(chars, start, end, nuclei)
                 if retracting and last_word else None)
    if penult_perfect and last_word and len(nuclei) >= 2:
        return nuclei[-2]
    if retracted is not None:
        return retracted
    if nucleus is not None:
        segolate = _segolate_penult(chars, start, end, nucleus)
        return segolate if segolate is not None else nucleus
    return None


def stress_positions(chars: list, penult_perfect: bool = False,
                     retracting: bool = False) -> set[int]:
    """Indices of consonants carrying primary stress, word by word:
      1. the last ordinary (non-positional) accent marks its own syllable;
         an earlier one is secondary (מ֣וֹעֲדִ֔ים mo·a·dím, ole-veyored);
      2. else a positional accent written twice: the first copy marks it;
      3. else a positional accent alone: the last syllable (the default),
         or the one before it in a segolate (see _segolate_penult) or, for
         the last word, in a perfect such as קָטַלְתִּי (penult_perfect, see
         is_penult_perfect) or a wayyiqtol that pulls its stress back
         (retracting, see is_retracting_wayyiqtol and _retracted_penult);
      4. else silluq -- U+05BD, the same character as meteg, as the sole
         accent of a verse-final word: the last U+05BD of a word with no
         accent that doesn't end in a maqaf. Any other U+05BD is meteg
         (secondary stress) and marks nothing;
      5. else, a word with no accent at all (a dictionary headword: no word
         in WLC lacks both accent and maqaf) gets the same default as 3, so
         a one-syllable headword's qamats is gadol (אָב av, not ov). A word
         ending in maqaf stays unstressed (כָּל־ kol).
    A prefix joined to the substituted divine name (וּבַ + Yᵉ·hó·vah) takes
    no stress at all: any accent or meteg on it belongs to the name.
    """
    positions: set[int] = set()
    start = 0
    n = len(chars)
    while start < n:
        end = start
        while end < n and (is_hebrew(chars[end]) or is_combining(chars[end])):
            end += 1
        if end > start and _glued(chars, start, end):
            pass  # a prefix on the substituted divine name: its accents belong to the name
        elif end > start:
            last_word = not any(is_hebrew(c) for c in chars[end:])
            accents = [k for k in range(start, end) if ord(chars[k]) in CANTILLATION]
            ordinary = [k for k in accents if ord(chars[k]) not in POSITIONAL_ACCENTS]
            positional = [k for k in accents if ord(chars[k]) in POSITIONAL_ACCENTS]
            if ordinary:
                positions.add(_base_of(chars, ordinary[-1], start))
            elif positional:
                counts = {}
                for k in positional:
                    counts.setdefault(chars[k], []).append(k)
                doubled = [ks for ks in counts.values() if len(ks) > 1]
                if doubled:
                    positions.add(_base_of(chars, doubled[0][0], start))
                else:
                    k = _default_stress(chars, start, end, last_word,
                                        penult_perfect, retracting)
                    if k is not None:
                        positions.add(k)
            elif not (end < n and chars[end] == MAQAF):
                last_meteg = next((k for k in range(end - 1, start - 1, -1)
                                   if chars[k] == METEG), None)
                if last_meteg is not None:
                    positions.add(_base_of(chars, last_meteg, start))
                else:
                    k = _default_stress(chars, start, end, last_word,
                                        penult_perfect, retracting)
                    if k is not None:
                        positions.add(k)
        start = end + 1
    return positions


def nesigah_positions(chars: list, stress_at: frozenset[int] | set[int],
                      unstressed_ah: bool = False) -> set[int]:
    """Stressed consonants whose stress was pulled back by nesigah: the
    word's stressing accent is conjunctive and sits before the syllable its
    stress would normally fall on (_default_stress; for an unstressed final
    -āh on the last word, see has_unstressed_final_ah, the syllable before). Nesigah is rhythm, not
    syllable structure: the syllable stays open, so a sheva after it stays
    vocal (וְהָ֥יְתָה vᵉ·hā́·yᵉ·tāh, not háy·tah). A pausal or disjunctive
    stress (לָ֑יְלָה láy·lah) is the word's own and is not included."""
    out: set[int] = set()
    n = len(chars)
    start = 0
    while start < n:
        end = start
        while end < n and (is_hebrew(chars[end]) or is_combining(chars[end])):
            end += 1
        if end > start:
            ordinary = [k for k in range(start, end) if ord(chars[k]) in CANTILLATION
                        and ord(chars[k]) not in POSITIONAL_ACCENTS]
            if ordinary and ord(chars[ordinary[-1]]) in CONJUNCTIVE_ACCENTS:
                k = _base_of(chars, ordinary[-1], start)
                last_word = not any(is_hebrew(c) for c in chars[end:])
                nuclei = _nuclei(chars, start, end)
                if unstressed_ah and last_word and len(nuclei) >= 2:
                    normal = nuclei[-2]
                else:
                    normal = _default_stress(chars, start, end, False, False, False)
                if k in stress_at and normal is not None and k < normal:
                    out.add(k)
        start = end + 1
    return out


def has_cantillation(marks: list) -> bool:
    """Check if any mark is a cantillation (te'am) mark indicating primary stress."""
    return any(ord(m) in CANTILLATION for m in marks)


# ================== MAIN TRANSLITERATOR ==================

def hebrew_translit(text: str, scheme_name: str = 'brill_simple',
                     scheme_overrides: dict | None = None,
                     parsing: str = '') -> str:
    """
    Transliterate Hebrew text using the specified scheme.
    parsing: the token's grammar tag(s), BSB (V-Qal-Perf-3fs) or macula
    (Vqp3fs), for what pointing alone can't tell: qamats in verb forms
    (is_gadol_verb) and the stress of some perfects (is_penult_perfect).
    """
    gadol_verb = is_gadol_verb(parsing)
    scheme      = {**SCHEMES.get(scheme_name, SCHEMES['brill_simple']), **(scheme_overrides or {})}
    divine      = scheme.get('divine_name', 'Yehovah')
    syl_sep     = scheme.get('syllable_sep', '')
    stress_mark = scheme.get('stress_marker', None)

    text = substitute_divine_name(
        unicodedata.normalize('NFC', text), divine, syl_sep or ''
    )

    chars  = list(text)
    # Each unit: (text, has_vowel, has_stress, is_word_break, closes_syllable)
    # closes_syllable only matters for vowel-less units: True means this bare
    # consonant (silent sheva, or the first half of a dagesh-forte pair)
    # closes the syllable already in progress. False means it's a bare
    # consonant whose vowel hasn't been written yet (about to arrive via a
    # mater lectionis letter, or the second half of a dagesh-forte pair) —
    # it opens the next syllable instead.
    units  = []
    i      = 0
    tlen   = len(chars)
    short_imperfect = is_short_imperfect(parsing)
    stress_at = stress_positions(chars, is_penult_perfect(parsing),
                                 is_retracting_wayyiqtol(parsing))
    hophal_prefix = _hophal_prefix(chars) if is_hophal(parsing) else None
    # A sheva after a vowel stressed only by nesigah stays vocal.
    own_stress = stress_at - nesigah_positions(chars, stress_at,
                                               has_unstressed_final_ah(parsing, chars))

    def push_unit(text, has_vowel=False, has_stress=False, is_word_break=False,
                  closes_syllable=False):
        units.append((text, has_vowel, has_stress, is_word_break, closes_syllable))

    while i < tlen:
        char = chars[i]

        # ---- Pass through non-Hebrew ----
        if not is_hebrew(char):
            if not is_combining(char):
                if char == SOF_PASUQ:
                    pass  # drop sof pasuq
                elif char == PASEQ:
                    push_unit(' ', is_word_break=True)  # paseq = word boundary
                elif char == MAQAF:
                    # Trailing maqaf (BSB keeps it on the token, e.g. עַל־) is
                    # dropped: it binds the word to the *next* Hebrew word, which
                    # in English word order often isn't beside it, so a dangling
                    # '-' is just noise. Internal maqaf (compound names in
                    # lemma headwords, e.g. בֵּית־אֵל) becomes a '-' word break,
                    # so each side is syllabified on its own (bet-el, not be·t-el).
                    # Latin counts too: the substituted divine name (אֶת־יְהוָה et-Yᵉ·hó·vah).
                    if any(is_hebrew(c) or c.isalpha() for c in chars[i + 1:]):
                        push_unit('-', is_word_break=True)
                elif char == ' ':
                    push_unit(' ', is_word_break=True)
                else:
                    push_unit(char)
            i += 1
            continue

        # ---- Skip mater lectionis ----
        if is_mater_lectionis(chars, i, scheme_name, scheme):
            i += 1
            while i < tlen and is_combining(chars[i]):
                i += 1
            continue

        # ---- Skip paragraph markers (pe/samekh after sof pasuq) ----
        # Pe (פ) or Samekh (ס) with no vowel points and no geresh = paragraph marker.
        # Geresh (׳ U+05F3) or gershayim (״ U+05F4) indicate numeric usage.
        # Qualifies either standalone (the whole text passed in is just this
        # one marker) or positionally (it directly follows a sof pasuq, even
        # when that sof pasuq is glued onto the end of a real word's string,
        # e.g. source_text אֲבָרֲכֵֽם׃פ — that trailing פ is a
        # section marker, not part of the word, regardless of what else the
        # string contains).
        if char in {'\u05E4', '\u05E1'}:
            marks_ahead = get_marks(chars, i)
            has_vowel  = any(m in VOWELS for m in marks_ahead)
            j = i + 1 + len(marks_ahead)
            has_geresh = j < tlen and chars[j] in {'\u05F3', '\u05F4'}
            # Skip back over any inverted-nun bracket mark(s) too — they can
            # sit between the sof pasuq and the paragraph marker (e.g. around
            # Num 10:34-36's bracketed verses) without breaking the adjacency.
            back = i - 1
            while back >= 0 and chars[back] == NUN_HAFUKHA:
                back -= 1
            is_after_sof_pasuq = back >= 0 and chars[back] == SOF_PASUQ
            is_standalone = not any(
                is_hebrew(chars[k]) for k in range(tlen) if k != i
            )
            if not has_vowel and not has_geresh and (is_standalone or is_after_sof_pasuq):
                i += 1
                continue

        # Collect combining marks for this consonant
        marks      = get_marks(chars, i)
        has_dagesh   = DAGESH in marks
        has_sin_dot  = SIN_DOT in marks
        stressed     = i in stress_at  # see stress_positions()

        # ---- Resolve consonant ----
        base_char = FINAL_FORMS.get(char, char)

        # Vav as vowel letter
        if base_char == '\u05D5':
            if '\u05B9' in marks or '\u05BA' in marks:
                push_unit(scheme.get('\u05B9', 'o'), has_vowel=True, has_stress=stressed)
                i += 1 + len(marks)
                continue
            elif has_dagesh and not any(
                v in marks for v in ['\u05B4','\u05B5','\u05B6','\u05B7','\u05B8']
            ):
                push_unit(scheme.get('\u05BB', 'u'), has_vowel=True, has_stress=stressed)
                i += 1 + len(marks)
                continue

        # Shin/Sin
        if base_char == '\u05E9':
            key = '\u05E9\u05C2' if has_sin_dot else '\u05E9'
            consonant = scheme.get(key, 'sh')
        elif base_char in BEGADKEFAT:
            key = base_char + DAGESH if has_dagesh else base_char
            consonant = scheme.get(key, scheme.get(base_char, '?'))
        else:
            consonant = scheme.get(base_char, '?')

        # Dagesh forte handling (non-guttural letters)
        # For BGDKPT: dagesh after vowel = forte, else lene (just hard form)
        # For non-BGDKPT: dagesh is always forte
        # With syllable separator: split the consonant across the boundary
        #   push a vowel-less unit to close the previous syllable,
        #   then the consonant+vowel unit opens the next — gives hash·sha not ha·shsha
        # Without syllable separator: double the consonant (only single chars)
        is_forte = (has_dagesh and base_char not in GUTTURALS and
                    (base_char not in BEGADKEFAT or
                     has_preceding_vowel_point(chars, i)))
        if is_forte and syl_sep:
            # Emit closing consonant now, then fall through to emit opening consonant+vowel
            push_unit(consonant, has_vowel=False, has_stress=False, closes_syllable=True)
            # don't double — the same consonant will be emitted again below with its vowels
        elif is_forte and len(consonant) == 1:
            consonant = consonant + consonant

        # ---- Process vowels ----
        vowels = []
        silent_sheva = False
        for mark in marks:
            if mark in VOWELS:
                if mark == SHEVA:
                    if is_vocal_sheva(chars, i, gadol_verb, own_stress):
                        vowels.append(scheme.get('\u05B0', ''))
                    else:
                        silent_sheva = True
                elif mark == '\u05B8':  # qamats
                    if i == hophal_prefix or is_qamats_qatan(chars, i, gadol_verb, stress_at,
                                                             short_imperfect):
                        vowels.append(scheme.get('\u05C7', 'o'))
                    else:
                        vowels.append(scheme.get('\u05B8', 'a'))
                else:
                    v = scheme.get(mark, '')
                    if v:
                        vowels.append(v)

        # SBL academic: hiriq+yod -> î, tsere+yod -> ê
        if scheme_name == 'sbl_academic' and vowels:
            j = i + 1 + len(marks)
            if j < tlen and chars[j] == '\u05D9' and is_mater_lectionis(chars, j, scheme_name, scheme):
                _LONG = {'i': '\u00EE', 'e': '\u00EA'}
                last = vowels[-1]
                if last in _LONG:
                    vowels[-1] = _LONG[last]

        # Furtive patach
        FURTIVE_GUTTURALS = {'\u05D7', '\u05E2'}
        if base_char in FURTIVE_GUTTURALS and '\u05B7' in marks:
            is_word_final = True
            for k in range(i + 1, tlen):
                if is_hebrew(chars[k]):
                    is_word_final = False
                    break
                elif not is_combining(chars[k]):
                    break
            if is_word_final:
                push_unit('a' + consonant, has_vowel=True, has_stress=stressed)
                i += 1 + len(marks)
                continue

        has_v = bool(vowels)
        unit_text = consonant + ''.join(vowels)
        push_unit(unit_text, has_vowel=has_v, has_stress=stressed,
                  closes_syllable=silent_sheva or is_quiescent_aleph(chars, i))
        i += 1 + len(marks)

    # ---- Post-process units into final string ----
    return _build_output(units, syl_sep, stress_mark, scheme_name)


VOWEL_CHARS = set('aeiouāēīōūᵉĕăŏâêîôû\u0259')


def _apply_stress(text: str, stress_mark: str) -> str:
    """Insert stress marker on or before the first vowel in text.
    If stress_mark is U+0301 (combining acute), replaces plain vowels with
    precomposed accented equivalents (á é í ó ú) for clean rendering.
    Other markers go BEFORE the vowel.
    If no vowel found, return text unchanged."""
    if not stress_mark:
        return text

    # Precomposed accented vowels for combining acute
    ACUTE_MAP = {
        'a': 'á', 'e': 'é', 'i': 'í', 'o': 'ó', 'u': 'ú',
        'A': 'Á', 'E': 'É', 'I': 'Í', 'O': 'Ó', 'U': 'Ú',
    }
    use_precomposed = (stress_mark == '\u0301')

    new_text = []
    inserted = False
    for ch in text:
        if not inserted and ch in VOWEL_CHARS:
            if use_precomposed and ch in ACUTE_MAP:
                new_text.append(ACUTE_MAP[ch])
            elif use_precomposed:
                new_text.append(ch)  # no mapping, leave unmarked
            else:
                new_text.append(stress_mark)  # before the vowel
                new_text.append(ch)
            inserted = True
        else:
            new_text.append(ch)
    return ''.join(new_text) if inserted else text


def _group_syllables(word_units: list) -> list:
    """
    Group units into syllables.
    Each syllable is: zero or more consonant-only units + one vowel-bearing unit.
    Trailing consonant-only units are appended to the last syllable.

    Each consonant-only unit carries closes_syllable: True for a silent sheva
    or the first half of a dagesh-forte pair — it closes the syllable already
    in progress. False for a bare consonant whose vowel hasn't appeared yet
    (about to arrive via a mater lectionis letter, e.g. cholam-vav) or the
    second half of a dagesh-forte pair — it opens the next syllable together
    with the upcoming vowel instead. Gives am·tᵉ not a·mtᵉ, e·dom not ed·om,
    and men·nu not me·nnu.

    Returns list of (syllable_text, has_stress) tuples.
    """
    syllables = []
    pending   = []   # (text, closes_syllable) accumulating before next vowel
    stressed  = False

    for text, has_vowel, has_s, _, closes in word_units:
        # Record stress before skipping an empty unit: an accent on a letter
        # a scheme writes as nothing (aleph, ayin) still belongs to the
        # syllable whose vowel follows (יֵעוֹרוּ ye·ó·ru).
        if has_s:
            stressed = True
        if not text:
            continue
        if has_vowel:
            # A trailing opener (closes_syllable=False) pairs with this vowel
            # to open the new syllable; everything before it closes the
            # syllable already in progress.
            opener = ''
            if pending and not pending[-1][1]:
                opener  = pending[-1][0]
                pending = pending[:-1]
            closing = ''.join(p[0] for p in pending)
            pending = []
            if closing and syllables:
                last_text, last_stress = syllables[-1]
                syllables[-1] = (last_text + closing, last_stress)
            elif closing:
                # Word-initial: no previous syllable to close.
                opener = closing + opener
            syllables.append((opener + text, stressed))
            stressed = False
        else:
            pending.append((text, closes))

    # Trailing consonant-only units — attach to last syllable
    if pending:
        if syllables:
            last_text, last_stress = syllables[-1]
            extra = ''.join(p[0] for p in pending)
            syllables[-1] = (last_text + extra, last_stress)
        else:
            syllables.append((''.join(p[0] for p in pending), stressed))

    return syllables


def _build_output(units: list, syl_sep: str, stress_mark,
                  scheme_name: str) -> str:
    """
    Build final transliteration string from units.
    Inserts syllable separators and stress markers as configured.
    """
    if not syl_sep and not stress_mark:
        translit = ''.join(u[0] for u in units)
        translit = re.sub(r'\s+', ' ', translit).strip()
        return translit

    # Split units into words
    words   = []
    current = []
    for unit in units:
        text, has_vowel, has_stress, is_word_break, _closes = unit
        if is_word_break:
            if current:
                words.append(('word', current))
                current = []
            words.append(('break', text))
        else:
            current.append(unit)
    if current:
        words.append(('word', current))

    result_parts = []
    for kind, data in words:
        if kind == 'break':
            result_parts.append(data)
            continue

        syllables  = _group_syllables(data)
        word_parts = []
        # A one-syllable word has nothing to contrast its stress with.
        mark_stress = stress_mark and len(syllables) > 1

        for j, (syl_text, has_stress) in enumerate(syllables):
            if j > 0 and syl_sep:
                word_parts.append(syl_sep)
            if mark_stress and has_stress:
                syl_text = _apply_stress(syl_text, stress_mark)
            word_parts.append(syl_text)

        result_parts.append(''.join(word_parts))

    translit = ''.join(result_parts)
    translit = re.sub(r'\s+', ' ', translit).strip()

    return translit


def capitalize_translit(translit: str) -> str:
    """Capitalize first Latin letter, skipping leading non-alpha chars.
    Used for Greek proper nouns."""
    for idx, ch in enumerate(translit):
        if ch.isalpha():
            return translit[:idx] + ch.upper() + translit[idx + 1:]
    return translit


def lowercase_translit(translit: str) -> str:
    """Lowercase first Latin letter, skipping leading non-alpha chars.
    Used for Greek tokens that are capitalized in the source (sentence-initial)
    but are not proper nouns."""
    for idx, ch in enumerate(translit):
        if ch.isalpha():
            return translit[:idx] + ch.lower() + translit[idx + 1:]
    return translit



# ================== GREEK SYLLABIFICATION ==================

# Greek vowel base letters (lower-case; upper-case handled by .lower())
_GK_VOWELS = set('αεηιουω')

# Diphthong pairs that form a single nucleus (first letter, second letter)
_GK_DIPHTHONGS = {('α', 'ι'), ('α', 'υ'), ('ε', 'ι'), ('ε', 'υ'),
                  ('ο', 'ι'), ('ο', 'υ'), ('υ', 'ι')}

# Combining iota subscript (ypogegrammeni)
_YPOGEGRAMMENI = '\u0345'

# Combining diaeresis (dialytika): this vowel is its own syllable
_DIALYTIKA = '\u0308'

# Combining smooth and rough breathing
_BREATHINGS = {'\u0313', '\u0314'}

# Unicode accent combining characters (after NFD decomposition)
_GK_ACCENT_COMBINING = {
    '́',  # combining acute (oxia)
    '̀',  # combining grave
    '͂',  # combining Greek perispomeni (circumflex)
}

# 2-char xlit sequences that come from a SINGLE Greek consonant
_XLIT_DIGRAPHS = {'th', 'ph', 'ch', 'kh', 'ps', 'ks', 'rh'}

# Greek consonant clusters that can begin a syllable (appear word-initially)
# Used to find the correct split point in inter-vocalic consonant clusters:
# the longest suffix in this set goes with the following vowel.
_GK_INITIAL_CLUSTERS = frozenset({
    'βλ','βρ','γλ','γν','γρ','δρ','θλ','θν','θρ',
    'κλ','κν','κρ','κτ','μν','πλ','πν','πρ','πτ',
    'τλ','τμ','τρ','φθ','φλ','φρ','χθ','χλ','χρ',
    'σβ','σδ','σκ','σμ','σπ','στ','σφ','σχ',
    'σκλ','σκρ','σπλ','σπρ','στρ','σφρ','σχρ',
})


def drop_iota_subscript(greek: str) -> str:
    """The text without its iota subscripts (ᾳ -> α). They are silent, but bt
    spells them out as an 'i': τῷ came out as toí, Ἡρῴδης as he·roí·des."""
    return unicodedata.normalize(
        'NFC', unicodedata.normalize('NFD', greek).replace(_YPOGEGRAMMENI, ''))


def _separate_upsilon(greek: str) -> str:
    """The text with every ϋ that follows a vowel as a Latin u, which bt
    leaves alone. It would write y: Μωϋσῆς came out as mo·y·sés, where Bible
    Hub has a u."""
    chars = list(greek)
    for i in range(1, len(chars)):
        if (_greek_base(chars[i])[0] == 'υ' and _DIALYTIKA in unicodedata.normalize('NFD', chars[i])
                and _greek_base(chars[i - 1])[0] in _GK_VOWELS):
            chars[i] = 'u'
    return ''.join(chars)


def _is_greek_inscription(greek: str) -> bool:
    """True for a word printed in capitals (ΟΥΤΟΣ, the sign on the cross).
    Those have no breathings, unlike a one-letter word starting a sentence (Ὁ)."""
    nfd = unicodedata.normalize('NFD', greek)
    letters = [c for c in nfd if c.isalpha()]
    return bool(letters) and all(c.isupper() for c in letters) and not _BREATHINGS & set(nfd)


def _gk_onset_length(cons_bases: list[str]) -> int:
    """Return the number of consonants (from the end of cons_bases) that form
    a valid Greek syllable onset — i.e., the largest suffix that is a single
    consonant or is in _GK_INITIAL_CLUSTERS."""
    n = len(cons_bases)
    for length in range(min(n, 3), 0, -1):
        suffix = ''.join(cons_bases[-length:])
        if length == 1 or suffix in _GK_INITIAL_CLUSTERS:
            return length
    return 1


def _greek_base(ch: str) -> tuple[str, bool]:
    """Return (base_vowel_or_consonant, has_accent) for a Greek character.
    Uses NFD decomposition so precomposed diacritics are split off."""
    nfd = unicodedata.normalize('NFD', ch)
    base = nfd[0].lower()
    accented = any(c in _GK_ACCENT_COMBINING for c in nfd[1:])
    return base, accented


def _greek_nuclei(greek: str) -> list[tuple[int, bool, bool, int]]:
    """Return (char_index, has_accent, consumes_2_xlit_vowels, gk_char_count)
    for each syllable nucleus.

    consumes_2_xlit_vowels is True for diphthongs (αι, ει, ου, etc.). Two
    vowels are not one if the second has a dialytika (Ἠσαΐας e·sa·í·as).

    gk_char_count is how many Greek source characters the nucleus occupies
    (2 for diphthongs, 1 for everything else).
    """
    chars = list(greek)
    nuclei: list[tuple[int, bool, bool, int]] = []
    i = 0
    while i < len(chars):
        base, accented = _greek_base(chars[i])
        if base in _GK_VOWELS:
            # Explicit diphthong: two Greek chars, two xlit vowels
            if i + 1 < len(chars):
                next_base, next_acc = _greek_base(chars[i + 1])
                if ((base, next_base) in _GK_DIPHTHONGS and
                        _DIALYTIKA not in unicodedata.normalize('NFD', chars[i + 1])):
                    nuclei.append((i, accented or next_acc, True, 2))
                    i += 2
                    continue
            nuclei.append((i, accented, False, 1))
        i += 1
    return nuclei


_XLIT_VOWELS = set('aeiouy')  # y covers upsilon in SIMPLE scheme


def _xlit_base_vowel(ch: str) -> str:
    """Strip combining diacritics (macron, breve, ...) to get the base
    letter -- BSB's own provided Greek transliteration uses precomposed
    long-vowel marks (ē, ō) that a plain ASCII vowel set wouldn't match,
    unlike bt.GreekTransliterator's own (undiacritic'd) SIMPLE-scheme output."""
    decomposed = unicodedata.normalize('NFD', ch)
    return decomposed[0] if decomposed else ch


def _xlit_vowel_spans(xlit: str,
                      nuclei: list[tuple[int, bool, bool, int]]) -> list[tuple[int, int]]:
    """Return (start, end) index pairs for each vowel span in xlit,
    driven by the Greek nuclei tuple list (char_index, has_accent,
    consumes_2_xlit_vowels, gk_char_count).

    Nuclei with consumes_2_xlit_vowels=True consume 2 adjacent xlit vowel
    chars; others consume 1.  This prevents over-merging hiatus vowels
    (e.g. θεός → the|o|s not theo|s) while correctly grouping diphthongs
    and iota-subscript vowels.
    """
    vowel_positions: list[int] = []
    for i, ch in enumerate(xlit):
        if _xlit_base_vowel(ch).lower() in _XLIT_VOWELS:
            vowel_positions.append(i)

    spans: list[tuple[int, int]] = []
    vp_idx = 0

    for _gk_pos, _has_accent, consumes_2, _gk_len in nuclei:
        if vp_idx >= len(vowel_positions):
            break
        start = vowel_positions[vp_idx]
        vp_idx += 1
        if (consumes_2
                and vp_idx < len(vowel_positions)
                and vowel_positions[vp_idx] == vowel_positions[vp_idx - 1] + 1):
            vp_idx += 1
        end = vowel_positions[vp_idx - 1] + 1
        spans.append((start, end))

    return spans


# Between words: a space, or the tables' mark where editions divide a word (μή¦γε)
_GK_WORD_BREAK = re.compile(r'([\s¦]+)')


def add_greek_syllable_markers(greek: str, xlit: str,
                                sep: str = 'ꞏ',
                                stress: str = '́') -> str:
    """Insert syllable separators and stress marker into a Greek transliteration.

    Uses the original Greek (with its accent diacritics) to determine:
      - syllable boundaries (one per vowel nucleus / diphthong)
      - which nucleus is stressed

    The nth Greek nucleus maps to the nth vowel span in xlit.
    Separators are placed before the onset consonant(s) of each syllable,
    not immediately before the vowel: 'potamos' → 'poꞏtaꞏmos'.

    Single consonant between vowels → goes with following syllable.
    Two or more consonants → first stays with preceding syllable,
    rest open the next (reasonable approximation for a casual reader).

    Several words (Ἄρειος Πάγος) are marked one by one.
    """
    greek_words, xlit_words = _GK_WORD_BREAK.split(greek), _GK_WORD_BREAK.split(xlit)
    if len(greek_words) > 1 and len(greek_words) == len(xlit_words):
        # Every second item is the break itself, kept as it is.
        return ''.join(x if i % 2 else add_greek_syllable_markers(g, x, sep, stress)
                       for i, (g, x) in enumerate(zip(greek_words, xlit_words)))

    nuclei = _greek_nuclei(greek)
    spans  = _xlit_vowel_spans(xlit, nuclei)

    if not nuclei or not spans:
        return xlit

    # Find which span is stressed
    stressed_span_idx: int | None = None
    for idx, ((_gk_pos, has_accent, _c2, _gl), _span) in enumerate(zip(nuclei, spans)):
        if has_accent:
            stressed_span_idx = idx
            break

    greek_chars = list(greek)

    # For each pair of adjacent spans compute where the sep should go.
    # Strategy: find the longest suffix of the inter-vocalic Greek consonant
    # cluster that can begin a syllable (_gk_onset_length), then place sep
    # after the xlit representation of the coda (prefix) consonants.
    # This correctly handles digraph xlit sequences (φ→ph, χ→ch, θ→th, …)
    # and valid Greek onset clusters (φρ, θρ, στρ, …).
    sep_positions: list[int] = []
    for i in range(1, len(spans)):
        prev_end   = spans[i - 1][1]
        curr_start = spans[i][0]

        # Collect base letters of Greek consonants between the two nuclei
        prev_gk_end   = nuclei[i - 1][0] + nuclei[i - 1][3]  # pos + gk_char_count
        curr_gk_start = nuclei[i][0]
        cons_bases = [
            _greek_base(greek_chars[k])[0]
            for k in range(prev_gk_end, curr_gk_start)
            if _greek_base(greek_chars[k])[0] not in _GK_VOWELS
        ]

        onset_len = _gk_onset_length(cons_bases) if cons_bases else 0
        coda_len  = len(cons_bases) - onset_len  # consonants staying with prev syllable

        # Walk the xlit cluster to find sep position after coda_len Greek consonants
        cluster = xlit[prev_end:curr_start]
        ci = 0
        for _ in range(coda_len):
            if cluster[ci:ci + 2].lower() in _XLIT_DIGRAPHS:
                ci += 2
            else:
                ci += 1
        sep_positions.append(prev_end + ci)

    # Build a dict: position → list of strings to insert BEFORE that char
    inserts: dict[int, list[str]] = {}
    for pos in sep_positions:
        inserts.setdefault(pos, []).append(sep)

    # Stress goes AFTER the last char of the stressed vowel span
    stress_after: int | None = None
    if stressed_span_idx is not None and stressed_span_idx < len(spans):
        stress_after = spans[stressed_span_idx][1] - 1  # index of last vowel char

    result = []
    for i, ch in enumerate(xlit):
        for ins in inserts.get(i, []):
            result.append(ins)
        result.append(ch)
        if stress and i == stress_after:
            result.append(stress)

    return ''.join(result)


# ================== TRANSLITERATOR FACTORY ==================

def make_transliterator(hebrew_scheme: str | None = "brill_simple",
                        greek_scheme: str | None = "SIMPLE",
                        syllable_sep: str | None = None,
                        stress_marker: str | None = None) -> callable:
    """Return a configured transliterate(text, lang, is_proper, provided, parsing)
    function. `parsing` is the token's grammar tag(s) -- BSB or macula, see
    is_gadol_verb() and is_penult_perfect(); only our own Hebrew schemes use it.

    Hebrew/Aramaic: uses our HebrewTransliterator if hebrew_scheme is in SCHEMES,
                    otherwise delegates to bt.HebrewTransliterator (falling back to
                    bt.HebrewScheme.SIMPLE if the name isn't a valid bt scheme).
    Greek:          routed through bt.GreekTransliterator.

    Either scheme can be None (config.yaml's transliteration.hebrew/greek set
    to null) -- for the "academic interlinear" case, where the source data's
    own provided transliteration (bsb_tables.tsv's Translit column, threaded
    through as SourceToken.translit) should be used as-is instead of computing
    one. When None, that language's branch skips its scheme entirely and
    returns whatever `provided` the caller passes in (falling back to the raw
    source text if the token didn't carry one).

    syllable_sep/stress_marker override the chosen Hebrew scheme's own bundled
    values (deliberate: OT and NT should read as one consistent format, not
    Greek silently inheriting whatever the Hebrew scheme happens to bundle).
    They're also what Greek's marker-insertion falls back to when hebrew_scheme
    is None -- previously nothing, since there was no scheme dict to pull from
    at all, so Greek's *provided* transliteration got no syllable dots even
    though Hebrew's provided column already has its own baked in.
    """
    overrides = {}
    if syllable_sep is not None:
        overrides['syllable_sep'] = syllable_sep
    if stress_marker is not None:
        overrides['stress_marker'] = stress_marker

    # One resolved dict, shared by Hebrew's own transliterator (when it's one
    # of our SCHEMES) and by Greek's marker-insertion below -- both read the
    # same syllable_sep/stress_marker, whichever source they came from.
    scheme_dict = {**SCHEMES.get(hebrew_scheme, {}), **overrides}

    _hebrew_t = None
    if hebrew_scheme is not None:
        if hebrew_scheme in SCHEMES:
            _hebrew_t = HebrewTransliterator(hebrew_scheme, scheme_overrides=overrides)
        else:
            bt_scheme = getattr(bt.HebrewScheme, hebrew_scheme, bt.HebrewScheme.SIMPLE)
            _bt_hebrew = bt.HebrewTransliterator(bt.HebrewOptions(scheme=bt_scheme))
            _hebrew_t  = _bt_hebrew.transliterate

    _greek_t = None
    if greek_scheme is not None:
        _greek_t = bt.GreekTransliterator(bt.GreekOptions(
            scheme=getattr(bt.GreekScheme, greek_scheme, bt.GreekScheme.SIMPLE)
        ))

    def _add_greek_markers(greek_text: str, xlit: str) -> str:
        sep    = scheme_dict.get('syllable_sep', '')
        stress = scheme_dict.get('stress_marker', None)
        if not (sep or stress):
            return xlit
        return add_greek_syllable_markers(greek_text, xlit, sep=sep or '', stress=stress or '')

    def transliterate(text: str, lang: str, is_proper: bool = False, provided: str = '',
                      parsing: str = '') -> str:
        if lang == 'G':
            if _greek_t is None:
                return _add_greek_markers(drop_iota_subscript(text), provided or text)
            text = drop_iota_subscript(text)
            if _is_greek_inscription(text):
                result = _greek_t.transliterate(text.lower())
                # No breathing in the text, so only the source knows of an h
                if provided[:1].lower() == 'h' and not result.startswith('h'):
                    result = 'h' + result
                return _add_greek_markers(text, result).upper()
            result = _greek_t.transliterate(_separate_upsilon(text))
            if not is_proper:
                result = lowercase_translit(result)
            return _add_greek_markers(text, result)
        else:  # H or A
            if _hebrew_t is None:
                return provided or text
            if isinstance(_hebrew_t, HebrewTransliterator):
                return _hebrew_t(text, parsing=parsing)
            return _hebrew_t(text)

    return transliterate


# ================== CLASS INTERFACE ==================

class HebrewTransliterator:
    """Transliterator bound to a specific scheme.

    Usage:
        t = HebrewTransliterator('brill_simple')
        t('בְּרֵאשִׁ֖ית')              # callable
        t.transliterate('בְּרֵאשִׁ֖ית') # explicit
        t('יְהוָה')
    """

    def __init__(self, scheme_name: str = 'brill_simple', scheme_overrides: dict | None = None):
        if scheme_name not in SCHEMES:
            raise ValueError(f"Unknown scheme '{scheme_name}'. "
                             f"Available: {list(SCHEMES.keys())}")
        self.scheme_name = scheme_name
        self._overrides  = scheme_overrides or {}
        # A copy, not the shared SCHEMES[scheme_name] dict itself -- overrides
        # (e.g. make_transliterator's syllable_sep/stress_marker) must not
        # mutate the module-level scheme every other caller uses too. Kept
        # for inspection; transliterate() re-passes _overrides through to
        # hebrew_translit() itself, which is what actually applies them.
        self.scheme      = {**SCHEMES[scheme_name], **self._overrides}

    def transliterate(self, text: str, parsing: str = '') -> str:
        return hebrew_translit(text, self.scheme_name, scheme_overrides=self._overrides,
                               parsing=parsing)

    def __call__(self, text: str, parsing: str = '') -> str:
        return self.transliterate(text, parsing)

    def __repr__(self) -> str:
        return f"HebrewTransliterator(scheme='{self.scheme_name}')"


# ================== TEST ==================

if __name__ == '__main__':
    test = "בְּרֵאשִׁ֖ית בָּרָ֣א אֱלֹהִ֑ים אֵ֥ת הַשָּׁמַ֖יִם וְאֵ֥ת הָאָֽרֶץ"
    print(f"Input: {test}")
    for scheme_name in ['brill_simple', 'sbl_simple', 'sbl_academic', 'phonetic_dot']:
        t = HebrewTransliterator(scheme_name)
        print(f"{scheme_name:15}: {t(test)}")