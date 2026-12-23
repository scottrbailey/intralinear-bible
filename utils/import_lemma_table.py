"""
import_lemma_table.py

Builds `strongs_lemma` in data/bsb_tables.db: one row per (Strong's number,
lang) giving the dictionary headword and its transliteration -- feeds the
beginner-tier intralinear module's transliteration-over-canonical-lemma
line (helps a reader recognize the stem underneath Hebrew's fused
prefixes/suffixes and vowel-pattern shifts).

Primary source: the public-domain Strong's Hebrew/Greek lexicons
(openscriptures/HebrewLexicon's HebrewStrong.xml, morphgnt/
strongs-dictionary-xml's strongsgreek.xml -- see data/ for the actual
files and README.md for citation). One authoritative entry per Strong's
number, so unlike deriving a lemma from a Bible text's own token
frequency, there's no corpus-frequency guessing or collision resolution
needed: every number the lexicon defines gets exactly one row.

Fallback for anything the lexicon doesn't cover (should be rare -- the
classic dictionaries are essentially complete): bsb_tables.db's own
`tokens` table, using the most common bare (no fused prefix/suffix)
occurrence Bible Hub's own data records for that number -- see
fill_gaps_from_bsb()'s docstring.

Hebrew headwords carry no accents, so on their own they'd get only the
transliterator's default stress (last syllable, or the one before it in a
segolate). Where the headword occurs in the text with exactly the same
pointing and an ordinary accent, the most common such occurrence is
transliterated instead, so its stress comes from the text itself -- see
text_stress_translits().

Headword transliteration is run through this project's own
translit.make_transliterator() rather than either lexicon's own provided
romanization (Hebrew's `xlit` attribute, Greek's `translit` attribute) --
deliberate, so the lemma line matches this project's own transliteration
scheme/style instead of picking up two more inconsistent romanizations.

Usage:
    python utils/import_lemma_table.py [--hebrew-lexicon FILE] [--greek-lexicon FILE] [--db FILE]

Requires data/bsb_tables.db to already exist (build it first with
utils/import_bsb_table.py) for the fallback tier to have anything to
check gaps against -- this script only adds/replaces strongs_lemma, it
never touches the tokens/verses/books/chapters tables already there.
"""

import argparse
import re
import sqlite3
import sys
import unicodedata
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from translit import CANTILLATION, POSITIONAL_ACCENTS, make_transliterator   # noqa: E402

DEFAULT_HEBREW_LEXICON = ROOT / "data" / "HebrewStrong.xml"
DEFAULT_GREEK_LEXICON  = ROOT / "data" / "strongsgreek.xml"
DEFAULT_DB             = ROOT / "data" / "bsb_tables.db"
CONFIG_PATH            = ROOT / "config.yaml"


def _load_transliterate_config():
    """Mirror main.py's own transliterator setup so the lemma line matches
    whatever scheme the live pipeline is actually using -- see config.yaml's
    transliteration block."""
    with open(CONFIG_PATH, encoding='utf-8') as f:
        cfg = yaml.safe_load(f)
    xlit_cfg = cfg.get('transliteration', {})
    return make_transliterator(
        hebrew_scheme=xlit_cfg.get('hebrew', 'brill_simple'),
        greek_scheme=xlit_cfg.get('greek', 'SIMPLE'),
        syllable_sep=xlit_cfg.get('syllable_sep'),
        stress_marker=xlit_cfg.get('stress_marker'),
    )


_HEBREW_ID_RE = re.compile(r'^[HA](\d+)$')


def _strip_ns(tag: str) -> str:
    """'{http://openscriptures.github.com/morphhb/namespace}entry' -> 'entry'."""
    return tag.rsplit('}', 1)[-1]


def _parse_hebrew_lexicon(path: Path) -> dict:
    """{bare Strong's digit string: headword text}, from openscriptures'
    HebrewStrong.xml. entry/@id is 'H6747'-style (H or A prefix; no
    Extended-Strong's lettered ids in this file, confirmed). The headword
    is the entry's own first <w> child's text -- specifically NOT any <w>
    nested inside <source> (a cross-reference to a root word, e.g.
    '<source>from <w src="H6743">6743</w>;</source>', not the entry's own
    headword) -- ElementTree's .find('w') only looks at direct children of
    <entry>, so it can't accidentally pick that up.

    The file declares a default XML namespace on its root <lexicon>
    element, so every real tag is actually '{http://...}entry'/'{http://
    ...}w', not the bare name -- confirmed against the real file (a
    hand-built sample without the xmlns declaration masked this during
    development). Namespaces are stripped from every element up front
    rather than qualifying every tag lookup, since nothing here needs to
    distinguish same-named elements from different namespaces.
    """
    root = ET.parse(path).getroot()
    for elem in root.iter():
        elem.tag = _strip_ns(elem.tag)

    lemmas = {}
    for entry in root.iter('entry'):
        m = _HEBREW_ID_RE.match(entry.get('id', ''))
        if not m:
            continue
        w = entry.find('w')
        headword = (w.text or '').strip() if w is not None else ''
        if headword:
            lemmas[m.group(1)] = headword
    return lemmas


def _parse_greek_lexicon(path: Path) -> dict:
    """{bare Strong's digit string: headword text}, from morphgnt's
    strongsgreek.xml. entry/@strongs is zero-padded ('00004', no G
    prefix). The headword is the entry's <greek unicode="..."/> child's
    'unicode' attribute -- that element is self-closing, no text content
    of its own (unlike the Hebrew lexicon's <w>text</w>).
    """
    lemmas = {}
    for entry in ET.parse(path).getroot().iter('entry'):
        raw = entry.get('strongs', '')
        if not raw.isdigit():
            continue
        greek = entry.find('greek')
        headword = (greek.get('unicode') or '').strip() if greek is not None else ''
        if headword:
            lemmas[str(int(raw))] = headword
    return lemmas


_MAQAF = '\u05BE'
# Accents, meteg, and the punctuation BSB's words can carry (paseq, sof
# pasuq): none of them is part of a headword's pointing.
_NOT_POINTING = set(range(0x0591, 0x05B0)) | {0x05BD, 0x05C0, 0x05C3}


def _bare(word: str) -> str:
    """A word's consonants and vowel points only, NFC: what a headword has."""
    return unicodedata.normalize('NFC', ''.join(
        c for c in unicodedata.normalize('NFD', word)
        if ord(c) not in _NOT_POINTING and c != _MAQAF and not c.isspace()))


def _has_ordinary_accent(word: str) -> bool:
    """True if the word carries an accent that marks its stressed syllable
    (not one written on the first or last letter whatever the stress)."""
    return any(ord(c) in CANTILLATION and ord(c) not in POSITIONAL_ACCENTS for c in word)


def text_stress_translits(conn: sqlite3.Connection, lemmas: dict[str, str],
                          transliterate) -> dict[str, str]:
    """{Strong's number: transliteration} for Hebrew headwords found in the
    `tokens` table with exactly the headword's pointing and an ordinary
    accent (not before maqaf). Each is the most common transliteration among
    those occurrences, so the stress follows the text: a pausal form or an
    accent pulled back is outvoted (אָמַר: 587 final, 6 not). Empty if there
    is no `tokens` table yet."""
    if not conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='tokens'"
    ).fetchone():
        return {}
    wanted = {sn: _bare(hw) for sn, hw in lemmas.items()}
    votes: dict[str, Counter] = defaultdict(Counter)
    for strongs, text in conn.execute(
        "SELECT strongs, source_text FROM tokens "
        "WHERE language IN ('H','A') AND strongs IS NOT NULL AND strongs != ''"
    ):
        m = re.match(r'\d+', strongs)
        if not m:
            continue
        sn = str(int(m.group()))
        if (sn in wanted and not text.rstrip().endswith(_MAQAF)
                and _has_ordinary_accent(text) and _bare(text) == wanted[sn]):
            votes[sn][transliterate(text.strip(), 'H')] += 1
    return {sn: c.most_common(1)[0][0] for sn, c in votes.items()}


def build_lemma_table(hebrew_lexicon: Path, greek_lexicon: Path, db_path: Path,
                       transliterate=None) -> None:
    """Read both Strong's lexicons, transliterate each entry's headword,
    and (re)write `strongs_lemma` into db_path; then fall back to
    bsb_tables.db's own data (fill_gaps_from_bsb) for anything the
    lexicons didn't cover. `transliterate` is injectable for testing;
    defaults to the live pipeline's own configured scheme (see
    _load_transliterate_config)."""
    if transliterate is None:
        transliterate = _load_transliterate_config()

    rows = []  # (strongs, lang, lemma, transliteration)
    for lexicon_path, lang, label, parse in (
        (hebrew_lexicon, 'H', 'Hebrew', _parse_hebrew_lexicon),
        (greek_lexicon, 'G', 'Greek', _parse_greek_lexicon),
    ):
        if not lexicon_path.exists():
            print(f"WARNING: {lexicon_path} not found -- skipping {label} lemmas entirely.")
            continue
        lemmas = parse(lexicon_path)
        from_text: dict[str, str] = {}
        if lang == 'H' and db_path.exists():
            with sqlite3.connect(db_path) as text_conn:
                from_text = text_stress_translits(text_conn, lemmas, transliterate)
        for strongs, headword in lemmas.items():
            xlit = from_text.get(strongs) or transliterate(headword, lang)
            rows.append((strongs, lang, headword, xlit))
        print(f"  {label}: {len(lemmas):,} entries from {lexicon_path.name}")
        if lang == 'H':
            print(f"    stress from the text for {len(from_text):,}; "
                  f"default stress for the rest")

    if not db_path.exists():
        print(f"WARNING: {db_path} does not exist yet -- creating it with only strongs_lemma "
              f"in it. Run utils/import_bsb_table.py first for a complete database.")
    conn = sqlite3.connect(db_path)
    conn.execute("DROP TABLE IF EXISTS strongs_lemma")
    conn.execute("""
        CREATE TABLE strongs_lemma (
            strongs         TEXT NOT NULL,
            lang            TEXT NOT NULL CHECK(lang IN ('H','G')),
            lemma           TEXT NOT NULL,
            transliteration TEXT NOT NULL,
            source          TEXT NOT NULL DEFAULT 'lexicon' CHECK(source IN ('lexicon','bsb')),
            PRIMARY KEY (strongs, lang)
        )
    """)
    conn.executemany(
        "INSERT INTO strongs_lemma (strongs, lang, lemma, transliteration, source) "
        "VALUES (?, ?, ?, ?, 'lexicon')",
        rows,
    )
    conn.commit()
    print(f"Wrote {len(rows):,} strongs_lemma row(s) to {db_path}")

    fill_gaps_from_bsb(conn)
    conn.close()


def fill_gaps_from_bsb(conn: sqlite3.Connection) -> None:
    """Fallback tier for coverage holes: a (strongs, lang) that bsb_tables.db's
    own `tokens` table uses but the lexicon-derived build above has no entry
    for. No cross-referencing needed: a token whose parsing_short has no
    '|' (a single, unprefixed and unsuffixed morpheme -- confirmed against
    real data that both a leading prefix group, 'Conj-w | N-ms', and a
    trailing suffix group, 'N-msc | 3ms', use the same '|' separator) has
    its bare word as source_text already, with Bible Hub's own translit
    column giving that exact word's transliteration -- so the most common
    such (source_text, translit) pair recorded under a given number is
    already a usable lemma/transliteration pair. Rows land with
    source='bsb' rather than 'lexicon' so provenance stays visible. A
    no-op if `tokens` doesn't exist yet in this database (fresh db, no BSB
    import run yet) -- nothing to check gaps against.
    """
    if not conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='tokens'"
    ).fetchone():
        print("NOTE: no 'tokens' table in this database yet (run utils/import_bsb_table.py "
              "first) -- skipping the bsb_tables.db fallback fill.")
        return

    conn.row_factory = sqlite3.Row
    holes = conn.execute("""
        SELECT DISTINCT t.strongs AS strongs,
               CASE WHEN t.language = 'A' THEN 'H' ELSE t.language END AS lang
        FROM tokens t
        WHERE t.strongs IS NOT NULL AND t.strongs != ''
          AND NOT EXISTS (
              SELECT 1 FROM strongs_lemma sl
              WHERE sl.strongs = t.strongs
                AND sl.lang = CASE WHEN t.language = 'A' THEN 'H' ELSE t.language END
          )
    """).fetchall()

    filled = 0
    for hole in holes:
        strongs, lang = hole['strongs'], hole['lang']
        best = conn.execute("""
            SELECT source_text, translit, COUNT(*) AS n
            FROM tokens
            WHERE strongs = ?
              AND (language = ? OR (? = 'H' AND language = 'A'))
              AND (parsing_short IS NULL OR parsing_short NOT LIKE '%|%')
            GROUP BY source_text, translit
            ORDER BY n DESC
            LIMIT 1
        """, (strongs, lang, lang)).fetchone()
        if best is None or not best['source_text']:
            continue
        conn.execute(
            "INSERT INTO strongs_lemma (strongs, lang, lemma, transliteration, source) "
            "VALUES (?, ?, ?, ?, 'bsb')",
            (strongs, lang, best['source_text'], best['translit'] or ''),
        )
        filled += 1
    conn.commit()

    print(f"Filled {filled:,} of {len(holes):,} coverage hole(s) from bsb_tables.db's own "
          f"unprefixed/unsuffixed occurrences (source='bsb'); {len(holes) - filled:,} had no "
          f"such occurrence of that number to fall back to.")


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--hebrew-lexicon', type=Path, default=DEFAULT_HEBREW_LEXICON,
                         help=f"Path to HebrewStrong.xml (default: {DEFAULT_HEBREW_LEXICON})")
    parser.add_argument('--greek-lexicon', type=Path, default=DEFAULT_GREEK_LEXICON,
                         help=f"Path to strongsgreek.xml (default: {DEFAULT_GREEK_LEXICON})")
    parser.add_argument('--db', type=Path, default=DEFAULT_DB,
                         help=f"bsb_tables.db path to add strongs_lemma to (default: {DEFAULT_DB})")
    args = parser.parse_args()
    build_lemma_table(args.hebrew_lexicon, args.greek_lexicon, args.db)
