"""main.zip_outputs: --zip makes one archive per module, not one archive
holding the whole run."""

import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from main import zip_outputs  # noqa: E402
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
