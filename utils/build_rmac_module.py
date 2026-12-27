"""
Build the morphology dictionaries that go with the reverse interlinear, from
data/rmac.json plus the Hebrew codes in hebrew_morph.py:

    output/rmac.dcti        e-Sword: it only looks in a dictionary called RMAC
    output/BRI.dct.mybible  MySword: named after its Bible module, so it
                            installs beside any RMAC the reader already has

Release them with the Bible modules built from the same code.
Usage: python utils/build_rmac_module.py
"""
import sqlite3
import json
import datetime as dt
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from hebrew_morph import build_dictionary  # noqa: E402
from verse_formatter import MySwordReverseInterlinearFormatter  # noqa: E402

MODULE_NAME='Robinson\'s Morphological Analysis Codes - Extended'
MODULE_ABBREV='RMAC'
MODULE_VERSION='1.4'
MODULE_CREATOR='Costas Stergiou (root@theword.gr), Rúbio Terra (rubio.terra@gmail.com)'
MODULE_DESCRIPTION='''This is a list of abbreviations for the grammar morphology codes that are used in various Bible texts. Several New Testament texts are tagged with an abbreviation code after each word that explains its grammar, and this dictionary contains the analytical explanation of each abbreviation. This has been extended to cover Hebrew morphologies.'''
MODULE_CSS=''
# MySword's copy takes its Bible module's abbreviation and file name.
MYSWORD_ABBREV = MySwordReverseInterlinearFormatter.abbreviation
MYSWORD_NAME   = f'{MySwordReverseInterlinearFormatter.module_name} - Morphology Codes'
ESWORD_FILE    = 'rmac.dcti'
MYSWORD_FILE   = f'{MySwordReverseInterlinearFormatter.file_stem()}.dct.mybible'
REF_AUTHOR='Maurice A. Robinson'

class DictionaryWriter:
    def __init__(self, cursor):
        self.cursor = cursor
        self.init_tables()

    def init_tables(self):
        pass

    def write_entry(self, parms):
        pass


class EswordDictionaryWriter(DictionaryWriter):

    def init_tables(self):
        # Create and populate Details table
        sql_create = '''CREATE TABLE Details (Title NVARCHAR(255), Abbreviation NVARCHAR(50), Information TEXT, Version INT);'''
        self.cursor.execute(sql_create)
        sql_insert = '''INSERT INTO Details (Title, Abbreviation, Information, Version) VALUES (?, ?, ?, ?)'''
        self.cursor.execute(sql_insert, (MODULE_NAME, MODULE_ABBREV, MODULE_DESCRIPTION, 4))

        # Create and populate Dictionary table
        self.cursor.execute('CREATE TABLE Dictionary (Topic NVARCHAR(100), Definition TEXT)')
        self.cursor.execute('CREATE INDEX TopicIndex ON Dictionary (Topic)')

    def write_entry(self, parms):
        if len(parms) > 2:
           parms = parms[:2]
        self.cursor.execute("INSERT INTO Dictionary (Topic, Definition) VALUES (?, ?)", parms)

class MyswordDictionaryWriter(DictionaryWriter):
    def init_tables(self):
        # Create and populate details table
        self.cursor.execute("""CREATE TABLE Details (
                title TEXT,
                abbreviation TEXT,
                description TEXT,
                comments TEXT,
                author TEXT,
                strong INTEGER,
                version TEXT,
                versiondate DATETIME,
                publishdate TEXT, publisher TEXT, creator TEXT, source TEXT, language NVARCHAR(3),
                editorialcomments TEXT,
                righttoleft INT default 0,
                customcss TEXT,
                morphology INTEGER)""")  # 1 = MySword offers it as a morphology dictionary
        params = (MYSWORD_NAME, MYSWORD_ABBREV, MODULE_DESCRIPTION, REF_AUTHOR, MODULE_VERSION, dt.date.today().strftime('%Y-%m-%d'), MODULE_CSS)
        self.cursor.execute('''INSERT INTO details (title, abbreviation, description, author, version, versiondate, customcss, morphology)
        VALUES (?, ?, ?, ?, ?, ?, ?, 1)''', params)

        # create dictionary table
        self.cursor.execute("""CREATE TABLE dictionary(
                relativeorder INTEGER,
                word TEXT primary key collate nocase,
                data TEXT)""")
        self.cursor.execute('CREATE INDEX dictionary_relativeorder on dictionary(relativeorder asc)')

    def write_entry(self, parms):
        if len(parms) < 3:
            raise ValueError('Three values are required')
        self.cursor.execute("INSERT INTO dictionary (word, data, relativeorder) VALUES (?, ?, ?)", parms)


def build_modules(output_dir: Path) -> tuple[Path, Path]:
    """Write both dictionaries to output_dir; returns (e-Sword, MySword) paths."""
    output_dir.mkdir(parents=True, exist_ok=True)
    es_target = output_dir / ESWORD_FILE
    ms_target = output_dir / MYSWORD_FILE
    es_target.unlink(missing_ok=True)
    ms_target.unlink(missing_ok=True)
    es_db = sqlite3.connect(es_target)
    ms_db = sqlite3.connect(ms_target)
    es_writer = EswordDictionaryWriter(es_db.cursor())
    ms_writer = MyswordDictionaryWriter(ms_db.cursor())
    rmac_data = build_dictionary(json.loads((ROOT / 'data' / 'rmac.json').read_text(encoding='utf-8')))
    for i, (key, val) in enumerate(rmac_data.items()):
        params = (key, val, i+1)
        es_writer.write_entry(params)
        ms_writer.write_entry(params)
    for db in (es_db, ms_db):
        db.commit()
        db.close()
    print(f'Wrote {len(rmac_data)} entries to {es_target} and {ms_target}')
    return es_target, ms_target


if __name__ == '__main__':
    build_modules(ROOT / 'output')
