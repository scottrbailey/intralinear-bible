"""
verse_formatter package

VerseFormatter: combines module metadata (abbreviation, file name, CSS, VerseRules)
with verse rendering logic. One concrete formatter per output target x verse mode.

Organized by what you're actually editing at once, not by platform:
  base.py                -- VerseFormatter ABC, shared cross-ref/header/text
                             helpers, per-app xref+red-letter mixins.
                             Rarely touched.
  intralinear.py          -- BTB-L1/L2/L3: e-Sword and MySword formatters +
                             CSS, side by side (edited together to keep them
                             matched).
  reverse_interlinear.py  -- BRI+: e-Sword and MySword formatters + CSS,
                             same reasoning; plus MyBible's (no CSS).
  forward_interlinear.py  -- ROUGH DRAFT, layout/CSS not settled yet (see
                             its module docstring) -- e-Sword, MySword
                             and MyBible (OT, NT) formatters for TableComposer's
                             SOURCE_TO_TARGET direction.

This __init__ re-exports the full public surface so callers keep using
`from verse_formatter import X` exactly as before the package split.
"""

from .base import (
    VerseFormatter,
    Reference,
    parse_reference,
    parse_headers,
    MODULE_DESCRIPTION,
    ABBREV_TO_BOOK_NUM,
    MYBIBLE_BOOKS,
)
from .intralinear import (
    ESwordLemmaFormatter,
    ESwordLemmaDetailFormatter,
    ESwordScriptFormatter,
    MySwordLemmaFormatter,
    MySwordLemmaDetailFormatter,
    MySwordScriptFormatter,
)
from .reverse_interlinear import (
    ESwordReverseInterlinearFormatter,
    MySwordReverseInterlinearFormatter,
    MyBibleReverseInterlinearFormatter,
    mybible_morph_key,
)
from .forward_interlinear import (
    MyBibleForwardInterlinearNTFormatter,
    MyBibleForwardInterlinearOTFormatter,
    ESwordForwardInterlinearFormatter,
    MySwordForwardInterlinearFormatter,
)

__all__ = [
    'VerseFormatter',
    'Reference',
    'parse_reference',
    'parse_headers',
    'MODULE_DESCRIPTION',
    'ABBREV_TO_BOOK_NUM',
    'MYBIBLE_BOOKS',
    'ESwordLemmaFormatter',
    'ESwordLemmaDetailFormatter',
    'ESwordScriptFormatter',
    'MySwordLemmaFormatter',
    'MySwordLemmaDetailFormatter',
    'MySwordScriptFormatter',
    'ESwordReverseInterlinearFormatter',
    'MySwordReverseInterlinearFormatter',
    'MyBibleReverseInterlinearFormatter',
    'mybible_morph_key',
    'ESwordForwardInterlinearFormatter',
    'MySwordForwardInterlinearFormatter',
    'MyBibleForwardInterlinearNTFormatter',
    'MyBibleForwardInterlinearOTFormatter',
]
