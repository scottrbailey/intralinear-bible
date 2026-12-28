"""Tests for main.py's choice of modules (--format, --mode) and --sample."""

import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'utils'))

import import_bsb_table as importer  # noqa: E402
import main  # noqa: E402
from main import plan_builds  # noqa: E402

BTB = {'BTB-L1', 'BTB-L2', 'BTB-L3'}


@pytest.mark.parametrize('fmt,mode,expected', [
    # Without --mode
    ('esword', None, [('esword', 'intralinear')]),
    ('mybible', None, [('mybible', 'reverse')]),
    ('all', None, [('esword', 'intralinear'), ('esword', 'reverse'),
                   ('mysword', 'intralinear'), ('mysword', 'reverse'), ('mybible', 'reverse')]),
    # Every mode the format has
    ('mysword', 'all', [('mysword', 'intralinear'), ('mysword', 'reverse'), ('mysword', 'interlinear')]),
    ('mybible', 'all', [('mybible', 'reverse'), ('mybible', 'interlinear')]),
    ('osis', 'all', [('osis', 'intralinear')]),
    # One mode for every format that has it
    ('all', 'interlinear', [('esword', 'interlinear'), ('mysword', 'interlinear'), ('mybible', 'interlinear')]),
    ('all', 'L2', [('esword', 'L2'), ('mysword', 'L2')]),
    # A single format falls back to what it has
    ('mybible', 'L1', [('mybible', 'reverse')]),
])
def test_plan_builds(fmt: str, mode: str | None, expected: list[tuple[str, str]]) -> None:
    assert plan_builds(fmt, mode) == expected


def test_everything_is_every_mode_of_every_app_but_not_osis() -> None:
    builds = plan_builds('all', 'all')
    assert len(builds) == len(set(builds)) == 8
    assert 'osis' not in {fmt for fmt, _ in builds}


def run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *args: str) -> set[str]:
    """Run main.py on the sample tables; the names of the files in its output."""
    db, out = tmp_path / 't.db', tmp_path / 'out'
    if not db.exists():
        importer.import_bsb_table(ROOT / 'data' / 'sample' / 'bsb_tables.tsv', db)
    config = tmp_path / 'config.yaml'
    config.write_text(yaml.safe_dump({
        'version': '1.0', 'translation': 'BSB', 'table_db': str(db), 'output': {'dir': str(out)}}))
    monkeypatch.setattr(sys, 'argv', ['main.py', str(config), *args])
    main.main()
    return {path.name for path in out.iterdir()}


def test_both_directions_in_one_run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    assert run(tmp_path, monkeypatch, '--format', 'mysword', '--mode', 'all') == {
        f'{name}.bbl.mybible' for name in BTB | {'BRI', 'BFI'}}


def test_html_samples_only_on_request(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    assert run(tmp_path, monkeypatch, '--mode', 'rev') == {'BRI.bbli'}
    assert run(tmp_path, monkeypatch, '--mode', 'rev', '--sample') == {'BRI.bbli', 'sample_esword_BRI.html'}
