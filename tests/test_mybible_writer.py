"""MyBible (MP) modules: verse markup, and the tables around it. The markup
rules asserted here were established on-device; see the formatter."""

import json
import re
import sqlite3
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from hebrew_morph import build_dictionary, short_meaning  # noqa: E402
from main import build_writers, writer_modes, zip_outputs  # noqa: E402
from mode_settings import resolve_modes  # noqa: E402
from models import AlignedToken, SourceToken, SourceWord  # noqa: E402
from mybible_writer import MyBibleWriter, _morph_meanings  # noqa: E402
from verse_formatter import (MYBIBLE_BOOKS, MyBibleForwardInterlinearNTFormatter,  # noqa: E402
                             MyBibleForwardInterlinearOTFormatter,
                             MyBibleReverseInterlinearFormatter,  # noqa: E402
                             mybible_morph_key)

SEP = '\u200e\u00a0\u00a0\u200e'
NBH = '\u2011'   # MyBible splits a morphology key on ordinary hyphens


def word(translit: str, strongs: str = 'H1254', morph: str = '', lang: str = 'H') -> SourceWord:
    stem = SourceToken(id='1', text='x', strongs=strongs, gloss='', token_class='', pos='',
                       noun_type='', morph=morph, lang=lang, translit=translit)
    return SourceWord(tokens=[stem], stem=stem, text='x', lang=lang)


def token(english: str, *words: SourceWord, glued: bool = False, **kwargs) -> AlignedToken:
    return AlignedToken(english=english, skip_space_after=glued, source_words=list(words),
                        is_plain_text=not words, **kwargs)


def formatter() -> MyBibleReverseInterlinearFormatter:
    return MyBibleReverseInterlinearFormatter(lambda *a, provided='', **k: provided)


def render(*tokens: AlignedToken, **kwargs) -> str:
    return formatter().render_verse(list(tokens), **kwargs)


class TestVerse:

    def test_column(self) -> None:
        assert render(token('created', word('bā·rā', 'H1254', 'V-QP-3MS'))) == \
            f'created <n>bā·rā</n><S>1254</S><m>V{NBH}QP{NBH}3MS</m>'

    def test_words_sharing_a_column_are_kept_apart_in_order(self) -> None:
        assert render(token('saw', word('’eṯ-', 'H0853', 'OM'), word('way·yar', 'H7200', 'CW|V-QW-3MS'))) == \
            f'saw <n>’eṯ</n><S>853</S><m>OM</m><n>{SEP}way·yar</n><S>7200</S><m>CW+V{NBH}QW{NBH}3MS</m>'

    def test_no_morphology_or_no_number(self) -> None:
        assert render(token('a', word('x', 'H0001'))) == 'a <n>x</n><S>1</S>'
        assert render(token('a', word('x', '', 'N-MS'))) == 'a <n>x</n>'

    def test_punctuation_joins_the_english(self) -> None:
        assert render(token('“', glued=True), token('God', word('x', 'H0430'), glued=True), token(','),
                      token('said', word('y', 'H0559'))) == \
            '“God, <n>x</n><S>430</S> said <n>y</n><S>559</S>'

    def test_supplied_words_and_red_letters(self) -> None:
        assert render(token('[the] Son', word('x', 'G5207', lang='G'), is_red=True)) == \
            '<J><i>the</i> Son</J> <n>x</n><S>5207</S>'

    def test_superscription_has_its_own_line_and_no_css(self) -> None:
        out = render(token('A Psalm', word('x', 'H4210'), par_class='pshdg'),
                     token('[of] David', word('y', 'H1732'), par_class='pshdg'),
                     token('O LORD', word('z', 'H3068'), par_class='indent1'))
        assert out == ('<i>A Psalm</i> <n>x</n><S>4210</S> <i>of David</i> <n>y</n><S>1732</S>'
                       '<br/>O LORD <n>z</n><S>3068</S>')

    def test_footnote_follows_the_column(self) -> None:
        note = [{'noteId': 'F9', 'text': 'Or'}]
        assert render(token('light', word('x', 'H0216'), notes=note), note_id_map={'F9': 2}) == \
            'light <n>x</n><S>216</S><f>[2]</f>'

    @pytest.mark.parametrize('text,expected', [
        ('Joh 1:1-5; Heb 11:1-3', '(<x>500 1:1-5</x>; <x>650 11:1-3</x>)'),
        ('1Ch 15:29-16:3', '(<x>130 15:29-16:3</x>)'),
        ('Gen 4-9', '(Gen 4-9)'),
        ('Jos-Mal', '(Jos-Mal)'),
    ])
    def test_crossrefs(self, text: str, expected: str) -> None:
        assert formatter().render_crossref([{'key': '1', 'text': text}]) == expected


class TestMorphology:

    @pytest.mark.parametrize('code,meaning', [
        ('V-HW-3MS', 'Verb: Hifil wayyiqtol, 3rd person masculine singular'),
        ('V-HR-MS', 'Verb: Hifil participle, masculine singular'),
        ('OM-3MS', 'Direct object marker (et), with 3rd person masculine singular suffix'),
        ('NP-MS', 'Proper name, masculine singular'),
        ('1CS', 'Pronoun suffix, 1st person common singular'),
        ('CW', 'Conjunctive waw'),
        ('ADJ-MS', 'Adjective, masculine singular'),
        ('V-PAI-3S', 'Verb, Present, Active, Indicative, 3rd person, Singular'),
        ('T-NSM', 'Definite article, Nominative, Singular, Masculine'),
    ])
    def test_short_meaning(self, code: str, meaning: str) -> None:
        rmac = json.loads((ROOT / 'data' / 'rmac.json').read_text(encoding='utf-8'))
        assert short_meaning(build_dictionary(rmac)[code]) == meaning

    def test_a_word_is_one_key_with_the_meaning_of_every_part(self) -> None:
        # MyBible explained only "CW" of CW-VHW3MS
        assert _morph_meanings({('CW', 'V-HW-3MS')}) == {
            f'CW+V{NBH}HW{NBH}3MS':
                'Conjunctive waw + Verb: Hifil wayyiqtol, 3rd person masculine singular'}

    def test_unknown_codes_are_left_out(self) -> None:
        assert _morph_meanings({('CW', 'ZZZ'), ('ZZZ',), ()}) == {'CW+ZZZ': 'Conjunctive waw'}

    def test_no_code_holds_the_joiner(self) -> None:
        rmac = json.loads((ROOT / 'data' / 'rmac.json').read_text(encoding='utf-8'))
        assert not [code for code in build_dictionary(rmac) if '+' in code]


def build(tmp_path: Path, verses: list[tuple],
          cls: type = MyBibleReverseInterlinearFormatter, **output) -> MyBibleWriter:
    settings = {'headers': 1, 'notes': 1, 'xref': 1, 'red_letter': 1, **output}
    writer = MyBibleWriter(cls(lambda *a, provided='', **k: provided), version='9.9', **settings)
    writer.open(tmp_path)
    for ref, tokens, header, xrefs in verses:
        writer.add_verse(ref, tokens, header=header, xrefs=xrefs)
    writer.write()
    return writer


def rows(path: Path, sql: str) -> list[tuple]:
    conn = sqlite3.connect(path)
    try:
        return conn.execute(sql).fetchall()
    finally:
        conn.close()


NOTE = [{'noteId': 'F1', 'text': 'Or <span class=|fnv|>a</span> <i>vault</i>'}]
VERSES = [
    ('Gen.1.1', [token('God', word('x', 'H0430', 'N-MP'), notes=NOTE)], 'The Creation',
     {'1': 'Joh 1:1-5'}),
    ('Matt.17.20', [token('faith', word('y', 'G4102', 'N-ASF', 'G'))], None, {}),
    ('Matt.17.22', [token('Jesus', word('z', 'G2424', 'N-NSM', 'G'), notes=[{'noteId': 'F2', 'text': 'n'}])],
     None, {}),
]


class TestModule:

    def test_files_keep_the_plus_mybible_names_modules_by(self, tmp_path: Path) -> None:
        writer = build(tmp_path, VERSES)
        assert [p.name for p in writer.output_files] == ['BRI+.SQLite3', 'BRI+.commentaries.SQLite3']
        [archive] = zip_outputs([writer])
        assert archive.name == 'BRI.mybible.zip'
        with zipfile.ZipFile(archive) as zf:
            assert zf.namelist() == ['BRI+.SQLite3', 'BRI+.commentaries.SQLite3']

    def test_books_and_verses(self, tmp_path: Path) -> None:
        path = build(tmp_path, VERSES).output_path
        assert rows(path, 'SELECT * FROM books') == [
            (10, '#ccccff', 'Gen', 'Genesis', 10), (470, '#ff6600', 'Mat', 'Matthew', 470)]
        # MyBible allows no gaps: every verse before the last one has a row
        matthew = rows(path, 'SELECT verse, text FROM verses WHERE book_number=470 ORDER BY verse')
        assert [v for v, _ in matthew] == list(range(1, 23))
        assert {v: t for v, t in matthew}[21] == ''
        assert {v: t for v, t in matthew}[20].startswith('faith')

    def test_headings_and_links(self, tmp_path: Path) -> None:
        path = build(tmp_path, VERSES).output_path
        assert rows(path, 'SELECT * FROM stories') == [
            (10, 1, 1, 0, 'The Creation'), (10, 1, 1, 1, '(<x>500 1:1-5</x>)')]

    def test_footnotes(self, tmp_path: Path) -> None:
        writer = build(tmp_path, VERSES)
        assert rows(writer.footnotes_path, 'SELECT * FROM commentaries') == [
            (10, 1, 1, None, None, 0, '[1]', 'Or a <i>vault</i>'),
            (470, 17, 22, None, None, 0, '[1]', 'n')]
        assert ('is_footnotes', 'true') in rows(writer.footnotes_path, 'SELECT * FROM info')
        markers = rows(writer.output_path, "SELECT text FROM verses WHERE text LIKE '%<f>[1]</f>'")
        assert len(markers) == 2

    def test_only_codes_in_the_text_are_defined(self, tmp_path: Path) -> None:
        path = build(tmp_path, VERSES).output_path
        defined = rows(path, 'SELECT indication, applicable_to, language FROM morphology_indications')
        assert defined == [(f'N{NBH}{t}', '', 'en') for t in ('ASF', 'MP', 'NSM')]

    def test_every_tag_in_the_text_has_its_meaning(self, tmp_path: Path) -> None:
        verse = ('Gen.1.4', [token('separated', word('x', 'H0914', 'CW|V-HW-3MS'))], None, {})
        path = build(tmp_path, [*VERSES, verse]).output_path
        used = {key for (text,) in rows(path, 'SELECT text FROM verses')
                for key in re.findall('<m>(.*?)</m>', text)}
        assert used == {key for (key,) in rows(path, 'SELECT indication FROM morphology_indications')}
        assert not [key for key in used if '-' in key]

    def test_info(self, tmp_path: Path) -> None:
        info = dict(rows(build(tmp_path, VERSES).output_path, 'SELECT * FROM info'))
        assert info['description'] == 'Berean Reverse Interlinear Bible'
        assert info['strong_numbers'] == 'true' and info['russian_numbering'] == 'false'
        assert info['introduction_string'] == 'Introduction'

    @pytest.mark.parametrize('cls', [MyBibleReverseInterlinearFormatter,
                                     MyBibleForwardInterlinearOTFormatter,
                                     MyBibleForwardInterlinearNTFormatter])
    def test_module_list_gets_plain_text(self, tmp_path: Path, cls: type) -> None:
        """Regression: the list of modules showed no description (it was the
        whole HTML page) and no history of changes."""
        writer = build(tmp_path, VERSES, cls)
        for path in writer.output_files:
            info = dict(rows(path, 'SELECT * FROM info'))
            assert info['detailed_info'].endswith(' Version 9.9.')
            assert not re.search(r'[<>&\n]', info['detailed_info'])
            assert len(info['detailed_info']) < 250
            assert re.match(r'\d{4}-\d\d-\d\d\n\S', info['history_of_changes'])

    def test_full_page_is_the_introduction(self, tmp_path: Path) -> None:
        (book, page), = rows(build(tmp_path, VERSES).output_path, 'SELECT * FROM introductions')
        assert book == 0
        assert page.startswith('<h1>') and 'Version 9.9' in page

    def test_everything_off_leaves_no_stale_footnotes(self, tmp_path: Path) -> None:
        old = build(tmp_path, VERSES).footnotes_path
        writer = build(tmp_path, VERSES, headers=0, notes=0, xref=0)
        assert writer.output_files == [writer.output_path] and not old.exists()
        assert rows(writer.output_path, 'SELECT * FROM stories') == []
        assert rows(writer.output_path, "SELECT * FROM verses WHERE text LIKE '%<f>%'") == []

    def test_book_numbers(self) -> None:
        assert len(MYBIBLE_BOOKS) == 66
        for usfm, number in {1: 10, 5: 50, 6: 60, 16: 160, 17: 190, 18: 220, 23: 290, 26: 330,
                             39: 460, 40: 470, 44: 510, 45: 520, 58: 650, 59: 660, 66: 730}.items():
            assert MYBIBLE_BOOKS[usfm][0] == number

    @pytest.mark.parametrize('fmt', ['mybible', 'all'])
    def test_cli_formats(self, fmt: str) -> None:
        writers = build_writers(fmt, 'intralinear', resolve_modes({}), '1.0')
        assert sum(isinstance(w, MyBibleWriter) for w in writers) == 1


def test_markup_is_only_what_mybible_supports() -> None:
    out = render(token('[a]', word('x', 'H0001', 'N-MS'), is_red=True, par_class='selah',
                       notes=[{'noteId': '1', 'text': ''}]))
    assert set(re.findall(r'</?(\w+)', out)) <= {'n', 'S', 'm', 'i', 'J', 'f', 'br'}


LRM = '\u200e'


class TestForwardInterlinearOT:

    @staticmethod
    def _formatter() -> MyBibleForwardInterlinearOTFormatter:
        return MyBibleForwardInterlinearOTFormatter(lambda *a, provided='', **k: provided)

    def test_hebrew_over_english(self) -> None:
        # The marks keep "[was] good," in one piece in a right-to-left module
        out = self._formatter().render_verse([
            token('that', word('kî', 'H3588', 'CONJ')),
            token('[was] good,', word('ṭō·wḇ', 'H2896', 'ADJ-MS'), notes=[{'noteId': 'F1', 'text': 'n'}])],
            note_id_map={'F1': 3})
        assert out == (f'x <n>{LRM}that{LRM}</n><S>3588</S><m>CONJ</m> '
                       f'x <n>{LRM}[was] good,{LRM}</n><S>2896</S><m>ADJ{NBH}MS</m><f>[3]</f>')

    def test_word_without_a_number(self) -> None:
        assert self._formatter().render_verse([token('to you', word('lāḵ', '', 'PREP-2MS'))]) == \
            f'x <n>{LRM}to you{LRM}</n>'

    def test_old_testament_only_and_right_to_left(self, tmp_path: Path) -> None:
        writer = MyBibleWriter(self._formatter(), headers=1, notes=1, xref=1)
        writer.open(tmp_path)
        for ref, tokens, header, xrefs in VERSES:
            writer.add_verse(ref, tokens, header=header, xrefs=xrefs)
        writer.write()
        assert [p.name for p in writer.output_files] == ['BFI-OT+.SQLite3', 'BFI-OT+.commentaries.SQLite3']
        assert writer.zip_name == 'BFI-OT.mybible.zip'
        assert rows(writer.output_path, 'SELECT DISTINCT book_number FROM verses') == [(10,)]
        assert dict(rows(writer.output_path, 'SELECT * FROM info'))['right_to_left'] == 'true'
        assert rows(writer.output_path, 'SELECT title FROM stories') == [
            (f'{LRM}The Creation{LRM}',), (f'{LRM}Joh 1:1-5{LRM}',)]
        assert len(rows(writer.footnotes_path, 'SELECT * FROM commentaries')) == 1

    def test_links_only_to_books_in_the_module(self) -> None:
        # MyBible has no name for a book the module lacks, and nowhere to go
        assert self._formatter().render_crossref([{'key': '1', 'text': 'Psa 33:6-9; 1Co 8:6; Gen 4-9'}]) == (
            f'<x>230 33:6-9</x>\u00a0·\u00a0{LRM}1Co 8:6{LRM}\u00a0·\u00a0{LRM}Gen 4-9{LRM}')
        assert self._formatter().render_crossref([]) == ''

    def test_cli(self) -> None:
        writers = build_writers('mybible', 'interlinear', resolve_modes({}), '1.0')
        assert [type(w.profile) for w in writers] == [MyBibleForwardInterlinearOTFormatter,
                                                      MyBibleForwardInterlinearNTFormatter]
        assert writer_modes('mybible', 'interlinear') == ['interlinear']
        assert writer_modes('mybible', 'intralinear') == ['reverse']


class TestForwardInterlinearNT:

    @staticmethod
    def _formatter() -> MyBibleForwardInterlinearNTFormatter:
        return MyBibleForwardInterlinearNTFormatter(lambda *a, provided='', **k: provided)

    def test_greek_over_english_with_red_letters(self) -> None:
        out = self._formatter().render_verse([
            token('Blessed [are]', word('', 'G3107', 'A-NMP', 'G'), is_red=True),
            token('the', word('', 'G3588', 'ART-NMP', 'G'), notes=[{'noteId': 'F1', 'text': 'n'}])],
            note_id_map={'F1': 3})
        assert out == (f'<J>x</J> <n>Blessed [are]</n><S>3107</S><m>A{NBH}NMP</m> '
                       f'x <n>the</n><S>3588</S><m>ART{NBH}NMP</m><f>[3]</f>')

    @pytest.mark.parametrize('text,shown', [('Ἁρ¦μαγεδών', 'Ἁρμαγεδών'), ('μή‿', 'μή'), ('κατ’', 'κατ’')])
    def test_no_word_division_marks(self, text: str, shown: str) -> None:
        source = word('', 'G717', '', 'G')
        source.text = text
        assert self._formatter().render_verse([token('x', source)]).startswith(f'{shown} <n>')

    def test_new_testament_only_and_left_to_right(self, tmp_path: Path) -> None:
        writer = build(tmp_path, VERSES, MyBibleForwardInterlinearNTFormatter)
        assert [p.name for p in writer.output_files] == ['BFI-NT+.SQLite3', 'BFI-NT+.commentaries.SQLite3']
        assert writer.zip_name == 'BFI-NT.mybible.zip'
        assert rows(writer.output_path, 'SELECT DISTINCT book_number FROM verses') == [(470,)]
        assert dict(rows(writer.output_path, 'SELECT * FROM info'))['right_to_left'] == 'false'

    def test_links_only_to_books_in_the_module(self) -> None:
        assert self._formatter().render_crossref([{'key': '1', 'text': 'Isa 40:1-5; Luk 3:1-20'}]) == \
            '(Isa 40:1-5; <x>490 3:1-20</x>)'
