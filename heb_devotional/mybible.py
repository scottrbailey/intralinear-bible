"""
heb_devotional/mybible.py

Generates a MyBible (MP) dictionary module holding the same linked pages as
the MySword version: Index -> month calendar -> day. mysword.build_pages()
makes them; this module only converts the links and writes the file.

Why a dictionary: MyBible's reading-plan modules hold nothing but verse
ranges, and a devotions module didn't show up in the app at all when tried
on a device. A dictionary's topics can link to each other, and
`default_topic` makes the Index its first page. Confirmed on-device: links
stay inside the module, topic names may contain spaces, the calendar and
its colors display as in MySword, and Bible links open in the Bible window
with the calendar still in view.

Links: 'S:<topic>' opens another page, 'B:<book> <chapter>[:<verse>...]' the
Bible. A link to several chapters opens the first one, so each chapter
keeps its own link, as in MySword (see reading_plan.resolve_refs_simple()).

MyBible shows a module under its file name, so the year is in the name and
each cycle's module can be installed beside the last.
"""

import re
import sqlite3
import zipfile
from pathlib import Path

from verse_formatter import MYBIBLE_BOOKS

from .mysword import _CUSTOM_CSS, Page, build_pages
from .reading_plan import plan_path_for_year

# The backgrounds are pale, so the text on them can't follow a dark theme.
_CSS = (
    _CUSTOM_CSS +
    " .head-info, .yom-tov, .major-holiday, .minor-holiday, .fast-day {color:#222;}"
    " .yom-tov a, .major-holiday a, .minor-holiday a, .fast-day a {color:#0b3d91;}"
)

# Shown by the document icon in MyBible's list of modules, newest first.
_HISTORY = '2026-12-30\nFirst version for MyBible.'

# After the title in that list, which shows the module's `description`.
_CONTENTS = 'weekly Torah portions, Bible in a Hebrew year, holidays and calendar'

_BIBLE_LINK_RE = re.compile(r'"#b(\d+)\.(\d+)\.([\d.-]+)(&w=1)?"')


def _bible_link(match: re.Match) -> str:
    """'#b1.6.9-11.32' -> 'B:10 6:9-11:32'; '&w=1' (whole chapter) drops the verse."""
    usfm, chapter, verses, whole_chapter = match.groups()
    place = chapter if whole_chapter else f"{chapter}:{verses.replace('.', ':')}"
    return f'"B:{MYBIBLE_BOOKS[int(usfm)][0]} {place}"'


def convert_links(html: str) -> str:
    """Replace MySword's page and Bible links with MyBible's."""
    return _BIBLE_LINK_RE.sub(_bible_link, html.replace('href="#j ', 'href="S:'))


def _heading(page: Page, title: str) -> str:
    """A page's heading, which MySword shows by itself."""
    if page.id == 'Index':
        return title
    return page.day.strftime('%d %B %Y') if page.day else page.id


def generate_dictionary(reading_plan_path: Path, hebrew_year: int, output_path: Path,
                        title: str, description: str) -> int:
    """Write one cycle's reading plan as a MyBible dictionary module. The file
    name must end in '.dictionary.SQLite3', which is how MyBible knows what
    it is. Returns the number of day pages."""
    pages = build_pages(reading_plan_path, hebrew_year)

    output_path.unlink(missing_ok=True)
    conn = sqlite3.connect(output_path)
    conn.executescript('''
        CREATE TABLE info (name TEXT, value TEXT);
        CREATE TABLE dictionary (topic TEXT, definition TEXT NOT NULL, short_definition TEXT,
                                 lexeme TEXT, transliteration TEXT, pronunciation TEXT);
        CREATE UNIQUE INDEX dictionary_topic ON dictionary (topic ASC);
    ''')
    conn.executemany('INSERT INTO info VALUES (?,?)', {
        'language':          'en',
        'articles_language': 'en',   # the language group in the list of modules
        'description':       f'{title} ({_CONTENTS})',
        'detailed_info':     description,
        'history_of_changes': _HISTORY,
        'origin':            ('https://github.com/scottrbailey/lowering-dabar. Reading plan: '
                              'https://mjaa.org/bible-in-a-year/. Calendar: https://www.hebcal.com'),
        'russian_numbering': 'false',
        'is_strong':         'false',
        'type':              'explanatory',
        'default_topic':     'Index',
        'html_style':        _CSS,
    }.items())
    conn.executemany(
        'INSERT INTO dictionary (topic, definition) VALUES (?,?)',
        [(page.id, f'<h3>{_heading(page, title)}</h3>{convert_links(page.html)}') for page in pages])
    conn.commit()
    conn.close()
    return sum(page.day is not None for page in pages)



def zip_dictionary(path: Path) -> Path:
    """Zip a finished dictionary module beside it, as mjaa-<year>.mybible.zip:
    MyBible's module registries only take zips. Returns the archive's path."""
    zip_path = path.with_name(path.name.replace('.dictionary.SQLite3', '.mybible.zip'))
    with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zf:
        zf.write(path, arcname=path.name)
    return zip_path


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Generate the MJAA MyBible dictionary-format reading plan.")
    parser.add_argument("hebrew_year", type=int, nargs="?", default=5786,
                        help="Hebrew year the cycle's Bereshit falls in (default: 5786)")
    hebrew_year = parser.parse_args().hebrew_year

    base_dir = Path(__file__).parent.parent
    output_path = base_dir / "output" / "mybible" / f"mjaa-{hebrew_year}.dictionary.SQLite3"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    count = generate_dictionary(
        reading_plan_path=plan_path_for_year(hebrew_year, base_dir / "data"),
        hebrew_year=hebrew_year,
        output_path=output_path,
        title=f"MJAA Messianic Reading Plan {hebrew_year}",
        description=(
            "Messianic Jewish Alliance of America \"Read the Bible in a Year\" plan, "
            f"{hebrew_year} cycle. Weekly Torah/Haftarah portions plus daily OT/NT readings, "
            "keyed to Simchat Torah through Simchat Torah."
        ),
    )
    print(f"Wrote {count} day pages to {output_path}")
    print(f"Zipped it to {zip_dictionary(output_path)}")
