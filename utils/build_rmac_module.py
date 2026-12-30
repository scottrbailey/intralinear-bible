"""
Build the morphology dictionaries that go with the interlinears, from
data/rmac.json plus the Hebrew codes in hebrew_morph.py:

    output/esword/rmac.dcti         e-Sword: it only looks in a dictionary called RMAC
    output/mysword/BRI.dct.mybible  MySword: named after its Bible module, so it
                                    installs beside any RMAC the reader already has
    output/mysword/BFI.dct.mybible  MySword: the same, for the forward interlinear

MySword's also link their terms to the grammars that come with BIB+
(grammar_links.py).

Release them with the Bible modules built from the same code: main.py --zip
builds them and adds each to its module's archive.
Usage: python utils/build_rmac_module.py
"""
import sqlite3
import json
import datetime as dt
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from grammar_links import link_grammar  # noqa: E402
from hebrew_morph import build_dictionary  # noqa: E402
from verse_formatter import (ESwordForwardInterlinearFormatter,  # noqa: E402
                             ESwordReverseInterlinearFormatter,
                             MySwordForwardInterlinearFormatter,
                             MySwordReverseInterlinearFormatter)

MODULE_NAME='Robinson\'s Morphological Analysis Codes - Extended'
MODULE_ABBREV='RMAC'
MODULE_VERSION='1.4'
MODULE_CREATOR='Costas Stergiou (root@theword.gr), Rúbio Terra (rubio.terra@gmail.com)'
MODULE_DESCRIPTION='''This is a list of abbreviations for the grammar morphology codes that are used in various Bible texts. Several New Testament texts are tagged with an abbreviation code after each word that explains its grammar, and this dictionary contains the analytical explanation of each abbreviation. This has been extended to cover Hebrew morphologies.'''
MODULE_CSS=''
ESWORD_FILE    = 'rmac.dcti'
ESWORD_BIBLES  = (ESwordReverseInterlinearFormatter, ESwordForwardInterlinearFormatter)
# MySword looks in the dictionary with its Bible module's abbreviation, so each
# interlinear has a copy with its own abbreviation, name and file name.
MYSWORD_BIBLES = (MySwordReverseInterlinearFormatter, MySwordForwardInterlinearFormatter)
REF_AUTHOR='Maurice A. Robinson'

def mysword_title(bible: type) -> tuple[str, str]:
    """Title and abbreviation of the dictionary for a MySword Bible module."""
    return f'{bible.module_name} - Morphology Codes', bible.abbreviation


def dictionary_file(profile: object) -> str | None:
    """File name of the dictionary a module's formatter needs, if any (the
    BTB levels have no morphology codes, and MyBible's are in the module)."""
    if isinstance(profile, ESWORD_BIBLES):
        return ESWORD_FILE
    if isinstance(profile, MYSWORD_BIBLES):
        return f'{profile.file_stem()}.dct.mybible'
    return None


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
        params = (*mysword_title(MYSWORD_BIBLES[0]), MODULE_DESCRIPTION, REF_AUTHOR, MODULE_VERSION, dt.date.today().strftime('%Y-%m-%d'), MODULE_CSS)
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


def build_modules(output_dir: Path) -> tuple[Path, ...]:
    """Write the dictionaries to output_dir's folder for each app. Returns their paths: e-Sword's,
    then MySword's in the order of MYSWORD_BIBLES."""
    es_target = output_dir / 'esword' / ESWORD_FILE
    ms_target, *ms_copies = [output_dir / 'mysword' / f'{bible.file_stem()}.dct.mybible' for bible in MYSWORD_BIBLES]
    for target in (es_target, ms_target):
        target.parent.mkdir(parents=True, exist_ok=True)
        target.unlink(missing_ok=True)
    es_db = sqlite3.connect(es_target)
    ms_db = sqlite3.connect(ms_target)
    es_writer = EswordDictionaryWriter(es_db.cursor())
    ms_writer = MyswordDictionaryWriter(ms_db.cursor())
    rmac_data = build_dictionary(json.loads((ROOT / 'data' / 'rmac.json').read_text(encoding='utf-8')))
    for i, (key, val) in enumerate(rmac_data.items()):
        es_writer.write_entry((key, val, i+1))
        ms_writer.write_entry((key, link_grammar(key, val), i+1))
    for db in (es_db, ms_db):
        db.commit()
        db.close()
    for bible, copy in zip(MYSWORD_BIBLES[1:], ms_copies):
        shutil.copyfile(ms_target, copy)
        db = sqlite3.connect(copy)
        db.execute('UPDATE Details SET title = ?, abbreviation = ?', mysword_title(bible))
        db.commit()
        db.close()
    targets = (es_target, ms_target, *ms_copies)
    print(f"Wrote {len(rmac_data)} entries to each of {', '.join(t.name for t in targets)}")
    return targets


if __name__ == '__main__':
    build_modules(ROOT / 'output')
