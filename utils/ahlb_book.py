"""
Read the articles of Jeff A. Benner's Ancient Hebrew Lexicon of the Bible from
the PDF of the printed book, for build_ahlb_module.py.

The MySword module lost text wherever a definition has a word ending in 'ar:'
('Fear: ...'), and nearly all of the '[ms: ...]' (Masoretic) and '[ar: ...]'
(Aramaic) spellings. The PDF is the author's own typeset file, with real text
and fonts, so it has them all. The PDF is his (Copyright 2005 Jeff A. Benner)
and is not in this repository.

Everything here is in the MySword module's own markup, so that the restored
articles can go into a module for any of the apps.

Needs PyMuPDF (pip install pymupdf).
"""
import re
from collections import defaultdict
from difflib import SequenceMatcher
from collections.abc import Iterable
from dataclasses import dataclass
from html import escape, unescape
from pathlib import Path

import pymupdf

# The lexicon proper: 'Parent and Child Roots' to 'Foreign Words'.
LEXICON_PAGES = range(50, 483)
_COLUMN_MIDDLE = 216
_TOP, _BOTTOM = 60, 600     # between the running title and the page number
_LINE_TOLERANCE = 6         # a superscript's baseline is a little above its line's

# Fonts by a part of their name, and the classes for them.
_BOLD = 'Bold'
_PICTOGRAPHS, _MODERN, _DEFECTIVE = 'SemiticEarly', 'SemiticModern', 'OLBHEB'

# A paragraph starts with a root's number or a bold label: '1059)', 'C)', 'Nf1)'.
_ROOT_RE = re.compile(r'([1-4]\d{3})\)')
_LABEL_RE = re.compile(r'[A-Za-z][A-Za-z0-9/]{0,7}\)')
_ADOPTED_HEADING = 'Adopted Roots;'
_ADOPTED_RE = re.compile(r'[1-4]\d{3}\s')
_END_OF_ROOT_RE = re.compile(r'[~\s]+')
# Where the three levels of a root's article start, from the column's left edge.
_LEVELS = (0, 18, 36)
_COLUMN_EDGES = (40, 223)
_INDENT_TAGS = ('<p>', "<p style='margin-left:1.8em'>", "<p style='margin-left:3.6em'>")
_WORD_GAP = 1.5
# What the module's maker changed throughout.
_MODULE_STYLE = {'—': '-', '{': '', '}': '', ')</strong><span': ') </strong><span',
                 '</strong> <strong>-': ' -', '- </strong> <strong>': '- '}

_PARAGRAPH_RE = re.compile(r'<p[^>]*>.*?</p>', re.S)
_PARAGRAPH_START_RE = re.compile(r'(<p[^>]*>)\s*(.*)', re.S)
_BOLD_TAG = '<strong>'
# A label with whatever tags are in it: '<strong>N</strong>f1<strong>)'.
_LABEL_HTML_RE = re.compile(r'(?:</?strong>|[A-Za-z0-9/])+\)')
_TAG_RE = re.compile(r'<[^>]+>')
_WORD_RE = re.compile(r'[^\s{}\[\]()|,.;:"“”?!-]+')


@dataclass(frozen=True)
class Run:
    """Text in one font on one line."""
    x: float
    end: float
    y: float
    font: str
    text: str


def semitic_letters(text: str) -> str:
    """The keys that were typed for the pictographic and modern Hebrew fonts.
    The PDF has their glyph numbers instead, 28 below the letters."""
    return ''.join(ch if ch.isspace() else 'A' if ch == '$' else chr(ord(ch) + 28)
                   for ch in text if ch not in '\x03\x08').strip()


def _lines(runs: Iterable[Run]) -> list[list[Run]]:
    """One column's runs as lines, top to bottom and left to right."""
    lines: list[list[Run]] = []
    for run in sorted(runs, key=lambda r: -r.y):
        if lines and lines[-1][0].y - run.y < _LINE_TOLERANCE:
            lines[-1].append(run)
        else:
            lines.append([run])
    return [sorted(line, key=lambda r: r.x) for line in reversed(lines)]


def read_lines(pdf: Path) -> list[list[Run]]:
    """Every line of the lexicon in reading order."""
    lines = []
    with pymupdf.open(pdf) as book:
        for number in LEXICON_PAGES:
            columns: dict[bool, list[Run]] = defaultdict(list)
            for block in book[number - 1].get_text('dict')['blocks']:
                for line in block.get('lines', ()):
                    for span in line['spans']:
                        x, end, y = span['bbox'][0], span['bbox'][2], span['origin'][1]
                        if _TOP < y < _BOTTOM:
                            columns[x >= _COLUMN_MIDDLE].append(Run(x, end, y, span['font'], span['text']))
            lines += _lines(columns[False]) + _lines(columns[True])
    return lines


def _starts_paragraph(line: list[Run], in_adopted: bool) -> bool:
    text = ''.join(run.text for run in line).strip()
    if _ROOT_RE.match(text) or text.startswith(_ADOPTED_HEADING):
        return True
    if in_adopted and _ADOPTED_RE.match(text):
        return True
    # A line of a definition can start like a label, but not in bold.
    bracket = next((run for run in line if ')' in run.text), None)
    return bracket is not None and _BOLD in bracket.font and _LABEL_RE.match(re.sub(r'\s', '', text)) is not None


def _markup(run: Run) -> tuple[str, str]:
    """A run's text as the MySword module would have it, and its tags' name."""
    if _PICTOGRAPHS in run.font:
        return semitic_letters(run.text), 'semear'
    if _MODERN in run.font:
        return semitic_letters(run.text), 'semmod'
    if _DEFECTIVE in run.font:
        return run.text, 'df'
    return run.text.replace('\x03', ' '), 'strong' if _BOLD in run.font else ''


def _paragraph_html(lines: list[list[Run]]) -> str:
    """A paragraph's lines as one piece of HTML."""
    pieces: list[list[str]] = []    # text, tag
    for line in lines:
        end = None
        for run in line:
            text, tag = _markup(run)
            gap = end is not None and run.x - end > _WORD_GAP
            end = run.end
            if not text:
                if ' ' in run.text:    # a space in a Hebrew font
                    pieces.append([' ', ''])
                continue
            if tag in ('semear', 'semmod', 'df') and run.text[:1].isspace() or gap:
                pieces.append([' ', ''])
            if pieces and pieces[-1][1] == tag:
                pieces[-1][0] += text
            else:
                pieces.append([text, tag])
        if pieces and not re.search(r'\S-\s*\Z', pieces[-1][0]):    # 'R-' goes on in the next line
            pieces.append([' ', ''])
        elif pieces:
            pieces[-1][0] = pieces[-1][0].rstrip()
    return ''.join(_tagged(text, tag) for text, tag in pieces)


def _tagged(text: str, tag: str) -> str:
    text = escape(text, quote=False)
    if not text.strip() or not tag:
        return text
    if tag == 'strong':
        return f'<strong>{text}</strong>'
    css_class = 'semmod' if tag == 'df' else tag   # as in the module, where '[df:' tells them apart
    return f"<span class='{css_class}'>{text.strip()}</span>" + (' ' if text[-1:].isspace() else '')


def read_articles(pdf: Path) -> dict[str, list[str]]:
    """Each root's article, by the root's number, as a list of paragraphs in
    the MySword module's markup."""
    articles: dict[str, list[str]] = {}
    paragraph: list[list[Run]] = []
    current: list[str] | None = None
    in_adopted = False

    def finish() -> None:
        if paragraph and current is not None:
            first = next(run for run in paragraph[0] if run.text.strip())
            left = first.x - _COLUMN_EDGES[first.x >= _COLUMN_MIDDLE]
            level = min(range(3), key=lambda i: abs(_LEVELS[i] - left))
            text = re.sub(r'  +', ' ', _paragraph_html(paragraph)).strip()
            for printed, typed in _MODULE_STYLE.items():
                text = text.replace(printed, typed)
            current.append(f'{_INDENT_TAGS[level]}{text}</p>')
        paragraph.clear()

    for line in read_lines(pdf):
        text = ''.join(run.text for run in line).strip()
        if not text:
            continue
        if _END_OF_ROOT_RE.fullmatch(text):
            if sum(run.text.count('|') for part in paragraph for run in part) % 2:
                continue    # printed over an unfinished '|kjv: ...|', on one page
            finish()
            current = None
            continue
        if _starts_paragraph(line, in_adopted):
            finish()
            if root := _ROOT_RE.match(text):
                current = articles.setdefault(root[1], [])
            in_adopted = text.startswith(_ADOPTED_HEADING) or in_adopted and _ADOPTED_RE.match(text) is not None
        if current is not None:
            paragraph.append(line)
    finish()
    return articles


def article_words(html: str) -> list[str]:
    """The words of an article or paragraph, without punctuation. Hebrew and
    pictographs are words in the letters that were typed for their fonts."""
    text = html.replace('<span', ' <span').replace('</span>', '</span> ').replace('</p>', ' ')
    text = unescape(_TAG_RE.sub('', text)).replace('%', '').replace('—', '-')
    # The module writes the adopted roots' numbers as 'A2001'.
    return _WORD_RE.findall(re.sub(r'\bA(?=\d{4}\b)', '', text))


def _printed_layout(paragraph: str, printed: str) -> str:
    """A paragraph with the indent and the bold label that the book gives it."""
    tag, text = _PARAGRAPH_START_RE.match(printed).groups()
    ours = _PARAGRAPH_START_RE.match(paragraph)[2]
    label = _LABEL_HTML_RE.match(ours)
    printed_label = _LABEL_HTML_RE.match(text)
    if label and printed_label and _BOLD_TAG in printed_label[0] and not ours.startswith(_BOLD_TAG):
        # Plain up to the bracket, 'H)', or only up to a bold bracket, 'af1<strong>)'.
        start, bold, _ = label[0].rpartition(_BOLD_TAG)
        if bold:
            ours = printed_label[0].rpartition(_BOLD_TAG)[0] + ours[len(start):]
        else:
            ours = f'{printed_label[0]}</strong>{ours[label.end():]}'
    return f'{tag}{ours}'


def restore_article(article: str, printed: list[str]) -> str:
    """A MySword article with every paragraph that has lost text replaced by
    the book's. A paragraph that lost its end and the start of a later one
    gets all of the book's paragraphs between them. One that lost nothing
    only gets the book's layout, and one with any words that the book doesn't
    have stays as it is. Empty paragraphs go."""
    paragraphs = _PARAGRAPH_RE.findall(article)
    ours = [(word, i) for i, paragraph in enumerate(paragraphs) for word in article_words(paragraph)]
    theirs = [(word, i) for i, paragraph in enumerate(printed) for word in article_words(paragraph)]
    found: dict[int, set[int]] = defaultdict(set)
    foreign: set[int] = set()
    matcher = SequenceMatcher(None, [word for word, _ in ours], [word for word, _ in theirs], False)
    for change, a1, a2, b1, b2 in matcher.get_opcodes():
        if change == 'equal':
            for (_, i), (_, j) in zip(ours[a1:a2], theirs[b1:b2]):
                found[i].add(j)
        elif change == 'replace' and a2 - a1 == 1 and theirs[b1][0].startswith(ours[a1][0]):
            found[ours[a1][1]].add(theirs[b1][1])    # 'F', cut off in 'Fear:'
        else:
            foreign |= {i for _, i in ours[a1:a2]}

    restored = []
    done = -1
    for i, paragraph in enumerate(paragraphs):
        if not article_words(paragraph):
            continue
        if i in found and i not in foreign:
            wanted = printed[max(done + 1, min(found[i])):max(found[i]) + 1]
            done = max(found[i])
            if [word for p in wanted for word in article_words(p)] != article_words(paragraph):
                restored += wanted
                continue
            if len(wanted) == 1:
                paragraph = _printed_layout(paragraph, wanted[0])
        restored.append(paragraph)
    return ''.join(restored)


def restore_entries(articles: Iterable[str], pdf: Path) -> dict[str, str]:
    """The restored form of each of the MySword module's articles."""
    book = read_articles(pdf)
    restored = {}
    for article in articles:
        root = re.search(r'([1-4]\d{3})\)', _TAG_RE.sub('', article))
        restored[article] = restore_article(article, book.get(root[1], [])) if root else article
    return restored
