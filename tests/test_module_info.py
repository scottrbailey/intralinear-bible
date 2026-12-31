"""Tests for the modules' "about" page (VerseFormatter.module_info and
data/module_info/*.html), shown in e-Sword's Details.Information and
MySword's Details.Comments."""

import re
from pathlib import Path

import pytest

import verse_formatter.base as base
from verse_formatter import (ESwordForwardInterlinearFormatter, ESwordLemmaDetailFormatter, ESwordLemmaFormatter,
                             ESwordReverseInterlinearFormatter, ESwordScriptFormatter,
                             MySwordLemmaDetailFormatter, MySwordLemmaFormatter,
                             MyBibleForwardInterlinearFormatter,
                             MyBibleReverseInterlinearFormatter,
                             MySwordForwardInterlinearFormatter,
                             MySwordReverseInterlinearFormatter, MySwordScriptFormatter)
from verse_formatter.intralinear import L1_DESCRIPTION, L2_DESCRIPTION, L3_DESCRIPTION

BIBLE_FORMATTERS = [
    ESwordLemmaFormatter, ESwordLemmaDetailFormatter, ESwordScriptFormatter,
    ESwordReverseInterlinearFormatter,
    MySwordLemmaFormatter, MySwordLemmaDetailFormatter, MySwordScriptFormatter,
    MySwordReverseInterlinearFormatter, MyBibleReverseInterlinearFormatter,
    MyBibleForwardInterlinearFormatter,
    ESwordForwardInterlinearFormatter, MySwordForwardInterlinearFormatter,
]

# Basic HTML only: what both apps' info screens render reliably.
ALLOWED_TAGS = {'h1', 'h2', 'h3', 'p', 'b', 'i', 'ul', 'li', 'a', 'br'}


@pytest.mark.parametrize("cls", BIBLE_FORMATTERS, ids=lambda c: c.__name__)
def test_every_bible_module_has_an_info_page(cls) -> None:
    info = cls(lambda *a, **k: '').module_info("9.9.9")
    assert info != cls.description
    assert cls.module_name in info
    assert "Version 9.9.9" in info
    assert "{{" not in info
    assert "CC BY-SA 4.0" in info


@pytest.mark.parametrize("cls,level", [
    (ESwordLemmaFormatter, L1_DESCRIPTION), (MySwordLemmaFormatter, L1_DESCRIPTION),
    (ESwordLemmaDetailFormatter, L2_DESCRIPTION), (MySwordLemmaDetailFormatter, L2_DESCRIPTION),
    (ESwordScriptFormatter, L3_DESCRIPTION), (MySwordScriptFormatter, L3_DESCRIPTION),
], ids=lambda x: getattr(x, '__name__', ''))
def test_btb_levels_share_one_page_with_their_own_paragraph(cls, level: str) -> None:
    info = cls(lambda *a, **k: '').module_info("1.0")
    assert level in info
    others = {L1_DESCRIPTION, L2_DESCRIPTION, L3_DESCRIPTION} - {level}
    assert not any(o in info for o in others)


@pytest.mark.parametrize("path", sorted(base.MODULE_INFO_DIR.glob("*.html")), ids=lambda p: p.name)
def test_info_pages_use_basic_html_only(path: Path) -> None:
    tags = {t.lower() for t in re.findall(r'</?\s*([a-zA-Z0-9]+)', path.read_text(encoding='utf-8'))}
    assert tags <= ALLOWED_TAGS, tags - ALLOWED_TAGS
    assert 'style=' not in path.read_text(encoding='utf-8').lower()


class _Stub(ESwordLemmaFormatter):
    module_name = "Stub Module"
    abbreviation = "STUB"
    level_description = "<p>level</p>"


def test_placeholders_filled(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / "stub.html").write_text(
        "{{module_name}}|{{abbreviation}}|{{version}}|{{level_description}}", encoding="utf-8")
    monkeypatch.setattr(base, "MODULE_INFO_DIR", tmp_path)
    monkeypatch.setattr(_Stub, "info_file", "stub.html")
    assert _Stub(lambda *a, **k: '').module_info("2.0") == "Stub Module|STUB|2.0|<p>level</p>"


def test_unknown_placeholder_raises(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / "stub.html").write_text("{{vresion}}", encoding="utf-8")
    monkeypatch.setattr(base, "MODULE_INFO_DIR", tmp_path)
    monkeypatch.setattr(_Stub, "info_file", "stub.html")
    with pytest.raises(ValueError, match="vresion"):
        _Stub(lambda *a, **k: '').module_info("2.0")


def test_falls_back_to_description(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(base, "MODULE_INFO_DIR", tmp_path)          # file missing
    assert _Stub(lambda *a, **k: '').module_info("2.0") == _Stub.description
    monkeypatch.setattr(_Stub, "info_file", "")                       # no file named
    assert _Stub(lambda *a, **k: '').module_info("2.0") == _Stub.description
