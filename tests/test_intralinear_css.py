"""Regression: on L2, a word whose helper line was suppressed (a bare space
in `rt`) sat a few pixels lower than its neighbours with a helper, because
`rt` only had a min-height and a real helper's glyphs grew the box. `rt`
now has a fixed height, so every block is the same height."""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from verse_formatter import intralinear  # noqa: E402


def _rule(css: str, selector: str) -> str:
    """The declarations of the first rule for `selector` in `css`."""
    m = re.search(re.escape(selector) + r'\s*\{([^}]*)\}', css)
    assert m, f"no rule for {selector!r}"
    return m.group(1)


def test_rt_has_fixed_height() -> None:
    decls = _rule(intralinear._INTRALINEAR_CSS, 'ruby rt')
    assert re.search(r'(?<!-)\bheight:\s*[\d.]+em', decls), decls
    assert 'min-height' not in decls


def test_ilb_stays_vertically_middle() -> None:
    assert 'vertical-align:middle' in _rule(intralinear._INTRALINEAR_CSS, '.ilb')
