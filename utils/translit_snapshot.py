"""
utils/translit_snapshot.py

Snapshot Hebrew transliteration output for every unique token in the WLC,
so a refactor of translit.py can be checked by diffing before/after runs.

Usage:
    python utils/translit_snapshot.py [path/to/macula-hebrew.tsv] [output.tsv] [scheme ...]

Defaults:
    source:  ../macula-hebrew/WLC/tsv/macula-hebrew.tsv
    output:  ../output/translit_snapshot.tsv
    schemes: every Hebrew scheme in translit.SCHEMES

Typical use:
    git checkout main   && python utils/translit_snapshot.py SRC before.tsv
    git checkout BRANCH && python utils/translit_snapshot.py SRC after.tsv
    diff before.tsv after.tsv

Output columns (TSV, sorted by token then scheme):
    token  scheme  output
A token that macula tags as a gadol verb form is transliterated with that hint
(see translit.is_gadol_verb) and listed as `token|gadol-verb`.
"""

import csv
import sys
from pathlib import Path

# Add parent dir so we can import translit
sys.path.insert(0, str(Path(__file__).parent.parent))
import translit

SOURCE_DEFAULT = Path("../macula-hebrew/WLC/tsv/macula-hebrew.tsv")
OUTPUT_DEFAULT = Path("../output/translit_snapshot.tsv")


GADOL_VERB_SUFFIX = "|gadol-verb"


def unique_tokens(source_path: Path) -> list[str]:
    """Return the sorted set of non-empty Hebrew `text` tokens in a macula
    TSV, each suffixed with GADOL_VERB_SUFFIX where its morph says so."""
    csv.field_size_limit(10**9)
    tokens: set[str] = set()
    with source_path.open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            text = (row.get("text") or "").strip()
            if text:
                qal = translit.is_gadol_verb(row.get("morph") or "")
                tokens.add(text + (GADOL_VERB_SUFFIX if qal else ""))
    return sorted(tokens)


def snapshot(tokens: list[str], schemes: list[str]) -> list[tuple[str, str, str]]:
    """Transliterate each token under each scheme.

    An exception is recorded as the output (``!ERR <type>: <msg>``) rather
    than aborting, so a crash introduced by a refactor shows up in the diff.
    """
    rows: list[tuple[str, str, str]] = []
    for token in tokens:
        for scheme in schemes:
            text = token.removesuffix(GADOL_VERB_SUFFIX)
            try:
                out = translit.hebrew_translit(text, scheme,
                                               gadol_verb=text != token)
            except Exception as e:  # noqa: BLE001 — report, don't abort
                out = f"!ERR {type(e).__name__}: {e}"
            rows.append((token, scheme, out))
    return rows


def main() -> None:
    source_path = Path(sys.argv[1]) if len(sys.argv) > 1 else SOURCE_DEFAULT
    output_path = Path(sys.argv[2]) if len(sys.argv) > 2 else OUTPUT_DEFAULT
    schemes     = sys.argv[3:] or list(translit.SCHEMES)

    tokens = unique_tokens(source_path)
    rows   = snapshot(tokens, schemes)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, delimiter="\t", lineterminator="\n")
        writer.writerows(rows)

    errors = sum(1 for _, _, out in rows if out.startswith("!ERR"))
    print(f"{len(tokens)} tokens x {len(schemes)} schemes -> {output_path}"
          f"  ({errors} errors)")


if __name__ == "__main__":
    main()
