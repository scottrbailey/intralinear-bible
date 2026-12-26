"""
utils/check_bgdkpt.py

Check our vocal/silent sheva readings against the text's own pointing. A
BGDKPT letter right after a silent sheva takes dagesh lene; after a vocal
sheva it doesn't. So a sheva we read as silent, followed by a BGDKPT letter
with no dagesh, contradicts the text (וּבְדֶרֶךְ read uv·de·rekh: the dalet
has no dagesh, so the bet's sheva is vocal); so does a sheva we read as
vocal followed by one with a dagesh (it can only be lene there).

Some contradictions are known conventions, not bugs: the "sheva medium" of
segolate construct plurals and some suffixes (מַלְכֵי mal·khe, אֶתְכֶם
et·khem), which the grammars write silent though the next letter is soft.
Those belong in the reviewed list.

Usage:
    python utils/check_bgdkpt.py [path/to/macula-hebrew.tsv] [output.md]

Defaults (run from the repo root):
    source: ../macula-hebrew/WLC/tsv/macula-hebrew.tsv
    output: output/bgdkpt_check.md

Reads every distinct whole word (prefixes and suffixes attached, accents
ignored when picking words) and writes a summary grouping contradictions by
pattern -- kind, the vowel before the sheva, where the pair falls (inside
the stem, prefix into stem, stem into suffix), the stem's part of speech --
with new patterns first and ones in data/translit_reviewed.yaml (under
`bgdkpt`) folded to a line each; see translit_audit.py.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import translit as t  # noqa: E402
from translit_audit import (REVIEWED_DEFAULT, JoinedWord, group, joined_words,  # noqa: E402
                            load_reviewed, summary)

SOURCE_DEFAULT = Path("../macula-hebrew/WLC/tsv/macula-hebrew.tsv")
OUTPUT_DEFAULT = Path("output/bgdkpt_check.md")

BGDKPT = frozenset('בגדכפת')
VOWEL_NAMES = {
    '\u05B4': 'hiriq', '\u05B5': 'tsere', '\u05B6': 'segol', '\u05B7': 'patach',
    '\u05B8': 'qamats', '\u05B9': 'holam', '\u05BA': 'holam', '\u05BB': 'qubuts',
    '\u05C7': 'qamats-qatan', '\u05B1': 'hateph', '\u05B2': 'hateph', '\u05B3': 'hateph',
    '\u05B0': 'sheva',
}


def _vowel_before(chars: list, i: int) -> str:
    """Name of the vowel on the letter before position i (skipping a
    quiescent aleph), 'shureq' for vav + dagesh, or '-' at the word start."""
    for k in range(i - 1, -1, -1):
        if not t.is_hebrew(chars[k]):
            continue
        if t.is_quiescent_aleph(chars, k):
            continue
        marks = t.get_marks(chars, k)
        named = [VOWEL_NAMES[m] for m in marks if m in VOWEL_NAMES]
        if named:
            return named[0]
        if chars[k] == '\u05D5' and t.DAGESH in marks:
            return 'shureq'
        return 'none'
    return '-'


def _token_of(word: JoinedWord, index: int) -> int:
    """Which token of the word the character at `index` belongs to."""
    pos = 0
    for n, tok in enumerate(word.tokens):
        pos += len(tok)
        if index < pos:
            return n
    return len(word.tokens) - 1


def _region(word: JoinedWord, i: int, j: int) -> str:
    """Where a sheva (at i) and the next letter (at j) fall."""
    ti, tj, stem = _token_of(word, i), _token_of(word, j), word.stem_index
    if ti == tj == stem:
        return 'stem'
    if ti < stem and tj == stem:
        return 'prefix>stem'
    if ti == stem and tj > stem:
        return 'stem>suffix'
    return 'other'


def contradictions(word: JoinedWord) -> list[str]:
    """Pattern keys of every sheva in the word whose reading contradicts
    the next letter's dagesh lene (see the module docstring)."""
    chars = list(word.text)
    morph = word.morph
    stress = t.stress_positions(chars, t.is_penult_perfect(morph),
                                t.is_retracting_wayyiqtol(morph))
    own = stress - t.nesigah_positions(chars, stress, t.has_unstressed_final_ah(morph, chars))
    gadol = t.is_gadol_verb(morph)
    pos = (word.morphs[word.stem_index][:1] or '?') if word.morphs else '?'
    keys = []
    for i, c in enumerate(chars):
        if not t.is_hebrew(c) or t.SHEVA not in t.get_marks(chars, i):
            continue
        j = next((k for k in range(i + 1, len(chars)) if t.is_hebrew(chars[k])), None)
        if j is None or chars[j] not in BGDKPT:
            continue
        if any(x == t.MAQAF or x.isspace() for x in chars[i:j]):
            continue
        vocal = t.is_vocal_sheva(chars, i, gadol, own)
        dagesh = t.DAGESH in t.get_marks(chars, j)
        if vocal == dagesh:
            kind = 'vocal+dagesh' if vocal else 'silent+no-dagesh'
            doubled = ' doubled' if t.DAGESH in t.get_marks(chars, i) else ''
            keys.append(f"{kind} | after={_vowel_before(chars, i)}{doubled} | "
                        f"{_region(word, i, j)} | stem={pos}")
    return keys


def check(source_path: Path, output_path: Path, reviewed_path: Path = REVIEWED_DEFAULT) -> Path:
    """Write the pattern summary of every contradiction in the corpus.
    Returns the summary's path."""
    brill = t.make_transliterator('brill_simple', 'SIMPLE')
    flagged = []
    for w in joined_words(source_path, accents=False):
        keys = contradictions(w)
        if keys:
            line = f"{w.text}  `{brill(w.text, 'H', parsing=w.morph)}`  ×{w.occurrences}"
            flagged.extend((k, w.occurrences, line) for k in dict.fromkeys(keys))
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(summary('Sheva readings vs dagesh lene', group(flagged),
                                   load_reviewed(reviewed_path, 'bgdkpt')), encoding='utf-8')
    print(f"Pattern summary in {output_path}")
    return output_path


def main() -> None:
    """Command line: [source.tsv] [output.md]."""
    args = sys.argv[1:]
    source_path = Path(args[0]) if args else SOURCE_DEFAULT
    output_path = Path(args[1]) if len(args) > 1 else OUTPUT_DEFAULT
    check(source_path, output_path)


if __name__ == '__main__':
    main()
