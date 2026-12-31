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
    # Every mode the format has
    ('mysword', 'all', [('mysword', 'intralinear'), ('mysword', 'reverse'), ('mysword', 'forward')]),
    ('mybible', 'all', [('mybible', 'reverse'), ('mybible', 'forward')]),
    ('osis', 'all', [('osis', 'intralinear')]),
    # One mode for every format that has it
    ('all', 'forward', [('esword', 'forward'), ('mysword', 'forward'), ('mybible', 'forward')]),
    ('all', 'interlinear', [('esword', 'reverse'), ('esword', 'forward'), ('mysword', 'reverse'),
                            ('mysword', 'forward'), ('mybible', 'reverse'), ('mybible', 'forward')]),
    ('all', 'L2', [('esword', 'L2'), ('mysword', 'L2')]),
    # A single format falls back to what it has
    ('mybible', 'L1', [('mybible', 'reverse')]),
    ('osis', 'interlinear', [('osis', 'intralinear')]),
])
def test_plan_builds(fmt: str, mode: str | None, expected: list[tuple[str, str]]) -> None:
    assert plan_builds(fmt, mode) == expected


@pytest.mark.parametrize('mode', [None, 'all'])
def test_everything_is_every_mode_of_every_app_but_not_osis(mode: str | None) -> None:
    builds = plan_builds('all', mode)
    assert len(builds) == len(set(builds)) == 8
    assert 'osis' not in {fmt for fmt, _ in builds}


def run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *args: str) -> set[str]:
    """Run main.py on the sample tables; the files it leaves in its output folder."""
    db, out = tmp_path / 't.db', tmp_path / 'out'
    if not db.exists():
        importer.import_bsb_table(ROOT / 'data' / 'sample' / 'bsb_tables.tsv', db)
    config = tmp_path / 'config.yaml'
    config.write_text(yaml.safe_dump({
        'version': '1.0', 'translation': 'BSB', 'table_db': str(db), 'output': {'dir': str(out)}}))
    monkeypatch.setattr(sys, 'argv', ['main.py', str(config), *args])
    main.main()
    return {path.relative_to(out).as_posix() for path in out.rglob('*') if path.is_file()}


def test_both_directions_in_one_run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    assert run(tmp_path, monkeypatch, '--format', 'mysword', '--mode', 'all') == {
        f'mysword/{name}.bbl.mybible' for name in BTB | {'BRI', 'BFI'}}


def test_html_samples_only_on_request(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    assert run(tmp_path, monkeypatch, '--mode', 'rev') == {'esword/BRI.bbli'}
    assert run(tmp_path, monkeypatch, '--mode', 'rev', '--sample') == {
        'esword/BRI.bbli', 'esword/sample_esword_BRI.html'}


@pytest.mark.parametrize('name,mode', [
    ('fwd', 'forward'), ('rev', 'reverse'), ('inter', 'interlinear'), ('interlinear', 'interlinear')])
def test_mode_short_names(name: str, mode: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, 'argv', ['main.py', '--mode', name])
    assert main.parse_args().render_mode == mode


def test_interlinear_builds_both_directions(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    assert run(tmp_path, monkeypatch, '--format', 'mysword', '--mode', 'interlinear') == {
        'mysword/BRI.bbl.mybible', 'mysword/BFI.bbl.mybible'}


def test_each_format_has_its_own_folder(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    files = run(tmp_path, monkeypatch, '--format', 'all', '--mode', 'rev', '--zip')
    assert files == {
        'esword/BRI.bbli', 'esword/rmac.dcti', 'esword/BRI.zip',
        'mysword/BRI.bbl.mybible', 'mysword/BRI.dct.mybible', 'mysword/BRI.bbl.zip',
        'mybible/BRI+.SQLite3', 'mybible/BRI.mybible.zip'} | {
            file for file in files if file.endswith('.commentaries.SQLite3')}


def test_zipping_one_format_leaves_the_others_alone(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    files = run(tmp_path, monkeypatch, '--format', 'mysword', '--mode', 'rev', '--zip')
    assert {file.split('/')[0] for file in files} == {'mysword'}
    assert 'osis/BSBi.osis.xml' in run(tmp_path, monkeypatch, '--format', 'osis')
