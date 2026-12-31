"""main.zip_outputs: --zip makes one archive per module, not one archive
holding the whole run."""

import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import mysword_writer  # noqa: E402
from main import build_writers, zip_outputs  # noqa: E402
from mode_settings import resolve_modes  # noqa: E402
from osis_writer import OSISWriter  # noqa: E402


GRAMMARS = ['HebrewGrammar.bok.mybible', 'GreekGrammar.bok.mybible']


@pytest.fixture(autouse=True)
def grammar_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """An empty folder in place of local/, whatever this computer has there."""
    folder = tmp_path / 'local'
    folder.mkdir()
    monkeypatch.setattr(mysword_writer, 'GRAMMAR_DIR', folder)
    return folder


def test_one_zip_per_file(tmp_path: Path) -> None:
    files = [tmp_path / 'BTB-L1.bbli', tmp_path / 'BTB-L1.bbl.mybible',
             tmp_path / 'BTB-L1.osis.xml', tmp_path / 'BRI.bbli']
    writers = []
    for f in files:
        f.write_bytes(f.name.encode())
        writers.append(OSISWriter())    # any writer: names come from BibleWriter
        writers[-1].output_path = f
    zips = zip_outputs(writers)
    assert [z.name for z in zips] == ['BTB-L1.zip', 'BTB-L1.bbl.zip',
                                      'BTB-L1.osis.zip', 'BRI.zip']
    for f, z in zip(files, zips):
        with zipfile.ZipFile(z) as zf:
            assert zf.namelist() == [f.name]
            assert zf.read(f.name) == f.name.encode()


@pytest.mark.parametrize("fmt,mode,archive,contents", [
    ("esword", "reverse", "BRI.zip", ["BRI.bbli", "rmac.dcti"]),
    ("esword", "forward", "BFI.zip", ["BFI.bbli", "rmac.dcti"]),
    ("mysword", "reverse", "BRI.bbl.zip", ["BRI.bbl.mybible", "BRI.dct.mybible"]),
    ("mysword", "forward", "BFI.bbl.zip", ["BFI.bbl.mybible", "BFI.dct.mybible"]),
    ("mysword", "L1", "BTB-L1.bbl.zip", ["BTB-L1.bbl.mybible"]),   # no morphology codes
])
def test_interlinears_come_with_their_dictionary(tmp_path: Path, fmt: str, mode: str,
                                                 archive: str, contents: list[str]) -> None:
    writers = build_writers(fmt, mode, resolve_modes({}), "1.0")
    for writer in writers:
        writer.open(tmp_path)
        writer.write()
    [path] = zip_outputs(writers)
    assert path.name == archive
    with zipfile.ZipFile(path) as zf:
        assert zf.namelist() == contents
        assert all(zf.read(name) for name in contents)


def zip_contents(tmp_path: Path, fmt: str, mode: str) -> dict[str, list[str]]:
    """Build a format's empty modules and zip them; the files in each archive."""
    writers = build_writers(fmt, mode, resolve_modes({}), "1.0")
    for writer in writers:
        writer.open(tmp_path / fmt)
        writer.write()
    contents = {}
    for path in zip_outputs(writers):
        with zipfile.ZipFile(path) as zf:
            contents[path.name] = zf.namelist()
    return contents


def test_mysword_interlinears_come_with_the_grammars(
        tmp_path: Path, grammar_dir: Path, capsys: pytest.CaptureFixture[str]) -> None:
    for name in GRAMMARS:
        (grammar_dir / name).write_text(name)
    zips = zip_contents(tmp_path, 'mysword', 'all')
    assert zips['BRI.bbl.zip'] == ['BRI.bbl.mybible', 'BRI.dct.mybible', *GRAMMARS]
    assert zips['BFI.bbl.zip'] == ['BFI.bbl.mybible', 'BFI.dct.mybible', *GRAMMARS]
    assert zips['BTB-L1.bbl.zip'] == ['BTB-L1.bbl.mybible']
    assert 'WARNING' not in capsys.readouterr().out
    # No other app has these books
    assert zip_contents(tmp_path, 'esword', 'reverse') == {'BRI.zip': ['BRI.bbli', 'rmac.dcti']}


def test_a_missing_grammar_is_only_a_warning(
        tmp_path: Path, grammar_dir: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (grammar_dir / GRAMMARS[0]).write_text('x')
    zips = zip_contents(tmp_path, 'mysword', 'interlinear')
    assert [files[2:] for files in zips.values()] == [GRAMMARS[:1]] * 2
    warnings = [line for line in capsys.readouterr().out.splitlines() if 'WARNING' in line]
    assert len(warnings) == 1 and GRAMMARS[1] in warnings[0]
