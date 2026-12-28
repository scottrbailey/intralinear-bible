"""main.zip_outputs: --zip makes one archive per module, not one archive
holding the whole run."""

import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from main import build_writers, zip_outputs  # noqa: E402
from mode_settings import resolve_modes  # noqa: E402
from osis_writer import OSISWriter  # noqa: E402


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
    ("esword", "interlinear", "BFI.zip", ["BFI.bbli", "rmac.dcti"]),
    ("mysword", "reverse", "BRI.bbl.zip", ["BRI.bbl.mybible", "BRI.dct.mybible"]),
    ("mysword", "interlinear", "BFI.bbl.zip", ["BFI.bbl.mybible", "BFI.dct.mybible"]),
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
