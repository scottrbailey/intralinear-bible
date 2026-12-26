"""
utils/translit_snapshot.py

Snapshot Hebrew transliteration output for every unique token in the WLC,
so a refactor of translit.py can be checked by diffing before/after runs.

Usage:
    python utils/translit_snapshot.py [path/to/macula-hebrew.tsv] [output.tsv] [scheme ...]

Defaults (run from the repo root):
    source:  ../macula-hebrew/WLC/tsv/macula-hebrew.tsv
    output:  output/translit_snapshot.tsv
    schemes: every Hebrew scheme in translit.SCHEMES

Typical use:
    git checkout main   && python utils/translit_snapshot.py SRC before.tsv
    git checkout BRANCH && python utils/translit_snapshot.py SRC after.tsv
    diff before.tsv after.tsv

Output columns (TSV, sorted by token then scheme):
    token  scheme  output
Each token is transliterated with macula's morph as the parsing hint, as the
build does (see translit.hebrew_translit); a token whose morph changes the
result is listed as `token|morph`.
"""

import csv
import sys
from pathlib import Path

# Add parent dir so we can import translit
sys.path.insert(0, str(Path(__file__).parent.parent))
import translit

SOURCE_DEFAULT = Path("../macula-hebrew/WLC/tsv/macula-hebrew.tsv")
OUTPUT_DEFAULT = Path("output/translit_snapshot.tsv")


def _hint(morph: str, text: str = "") -> str:
    """The morph tag if the transliterator acts on it for this token, or ''."""
    acts = (translit.is_gadol_verb(morph) or translit.is_penult_perfect(morph)
            or translit.is_hophal(morph) or translit.is_short_imperfect(morph)
            or translit.has_unstressed_final_ah(morph, list(text)))
    return morph if acts else ""


def unique_tokens(source_path: Path) -> list[str]:
    """Return the sorted set of non-empty Hebrew `text` tokens in a macula
    TSV, each as `token|morph` where its morph changes the result."""
    csv.field_size_limit(10**9)
    tokens: set[str] = set()
    with source_path.open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            text = (row.get("text") or "").strip()
            if text:
                hint = _hint(row.get("morph") or "", text)
                tokens.add(f"{text}|{hint}" if hint else text)
    return sorted(tokens)


def snapshot(tokens: list[str], schemes: list[str]) -> list[tuple[str, str, str]]:
    """Transliterate each token under each scheme.

    An exception is recorded as the output (``!ERR <type>: <msg>``) rather
    than aborting, so a crash introduced by a refactor shows up in the diff.
    """
    rows: list[tuple[str, str, str]] = []
    for token in tokens:
        for scheme in schemes:
            text, _, morph = token.partition("|")
            try:
                out = translit.hebrew_translit(text, scheme, parsing=morph)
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
