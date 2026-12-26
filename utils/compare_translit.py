"""
utils/compare_translit.py

Compare Hebrew transliteration schemes across unique Strong's numbers in
Genesis (or, with --all, the whole Old Testament).

Usage:
    python utils/compare_translit.py [--all] [path/to/macula-hebrew.tsv] [output.tsv]
    python utils/compare_translit.py --joined [path/to/macula-hebrew.tsv] [output.tsv]

Defaults (run from the repo root):
    source: ../macula-hebrew/WLC/tsv/macula-hebrew.tsv
    output:  output/translit_compare.tsv

Output columns (TSV):
    strongs   original  morph  source   brill_simple   sbl_academic   phonetic_dot   bt_phonetic   flag

`flag` marks rows where brill_simple and bt_phonetic disagree, the only two
that mark syllables: `syllables` when the counts differ, `stress` when the
stressed syllable, counted from the end of the word, differs (both words
longer than one syllable; a word ending in maqaf is unstressed by design and
not checked). Filter on it to find the rows worth reading.

Our schemes get each token's macula morph as the parsing hint, as the build
does (see translit.is_gadol_verb); bt_phonetic doesn't take one. A token
followed by a maqaf gets it back (macula keeps it in the `after` column), so
a maqaf word isn't mistaken for a verse-final one; prefixes and suffixes stay
split off, so each row is the stem alone.

--joined compares whole words instead, prefixes and suffixes attached as the
modules show them (the whole OT, accents ignored when picking words: about
53,000). It writes only the flagged words, to <output>_joined.tsv, and a
summary grouping them by pattern (what differs, the word's accents, the
prefix and whether there's a suffix; see joined_key) to
<output>_joined.md: new patterns first, ones in data/translit_reviewed.yaml
(under `compare`) folded to a line each -- see translit_audit.py.
"""

import csv
import sys
import unicodedata
from pathlib import Path

import biblical_transliteration as bt

# Add parent dir so we can import translit
sys.path.insert(0, str(Path(__file__).parent.parent))
from translit import (CANTILLATION, METEG, POSITIONAL_ACCENTS, find_tetragrammaton,
                      make_transliterator)
from translit_audit import REVIEWED_DEFAULT, group, joined_words, load_reviewed, summary

SOURCE_DEFAULT = Path("../macula-hebrew/WLC/tsv/macula-hebrew.tsv")
OUTPUT_DEFAULT = Path("output/translit_compare.tsv")

GENESIS_PREFIX = "o01"   # book number in the xml:id
# Populate to focus on specific words
WATCHLIST = []

MAQAF = '\u05BE'


def ours_syllables(xlit: str) -> tuple[int, int | None]:
    """(syllable count, stressed syllable counted from the end: 0 = last)
    of a `·`-separated transliteration with an acute on the stressed vowel."""
    sylls = [s for s in xlit.split('\u00b7') if s]
    stressed = [i for i, s in enumerate(sylls)
                if '\u0301' in unicodedata.normalize('NFD', s)]
    return len(sylls), (len(sylls) - 1 - stressed[-1]) if stressed else None


def bt_syllables(xlit: str) -> tuple[int, int | None]:
    """The same for bt_phonetic: hyphens between syllables, the stressed one
    in capitals (MOH-ah-deem), a trailing hyphen for maqaf."""
    sylls = [s for s in xlit.strip('-').split('-') if s]
    stressed = [i for i, s in enumerate(sylls)
                if any(c.isalpha() for c in s)
                and all(c.isupper() for c in s if c.isalpha())]
    return len(sylls), (len(sylls) - 1 - stressed[-1]) if stressed else None


def disagreement(original: str, ours: str, bt: str) -> str:
    """Comma-separated flags for one row ('' if brill_simple and bt_phonetic
    agree): `syllables` if the counts differ, `stress` if the stressed
    syllable (from the end) differs, or only one of them marks stress, in a
    word of two or more syllables in both that doesn't end in maqaf."""
    n_ours, s_ours = ours_syllables(ours)
    n_bt, s_bt = bt_syllables(bt)
    flags = []
    if n_ours != n_bt:
        flags.append('syllables')
    if n_ours > 1 and n_bt > 1 and not original.endswith(MAQAF) and s_ours != s_bt:
        flags.append('stress')
    return ','.join(flags)


PREFIX_GROUPS = (('C', 'conj'), ('Rd', 'prep+art'), ('R', 'prep'), ('Td', 'art'))


def accent_class(text: str) -> str:
    """What the word's accents say about its stress, the thing that most
    often explains a disagreement: divine-name, two-ordinary, one-ordinary,
    positional-only, silluq (a meteg alone, not before maqaf) or none."""
    if find_tetragrammaton(list(text)):
        return 'divine-name'
    accents = [ord(c) for c in text if ord(c) in CANTILLATION]
    ordinary = [a for a in accents if a not in POSITIONAL_ACCENTS]
    if len(ordinary) >= 2:
        return 'two-ordinary'
    if ordinary:
        return 'one-ordinary'
    if accents:
        return 'positional-only'
    if METEG in text and not text.endswith(MAQAF):
        return 'silluq'
    return 'none'


def prefix_group(prefixes: str) -> str:
    """The first prefix's kind (conj, prep, prep+art, art, other) or '-'."""
    if prefixes == '-':
        return '-'
    first = prefixes.split()[0]
    for code, name in PREFIX_GROUPS:
        if first.startswith(code):
            return name
    return 'other'


def difference(original: str, ours: str, theirs: str) -> str:
    """What differs: 'ours fewer' / 'ours more' syllables, else 'stress'."""
    n_ours, _ = ours_syllables(ours)
    n_bt, _ = bt_syllables(theirs)
    if n_ours < n_bt:
        return 'ours fewer syllables'
    if n_ours > n_bt:
        return 'ours more syllables'
    return 'stress'


def joined_key(diff: str, accents: str, prefixes: str, suffix: str) -> str:
    """Pattern key for a flagged whole word in --joined mode."""
    return (f"{diff} | accents={accents} | prefix={prefix_group(prefixes)} | "
            f"suffix={'yes' if suffix != '-' else 'no'}")


def compare_joined(source_path: Path, output_path: Path,
                   reviewed_path: Path = REVIEWED_DEFAULT) -> tuple[Path, Path]:
    """--joined: compare brill_simple with bt_phonetic on every distinct
    whole word; write the flagged ones and a pattern summary. Returns the
    (TSV, summary) paths."""
    brill = make_transliterator('brill_simple', 'SIMPLE')
    phon_bt = make_transliterator('PHONETIC', 'SIMPLE')
    rows, flagged = [], []
    for w in joined_words(source_path, accents=False):
        ours = brill(w.text, 'H', parsing=w.morph)
        theirs = phon_bt(w.text, 'H')
        flag = disagreement(w.text, ours, theirs)
        if not flag:
            continue
        key = joined_key(difference(w.text, ours, theirs), accent_class(w.text),
                         w.prefixes, w.suffix)
        rows.append({'pattern': key, 'occurrences': w.occurrences, 'original': w.text,
                     'morph': w.morph, 'brill_simple': ours, 'bt_phonetic': theirs})
        flagged.append((key, w.occurrences, f"{w.text}  `{ours}` / `{theirs}`  ×{w.occurrences}"))
    rows.sort(key=lambda r: (r['pattern'], -r['occurrences']))

    tsv_path = output_path.with_name(output_path.stem + '_joined.tsv')
    md_path = output_path.with_name(output_path.stem + '_joined.md')
    tsv_path.parent.mkdir(parents=True, exist_ok=True)
    with open(tsv_path, 'w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]) if rows else ['pattern'],
                                delimiter='\t')
        writer.writeheader()
        writer.writerows(rows)
    md_path.write_text(summary('Whole words: brill_simple vs bt_phonetic', group(flagged),
                               load_reviewed(reviewed_path, 'compare')), encoding='utf-8')
    print(f"Written {len(rows):,} flagged words to {tsv_path}")
    print(f"Pattern summary in {md_path}")
    return tsv_path, md_path


def main() -> None:
    """Write one row per Strong's number (its first occurrence) to a TSV,
    or with --joined, the flagged whole words and a pattern summary."""
    args = sys.argv[1:]
    whole_ot = '--all' in args
    joined = '--joined' in args
    args = [a for a in args if a not in ('--all', '--joined')]
    source_path = Path(args[0]) if len(args) > 0 else SOURCE_DEFAULT
    output_path = Path(args[1]) if len(args) > 1 else OUTPUT_DEFAULT
    if joined:
        compare_joined(source_path, output_path)
        return

    brill = make_transliterator('brill_simple', 'SIMPLE')
    sbl_ac = make_transliterator('sbl_academic', 'SIMPLE')
    phon_d = make_transliterator('phonetic_dot', 'SIMPLE')
    phon_bt = make_transliterator('PHONETIC', 'SIMPLE')

    seen_strongs = set()
    rows = []

    with open(source_path, encoding='utf-8', newline='') as f:
        reader = csv.DictReader(f, delimiter='\t')
        for row in reader:
            token_id = row.get('xml:id', '')
            if not whole_ot and not token_id.startswith(GENESIS_PREFIX):
                if seen_strongs:   # past Genesis, stop
                    break
                continue

            strongs = row.get('strongnumberx')
            if not strongs or strongs in seen_strongs:
                continue
            if WATCHLIST and strongs not in WATCHLIST:
                continue

            seen_strongs.add(strongs)
            text   = row.get('text', '')
            if (row.get('after') or '').startswith('\u05BE'):   # maqaf
                text += '\u05BE'
            native = row.get('transliteration', '')
            morph  = row.get('morph', '')

            rows.append({
                'strongs':      strongs,
                'original':     text,
                'morph':        morph,
                'source':       native,
                'brill_simple': brill(text, 'H', parsing=morph),
                'sbl_academic': sbl_ac(text, 'H', parsing=morph),
                'phonetic_dot': phon_d(text, 'H', parsing=morph),
                'bt_phonetic':  phon_bt(text, 'H'),
            })
            rows[-1]['flag'] = disagreement(text, rows[-1]['brill_simple'],
                                            rows[-1]['bt_phonetic'])

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, 'w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=[
            'strongs', 'original', 'morph', 'source', 'brill_simple', 'sbl_academic',
            'phonetic_dot', 'bt_phonetic', 'flag',
        ], delimiter='\t')
        writer.writeheader()
        writer.writerows(rows)

    print(f"Written {len(rows):,} unique Strong's entries to {output_path}")
    for name in ('syllables', 'stress'):
        n = sum(1 for r in rows if name in r['flag'].split(','))
        print(f"  flagged {name}: {n:,}")


if __name__ == '__main__':
    main()
