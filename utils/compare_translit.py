"""
utils/compare_translit.py

Compare Hebrew transliteration schemes across unique Strong's numbers in
Genesis (or, with --all, the whole Old Testament).

Usage:
    python utils/compare_translit.py [--all] [path/to/macula-hebrew.tsv] [output.tsv]

Defaults:
    source: ../../macula-hebrew/WLC/tsv/macula-hebrew.tsv
    output:  ../output/translit_compare.tsv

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
"""

import csv
import sys
import unicodedata
from pathlib import Path

import biblical_transliteration as bt

# Add parent dir so we can import translit
sys.path.insert(0, str(Path(__file__).parent.parent))
from translit import make_transliterator

SOURCE_DEFAULT = Path("../../macula-hebrew/WLC/tsv/macula-hebrew.tsv")
OUTPUT_DEFAULT = Path("../output/translit_compare.tsv")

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


def main() -> None:
    """Write one row per Strong's number (its first occurrence) to a TSV."""
    args = sys.argv[1:]
    whole_ot = '--all' in args
    args = [a for a in args if a != '--all']
    source_path = Path(args[0]) if len(args) > 0 else SOURCE_DEFAULT
    output_path = Path(args[1]) if len(args) > 1 else OUTPUT_DEFAULT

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
