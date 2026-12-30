"""
Links from MySword's morphology dictionaries to unfoldingWord's grammars.

BIB+ installs two MySword books, HebrewGrammar and GreekGrammar, with a page
per grammatical term. link_grammar() turns the terms in one of our dictionary
entries into links to them, the way BIB+'s own dictionary does. MySword
ignores a link whose book or page is missing, so the books are optional.

Only for MySword: e-Sword and MyBible have no such books.
"""

import re
from functools import cache

from hebrew_morph import SHARED_CODES, is_hebrew_verb, shorten

HEBREW_BOOK = 'HebrewGrammar'
GREEK_BOOK  = 'GreekGrammar'

# Term as our entries spell it (any case) -> page of the book. A page name has
# to match the book's exactly. A term absent here has no page (Hebrew's
# determinate state), or one that is only a draft (Greek's aorist and present).
HEBREW_PAGES: dict[str, str] = {
    'noun': 'Noun', 'proper name': 'Noun Proper Name', 'adjective': 'Adjective',
    'adverb': 'Adverb', 'verb': 'Verb', 'preposition': 'Preposition',
    'pronoun': 'Pronoun', 'number': 'Adjective Cardinal Number',
    'ordinal': 'Adjective Ordinal Number', 'conjunction': 'Conjunction',
    'conjunctive waw': 'Conjunction', 'interjection': 'Particle Interjection',
    'interrogative': 'Particle Interrogative', 'negative particle': 'Particle Negative',
    'definite article': 'Particle Definite Article',
    'direct object marker': 'Particle Direct Object Marker',
    'relative': 'Pronoun Relative', 'pronoun suffix': 'Suffix Pronominal',
    'directional': 'Suffix Directional He', 'paragogic he': 'Suffix Paragogic He',
    'masculine': 'Gender Masculine', 'feminine': 'Gender Feminine', 'common': 'Gender Common',
    'singular': 'Number Singular', 'plural': 'Number Plural', 'dual': 'Number Dual',
    '1st person': 'Person First', '2nd person': 'Person Second', '3rd person': 'Person Third',
    'first person': 'Person First', 'second person': 'Person Second', 'third person': 'Person Third',
    'construct': 'State Construct',
    'qal': 'Stem Qal', 'nifal': 'Stem Niphal', 'piel': 'Stem Piel', 'pual': 'Stem Pual',
    'hifil': 'Stem Hiphil', 'hofal': 'Stem Hophal', 'hitpael': 'Stem Hithpael',
    'nithpael': 'Stem Nithpael', 'qal passive': 'Stem Qal Passive',
    'perfect': 'Verb Perfect', 'wayyiqtol': 'Verb Sequential Imperfect',
    'imperfect': 'Verb Imperfect', 'weqatal': 'Verb Sequential Perfect',
    'cohortative': 'Verb Cohortative', 'jussive': 'Verb Jussive', 'imperative': 'Verb Imperative',
    'infinitive construct': 'Infinitive Construct', 'infinitive absolute': 'Infinitive Absolute',
    'participle': 'Participle Active', 'passive participle': 'Participle Passive',
}
GREEK_PAGES: dict[str, str] = {
    'noun': 'Noun', 'adjective': 'Adjective', 'adverb': 'Adverb', 'verb': 'Verb',
    'preposition': 'Preposition', 'conjunction': 'Conjunction', 'particle': 'Particle',
    'interjection': 'Interjection', 'article': 'Determiner article',
    'hebrew transliterated word': 'Particle foreign',
    'comparative': 'Comparative', 'superlative': 'Superlative',
    'personal': 'Pronoun personal', 'demonstrative': 'Pronoun demonstrative',
    'relative': 'Pronoun relative', 'reflexive': 'Pronoun reflexive',
    'reciprocal': 'Pronoun reciprocal', 'interrogative': 'Pronoun interrogative',
    'indefinite': 'Pronoun indefinite',
    'nominative': 'Case nominative', 'genitive': 'Case genitive', 'dative': 'Case dative',
    'accusative': 'Case accusative', 'vocative': 'Case vocative',
    'masculine': 'Gender masculine', 'feminine': 'Gender feminine', 'neuter': 'Gender neuter',
    'singular': 'Number singular', 'plural': 'Number plural',
    '1st': 'Person first', '2nd': 'Person second', '3rd': 'Person third',
    '1st person': 'Person first', '2nd person': 'Person second', '3rd person': 'Person third',
    'future': 'Tense future', 'imperfect': 'Tense imperfect',
    'perfect': 'Tense perfect', 'pluperfect': 'Tense pluperfect',
    '2nd aorist': 'Tense second_aorist', '2nd future': 'Tense second_future',
    '2nd perfect': 'Tense second_perfect', '2nd pluperfect': 'Tense second_pluperfect',
    'second perfect': 'Tense second_perfect',
    'active': 'Voice active', 'middle': 'Voice middle', 'passive': 'Voice passive',
    'indicative': 'Mood indicative', 'subjunctive': 'Mood subjunctive',
    'optative': 'Mood optative', 'imperative': 'Mood imperative',
    'infinitive': 'Mood infinitive', 'participle': 'Mood participle',
}
# The page both books have for a code that both languages use.
_SHARED_PAGES = {'ADV': 'Adverb', 'CONJ': 'Conjunction', 'PREP': 'Preposition'}

# Hebrew codes whose kind of pronoun or number the entry's words don't tell.
_HEBREW_KINDS: tuple[tuple[re.Pattern[str], dict[str, str]], ...] = (
    (re.compile(r'PRO-[123]'), {'pronoun': 'Pronoun Personal'}),
    (re.compile(r'PRO-[MFC][SP]$'), {'pronoun': 'Pronoun Demonstrative'}),
    (re.compile(r'(NU|NUMBER)-O'), {'number': 'Adjective Ordinal Number'}),
)

# Hebrew entries of rmac.json, old and new; hebrew_morph adds the rest.
_HEBREW_CODE_RE = re.compile(
    r'(N|ADJ)-[MFC][SPD][CD]?(-|$)|ART$|ART-(ADJ|ADV|N)\b|ADV-[123]|PREP-|PRO(-|$)|P[DR]-|'
    r'INJ$|INTERROG|NOUN$|VERB$|PUNC$|V-3FP$|V-QAL|(NP|NU|OM|CW|NEG|DIR)(-|$)|[123][MFC][SP]$')
# Stops at the ending, because Greek's V-PI-3S starts like a Piel imperfect
_HEBREW_VERB_KEY_RE = re.compile(
    r'V-[QNPUHOTXY][PWIVCJHMNARS](-[123][MFC][SP]|-[MFC][SP][CD]?)?$')

_LABEL_RE = re.compile(r'(\s*<b>)([^<]+)(:</b>)')
_TAG_RE = re.compile(r'(<[^>]+>)')


def is_hebrew(code: str) -> bool:
    """Whether a dictionary key is for Hebrew and Aramaic words."""
    return bool(_HEBREW_CODE_RE.match(code) or _HEBREW_VERB_KEY_RE.match(code)
                or is_hebrew_verb(code) or shorten(code) != code)


def _link(book: str, page: str, text: str) -> str:
    return f"<a href='k-{book} {page}'>{text}</a>"


@cache
def _term_re(terms: frozenset[str]) -> re.Pattern[str]:
    # Longest first, so "passive participle" isn't taken for "passive"
    longest_first = sorted(terms, key=lambda term: (-len(term), term))
    return re.compile(rf"\b(?:{'|'.join(map(re.escape, longest_first))})\b(?!’)", re.IGNORECASE)


def link_grammar(code: str, definition: str) -> str:
    """A dictionary entry with the first mention of each grammatical term
    linked to its page in the HebrewGrammar or GreekGrammar book."""
    if code in SHARED_CODES:
        page = _SHARED_PAGES[code]
        links = f"{_link(HEBREW_BOOK, page, 'Hebrew')} · {_link(GREEK_BOOK, page, 'Greek')}"
        return definition.replace('</p>', f'<br/> <b>Grammar:</b> {links}</p>')

    book, pages = (HEBREW_BOOK, HEBREW_PAGES) if is_hebrew(code) else (GREEK_BOOK, GREEK_PAGES)
    if book == HEBREW_BOOK:
        pages = pages | next((kind for pattern, kind in _HEBREW_KINDS if pattern.match(code)), {})
        if code.startswith('V-Q'):
            # "Qal passive participle" here is the Qal's, not the Qal passive's
            pages = {term: page for term, page in pages.items() if term != 'qal passive'}
    term_re = _term_re(frozenset(pages))
    linked: set[str] = set()

    def link_term(m: re.Match[str]) -> str:
        page = pages[m.group().lower()]
        if page in linked:
            return m.group()
        linked.add(page)
        return _link(book, page, m.group())

    def link_text(html: str) -> str:
        return ''.join(part if part.startswith('<') else term_re.sub(link_term, part)
                       for part in _TAG_RE.split(html))

    lines = []
    for line in definition.split('<br/>'):
        label = _LABEL_RE.match(line.removeprefix('<p>'))
        if line.lstrip().startswith('<i>') or (label and label[2] in ('Stem', 'Conjugation')):
            # The heading has the term; the rest explains it by naming others
            lines.append(line)
        elif label and label[2] != 'Pronoun suffix':
            start = line.index(label[3]) + len(label[3])
            lines.append(line[:start] + link_text(line[start:]))
        else:
            lines.append(link_text(line))
    return '<br/>'.join(lines)
