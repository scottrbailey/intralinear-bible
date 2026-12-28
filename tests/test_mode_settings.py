"""Per-mode settings: config.yaml's shared blocks plus its "modes" block.
Regression: --format all built every module with one shared transliteration."""

import sqlite3
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "utils"))

import build_rmac_module  # noqa: E402
import import_lemma_table  # noqa: E402
from main import build_writers, writer_abbreviation, writer_modes  # noqa: E402
from mode_settings import MODES, resolve_modes  # noqa: E402
from verse_formatter import (ESwordReverseInterlinearFormatter,  # noqa: E402
                             MySwordForwardInterlinearFormatter,
                             MySwordReverseInterlinearFormatter)

CONFIG = {
    "transliteration": {"hebrew": "sbl_simple", "greek": "SIMPLE"},
    "output": {"dir": "output", "headers": 1, "notes": 1, "xref": 1, "red_letter": 1},
    "modes": {"reverse": {"transliteration": {"hebrew": None}, "output": {"xref": 0}}},
}


class TestResolve:

    def test_mode_overrides_only_what_it_lists(self) -> None:
        modes = resolve_modes(CONFIG)
        assert modes["reverse"].transliteration["hebrew"] is None
        assert modes["reverse"].transliteration["greek"] == "SIMPLE"
        assert modes["reverse"].output == {"headers": 1, "notes": 1, "xref": 0, "red_letter": 1}
        assert modes["intralinear"].transliteration["hebrew"] == "sbl_simple"
        assert modes["intralinear"].output["xref"] == 1

    @pytest.mark.parametrize("modes", [None, {}, {"reverse": None},
                                       {"reverse": {"transliteration": None}}])
    def test_no_differences(self, modes: dict | None) -> None:
        resolved = resolve_modes({**CONFIG, "modes": modes})
        assert set(resolved) == set(MODES)
        assert len({str(s) for s in resolved.values()}) == 1

    def test_defaults_without_any_blocks(self) -> None:
        assert resolve_modes({})["reverse"].transliteration["hebrew"] == "brill_simple"

    @pytest.mark.parametrize("config,message", [
        ({"modes": {"revrese": {}}}, "revrese"),
        ({"modes": {"L1": {}}}, "share 'intralinear'"),
        ({"modes": {"BTB-L3": {}}}, "share 'intralinear'"),
        ({"modes": {"reverse": {"translit": {}}}}, "modes.reverse: translit"),
        ({"modes": {"reverse": {"transliteration": {"hebrw": None}}}}, "hebrw"),
        ({"modes": {"reverse": {"output": {"dir": "x"}}}}, "modes.reverse.output: dir"),
        ({"modes": {"reverse": "sbl_simple"}}, "must be a block"),
        ({"transliteration": {"greeek": None}}, "greeek"),
    ])
    def test_mistakes_stop_the_build(self, config: dict, message: str) -> None:
        with pytest.raises(ValueError, match=message):
            resolve_modes(config)

    def test_config_yaml_gives_bri_the_btb_transliteration(self) -> None:
        config = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))
        modes = resolve_modes(config)
        assert modes["reverse"].transliteration == modes["intralinear"].transliteration
        settings = modes["reverse"].transliterator()
        assert settings("אֱלֹהִים", "H", provided="’ĕ·lō·hîm") == "e·lo·hím"
        assert settings("ἐγέννησεν", "G", provided="egennēsen") == "e·ge\u0301n·ne·sen"

    def test_config_yaml_gives_bfi_the_source_transliteration(self) -> None:
        config = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))
        settings = resolve_modes(config)["interlinear"].transliterator()
        assert settings("אֱלֹהִים", "H", provided="’ĕ·lō·hîm") == "’ĕ·lō·hîm"
        assert settings("ἐγέννησεν", "G", provided="egennēsen") == "e·gen·nē·sen"


class TestWriters:

    def test_all_uses_each_modules_own_mode(self) -> None:
        writers = build_writers("all", None, resolve_modes(CONFIG), "1.0")
        assert {writer_abbreviation(w) for w in writers} == {"BTB-L1", "BTB-L2", "BTB-L3", "BRI+"}
        for writer in writers:
            is_bri = writer_abbreviation(writer) == "BRI+"
            word = writer.profile.transliterate("אֱלֹהִים", "H", provided="PROVIDED")
            assert (word == "PROVIDED") is is_bri
            assert writer.xref == (0 if is_bri else 1)

    @pytest.mark.parametrize("fmt", ["esword", "mysword", "mybible", "osis", "all"])
    @pytest.mark.parametrize("mode", [None, "all", "intralinear", "L1", "L2", "L3", "reverse", "interlinear"])
    def test_writer_modes_are_all_real_modes(self, fmt: str, mode: str | None) -> None:
        assert set(writer_modes(fmt, mode)) <= set(MODES)
        assert build_writers(fmt, mode, resolve_modes(CONFIG), "1.0")

    def test_lemma_table_uses_the_intralinear_settings(self, tmp_path: Path,
                                                       monkeypatch: pytest.MonkeyPatch) -> None:
        path = tmp_path / "config.yaml"
        path.write_text("transliteration: {hebrew: null}\n"
                        "modes: {intralinear: {transliteration: {hebrew: brill_simple}}}\n")
        monkeypatch.setattr(import_lemma_table, "CONFIG_PATH", path)
        assert import_lemma_table._load_transliterate_config()("אָב", "H") == "av"


class TestNames:

    @pytest.mark.parametrize("cls,filename", [
        (ESwordReverseInterlinearFormatter, "BRI.bbli"),
        (MySwordReverseInterlinearFormatter, "BRI.bbl.mybible"),
    ])
    def test_plus_only_in_the_abbreviation(self, cls: type, filename: str) -> None:
        assert cls.abbreviation == "BRI+"
        assert cls.file_stem() + cls.file_extension == filename

    def test_dictionaries(self, tmp_path: Path) -> None:
        esword, *mysword = build_rmac_module.build_modules(tmp_path / "new")
        assert esword.name == "rmac.dcti"
        assert [path.name for path in mysword] == ["BRI.dct.mybible", "BFI.dct.mybible"]
        with sqlite3.connect(esword) as db:
            assert db.execute("SELECT Abbreviation FROM Details").fetchall() == [("RMAC",)]
            count = db.execute("SELECT COUNT(*) FROM Dictionary").fetchone()
        for path, bible in zip(mysword, (MySwordReverseInterlinearFormatter,
                                         MySwordForwardInterlinearFormatter)):
            with sqlite3.connect(path) as db:
                assert db.execute("SELECT title, abbreviation, morphology FROM Details").fetchall() == [
                    (f"{bible.module_name} - Morphology Codes", bible.abbreviation, 1)]
                assert db.execute("SELECT COUNT(*) FROM dictionary").fetchone() == count
