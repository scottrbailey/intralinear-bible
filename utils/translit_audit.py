"""
utils/translit_audit.py

Shared pieces for the corpus audits (compare_translit.py --joined,
check_bgdkpt.py): macula's tokens joined back into whole words, and a
summary that groups flagged words by pattern so a whole class of error
shows up as one line.

A pattern already looked at goes in the reviewed list
(data/translit_reviewed.yaml) under its check, with a verdict and the
occurrence count at review time:

    compare:
      "prefix=C | suffix=- | syllables":
        verdict: "fixed: sheva after shureq (a41e85b)"
        count: 4636

The summary then lists new patterns first, folds reviewed ones into one
line each, and marks a reviewed pattern GREW when its count has risen by
more than a quarter (plus ten): a regression hiding inside a class we
already know.
"""

import csv
import unicodedata
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

import yaml

MAQAF = '\u05BE'
REVIEWED_DEFAULT = Path(__file__).resolve().parent.parent / "data" / "translit_reviewed.yaml"
EXAMPLES = 3
SMALL = 10   # new patterns with fewer occurrences are listed a line each


@dataclass
class JoinedWord:
    """A whole word as the modules show it: macula's tokens joined on an
    empty `after`, with a following maqaf put back."""
    text: str                    # the joined word
    morphs: list[str]            # one macula morph per token
    tokens: list[str]            # the tokens' texts, in order (maqaf not included)
    occurrences: int = 1

    @property
    def morph(self) -> str:
        """The tokens' morphs joined with spaces: the parsing hint."""
        return ' '.join(self.morphs)

    @property
    def stem_index(self) -> int:
        """Index of the stem token: the last one that isn't a suffix (S...)."""
        for k in range(len(self.morphs) - 1, -1, -1):
            if not self.morphs[k].startswith('S'):
                return k
        return 0

    @property
    def prefixes(self) -> str:
        """macula codes of the tokens before the stem ('C R'), or '-'."""
        return ' '.join(self.morphs[:self.stem_index]) or '-'

    @property
    def suffix(self) -> str:
        """Kind of suffix after the stem: Sp (pronominal), Sd, Sh..., or '-'."""
        rest = self.morphs[self.stem_index + 1:]
        return ' '.join(m[:2] for m in rest) or '-'


def strip_accents(text: str) -> str:
    """The word without cantillation or meteg (U+0591-05AF, U+05BD), NFC."""
    return unicodedata.normalize('NFC', ''.join(
        c for c in unicodedata.normalize('NFD', text)
        if not (0x0591 <= ord(c) <= 0x05AF or c == '\u05BD')))


def joined_words(source_path: Path, accents: bool = True) -> list[JoinedWord]:
    """Every distinct whole word (and morph) in a macula TSV, with its
    occurrence count. accents=False merges words that differ only in
    cantillation or meteg, keeping the first spelling met."""
    csv.field_size_limit(10**9)
    words: dict[tuple[str, str], JoinedWord] = {}
    tokens: list[str] = []
    morphs: list[str] = []
    with open(source_path, encoding='utf-8', newline='') as f:
        for row in csv.DictReader(f, delimiter='\t'):
            tokens.append(row.get('text') or '')
            morphs.append(row.get('morph') or '')
            after = row.get('after') or ''
            if after == '':
                continue
            text = ''.join(tokens) + (MAQAF if after.startswith(MAQAF) else '')
            key = (text if accents else strip_accents(text), ' '.join(morphs))
            if key in words:
                words[key].occurrences += 1
            else:
                words[key] = JoinedWord(text, morphs, tokens)
            tokens, morphs = [], []
    return list(words.values())


@dataclass
class Pattern:
    """Flagged words sharing one pattern key."""
    key: str
    occurrences: int = 0
    words: int = 0
    examples: list[str] = field(default_factory=list)


def group(flagged: list[tuple[str, int, str]]) -> list[Pattern]:
    """(key, occurrences, example line) items -> patterns, most occurrences
    first; each keeps the examples of its most frequent words."""
    by_key: dict[str, Pattern] = {}
    items = defaultdict(list)
    for key, n, line in flagged:
        p = by_key.setdefault(key, Pattern(key))
        p.occurrences += n
        p.words += 1
        items[key].append((n, line))
    for key, p in by_key.items():
        p.examples = [line for _, line in sorted(items[key], key=lambda x: -x[0])[:EXAMPLES]]
    return sorted(by_key.values(), key=lambda p: -p.occurrences)


def load_reviewed(path: Path, check: str) -> dict[str, dict]:
    """{pattern key: {verdict, count}} for one check from the reviewed list;
    empty if the file or the check is missing."""
    if not path.exists():
        return {}
    data = yaml.safe_load(path.read_text(encoding='utf-8')) or {}
    return data.get(check) or {}


def grew(now: int, then: int) -> bool:
    """True if a reviewed pattern's count rose by more than a quarter plus ten."""
    return now > then * 1.25 + 10


def summary(title: str, patterns: list[Pattern], reviewed: dict[str, dict]) -> str:
    """Markdown summary: new patterns (and reviewed ones that GREW) in full,
    then reviewed ones one line each."""
    new = [p for p in patterns if p.key not in reviewed]
    old = [p for p in patterns if p.key in reviewed]
    grown = [p for p in old if grew(p.occurrences, int(reviewed[p.key].get('count') or 0))]
    lines = [f"# {title}", "",
             f"{sum(p.occurrences for p in patterns):,} flagged occurrences in "
             f"{len(patterns)} patterns: {len(new)} new, {len(old)} reviewed"
             f"{f', {len(grown)} grew' if grown else ''}.", ""]

    def full(p: Pattern, note: str = '') -> None:
        lines.append(f"## `{p.key}`{note}")
        lines.append(f"{p.occurrences:,} occurrences, {p.words:,} words")
        lines.extend(f"- {e}" for e in p.examples)
        lines.append("")

    if grown:
        lines.append("## Reviewed patterns that GREW")
        lines.append("")
        for p in grown:
            r = reviewed[p.key]
            full(p, f" (GREW from {int(r.get('count') or 0):,}; was: {r.get('verdict', '')})")
    big = [p for p in new if p.occurrences >= SMALL]
    small = [p for p in new if p.occurrences < SMALL]
    if big:
        lines.append("## New patterns")
        lines.append("")
        for p in big:
            full(p)
    if small:
        lines.append(f"## New patterns under {SMALL} occurrences")
        lines.append("")
        for p in small:
            lines.append(f"- `{p.key}`: {p.occurrences} — {p.examples[0] if p.examples else ''}")
        lines.append("")
    if old:
        lines.append("## Reviewed")
        lines.append("")
        for p in old:
            r = reviewed[p.key]
            lines.append(f"- `{p.key}`: {p.occurrences:,} (reviewed at "
                         f"{int(r.get('count') or 0):,}) {r.get('verdict', '')}")
        lines.append("")
    return '\n'.join(lines)
