"""
Short morphology keys for Hebrew and Aramaic, and the dictionary entries
they open.

Robinson's codes (RMAC) are Greek-only. The Hebrew additions used to be
either long abbreviations meant to be read on the page (`DIROBJM`,
`INTERJECTION`) or Greek approximations that lost the verb's stem,
conjugation and gender (`V-AAI-3S`). Here a tag is only a key, kept short
because long ones break the interlinear's layout; the dictionary entry
does the explaining.

A verb key is `V-` + stem + conjugation + person/gender/number:
Hifil wayyiqtol 3ms is `V-HW-3MS`. The two-letter middle can't collide with
Robinson's three-letter tense/voice/mood, and no two keys differ only by
case (MySword's dictionary table is `collate nocase`).

utils/import_bsb_table.py writes these keys and utils/build_rmac_module.py
writes the entries, both from the tables below, so a key can't be written
without a definition behind it.
"""

import re
from typing import NamedTuple


class Term(NamedTuple):
    """One stem or conjugation: how a definition names and explains it."""
    name: str
    traditional: str    # second name shown in parentheses, or ''
    explanation: str


STEMS: dict[str, Term] = {
    'Q': Term('Qal', '', 'the basic stem: simple action or state (“he broke”)'),
    'N': Term('Nifal', '', 'usually passive or reflexive of the Qal (“it was broken”)'),
    'P': Term('Piel', '', 'active; often intensive, repeated, or bringing about a state (“he shattered”)'),
    'U': Term('Pual', '', 'passive of the Piel (“it was shattered”)'),
    'H': Term('Hifil', '', 'usually causative (“he caused to…”)'),
    'O': Term('Hofal', '', 'passive of the Hifil (“he was caused to…”)'),
    'T': Term('Hitpael', '', 'usually reflexive or back-and-forth (“he sanctified himself”)'),
    'X': Term('Nithpael', '', 'rare; a blend of Nifal and Hitpael, reflexive or passive'),
    'Y': Term('Qal passive', '', 'rare; passive of the Qal'),
}

CONJUGATIONS: dict[str, Term] = {
    'P': Term('perfect', 'qatal', 'action viewed as a whole, usually past (“he did”)'),
    'W': Term('wayyiqtol', 'consecutive imperfect', 'the normal narrative past (“and he did…”)'),
    'I': Term('imperfect', 'yiqtol', 'incomplete, future, or habitual action (“he will do”, “he would do”)'),
    'V': Term('weqatal', 'consecutive perfect', 'next in sequence, often future or instruction (“and he will do…”)'),
    'C': Term('cohortative', '', 'wish or resolve, usually first person (“let me…”, “let us…”)'),
    'J': Term('jussive', '', 'wish or command, usually third person (“let him…”, “may he…”)'),
    'H': Term('imperfect with paragogic he', '', 'imperfect with an added <i>-ah</i> ending; often little change in meaning'),
    'M': Term('imperative', '', 'direct command (“do!”)'),
    'N': Term('infinitive construct', '', 'the ordinary infinitive (“to do”, “doing”), often after a preposition'),
    'A': Term('infinitive absolute', '', 'often strengthens a related verb (“he will <i>surely</i> do”)'),
    'R': Term('participle', '', 'ongoing action, or the one doing it (“doing”, “one who does”)'),
    'S': Term('passive participle', '', 'the state resulting from an action (“done”, “written”)'),
}

# BSB's own names -> keys. The "and" of ConjImperf is already tagged as its
# own Conj-w segment, so those forms share the plain imperfect's keys.
_BSB_STEMS = {
    'QAL': 'Q', 'NIFAL': 'N', 'NIPHAL': 'N', 'PIEL': 'P', 'PUAL': 'U',
    'HIFIL': 'H', 'HIPHIL': 'H', 'HOFAL': 'O', 'HOPHAL': 'O',
    'HITPAEL': 'T', 'HITHPAEL': 'T', 'NITHPAEL': 'X', 'QALPASS': 'Y',
}
_BSB_CONJUGATIONS = {
    'PERF': 'P', 'CONJPERF': 'V', 'CONSECIMPERF': 'W',
    'IMPERF': 'I', 'CONJIMPERF': 'I',
    'IMPERF.COHORT': 'C', 'CONJIMPERF.COHORT': 'C',
    'IMPERF.JUS': 'J', 'CONJIMPERF.JUS': 'J',
    'IMPERF.H': 'H', 'CONJIMPERF.H': 'H',
    'IMP': 'M', 'INF': 'N', 'INFABS': 'A',
    'PRTCPL': 'R', 'QALPASSPRTCPL': 'S',
}

# Person/gender/number each conjugation can take. Broader than the forms any
# one list attests: data/rmac_morph.csv lacks some Aramaic ones (3mp
# perfects, determinate participles).
SUFFIXES = ('1CS', '1CP', '2MS', '2FS', '2MP', '2FP', '3MS', '3FS', '3MP', '3FP')
_PARTICIPLE_TAILS = tuple(gn + state for state in ('', 'C', 'D')
                          for gn in ('MS', 'FS', 'MP', 'FP'))
_TAILS: dict[str, tuple[str, ...]] = {
    'P': SUFFIXES + ('3CP',), 'V': SUFFIXES + ('3CP',),
    'W': SUFFIXES, 'I': SUFFIXES, 'J': SUFFIXES, 'H': SUFFIXES,
    'C': ('1CS', '1CP', '3MS', '3FS'),
    'M': ('MS', 'FS', 'MP', 'FP'),
    'N': ('',), 'A': ('',),
    'R': _PARTICIPLE_TAILS, 'S': _PARTICIPLE_TAILS,
}

# Long code -> short key, by prefix (`DIROBJM-3MS` -> `OM-3MS`).
_RENAMED = {
    'CONJ-W': 'CW', 'DIROBJM': 'OM', 'INTERJECTION': 'INJ',
    'ADV-NEGPRT': 'NEG', 'N-PROPER': 'NP', 'NUMBER': 'NU',
}
# Renamed codes that BSB uses but rmac.json never had.
_EXTRA_RENAMED = ('N-PROPER-MSC', 'NUMBER-CPC', 'NUMBER-OFPC')

# BSB's abbreviations for two rare prefixes, read off every place they
# occur: Pr is the relative she- (Ecc 2:19, Sng 1:7, 3:7, Psa 136:23, Jon
# 1:7), Pg the question marker ha- (2Sa 15:35, Isa 58:5). `Pd` and `Pi`
# are too rare to be sure of, so they stay unresolved.
PREFIXES = {'PR': 'PRO-R', 'PG': 'INTERROG'}

# Codes both languages use, with a definition that suits both.
SHARED_CODES = frozenset({'ADV', 'CONJ', 'PREP'})

_ORDINALS = {'1': '1st', '2': '2nd', '3': '3rd'}
_GENDERS  = {'M': 'masculine', 'F': 'feminine', 'C': 'common'}
_NUMBERS  = {'S': 'singular', 'P': 'plural', 'D': 'dual'}
_STATES   = {'C': 'construct', 'D': 'determinate'}

_PERSON_RE  = re.compile(r'^([123])([MFC])([SP])$')
_NOMINAL_RE = re.compile(r'^(O?)([MFC])([SPD])([CD]?)$')
_FUSED_SUFFIX_RE = re.compile(r'-([123][MFC][SP])$')


def verb_key(segment: str) -> str | None:
    """The short key for one BSB Hebrew verb segment, or None if it isn't a
    form we have an entry for (`V-Hifil-ConsecImperf-3ms` -> `V-HW-3MS`)."""
    parts = segment.upper().split('-')
    if len(parts) not in (3, 4) or parts[0] != 'V':
        return None
    stem = _BSB_STEMS.get(parts[1])
    conjugation = _BSB_CONJUGATIONS.get(parts[2])
    tail = parts[3] if len(parts) == 4 else ''
    if stem is None or conjugation is None or tail not in _TAILS[conjugation]:
        return None
    return _join_verb_key(stem, conjugation, tail)


def is_hebrew_verb(segment: str) -> bool:
    """Whether a BSB parsing segment is a Hebrew/Aramaic verb. A Greek one
    has its tense/voice/mood where the stem name would be."""
    parts = segment.upper().split('-')
    return len(parts) > 1 and parts[0] == 'V' and parts[1] in _BSB_STEMS


def shorten(code: str) -> str:
    """A long Hebrew code's short key; any other code comes back unchanged."""
    for long, short in _RENAMED.items():
        if code == long or code.startswith(long + '-'):
            return short + code[len(long):]
    return code


def _join_verb_key(stem: str, conjugation: str, tail: str) -> str:
    return f'V-{stem}{conjugation}' + (f'-{tail}' if tail else '')


def describe_tail(tail: str) -> str | None:
    """Spell out a person/gender/number (`3MS`) or a noun-style ending
    (`MSC`, ordinal `OFS`); None if it's neither."""
    m = _PERSON_RE.match(tail)
    if m:
        person, gender, number = m.groups()
        return f'{_ORDINALS[person]} person {_GENDERS[gender]} {_NUMBERS[number]}'
    m = _NOMINAL_RE.match(tail)
    if m:
        ordinal, gender, number, state = m.groups()
        words = ['ordinal' if ordinal else '', _GENDERS[gender], _NUMBERS[number],
                 _STATES.get(state, '')]
        return ' '.join(w for w in words if w)
    return None


# Greek voice, tense and mood closest to each stem and conjugation. This is
# an approximation of function, not a translation of the form: Hebrew stems
# mark voice by derivation and its conjugations mark aspect. Perfect and
# wayyiqtol both read as simple past in narrative, so both are aorist; the
# jussive is an imperative because Greek, unlike English, has a 3rd person
# one (Gen 1:3 LXX, GENHQHTW); the cohortative is a subjunctive (Gen 1:26,
# POIHSWMEN).
_GREEK_VOICE = {'Q': 'A', 'P': 'A', 'H': 'A', 'N': 'P', 'U': 'P', 'O': 'P',
                'Y': 'P', 'T': 'M', 'X': 'M'}
_GREEK_TENSE_MOOD = {
    'P': ('A', 'I'), 'W': ('A', 'I'), 'I': ('F', 'I'), 'V': ('F', 'I'),
    'H': ('F', 'I'), 'C': ('A', 'S'), 'J': ('A', 'M'), 'M': ('A', 'M'),
    'N': ('A', 'N'), 'A': ('A', 'N'), 'R': ('P', 'P'), 'S': ('P', 'P'),
}
_GREEK_NAMES = {
    'tense': {'A': 'aorist', 'F': 'future', 'P': 'present'},
    'voice': {'A': 'active', 'P': 'passive', 'M': 'middle'},
    'mood':  {'I': 'indicative', 'S': 'subjunctive', 'M': 'imperative',
              'N': 'infinitive', 'P': 'participle'},
}


def greek_equivalent(stem: str, conjugation: str, tail: str) -> tuple[str, str] | None:
    """(RMAC code, its name) for the nearest Greek form, or None where Greek
    has nothing close (it has no 1st person imperative for a jussive)."""
    voice = 'P' if conjugation == 'S' else _GREEK_VOICE[stem]
    tense, mood = _GREEK_TENSE_MOOD[conjugation]
    if mood == 'N':
        ending = ''
    elif mood == 'P':
        ending = f'-N{tail[1]}{tail[0]}'
    elif conjugation == 'M':
        ending = f'-2{tail[1]}'
    elif conjugation == 'J' and tail[0] == '1':
        return None
    else:
        ending = f'-{tail[0]}{tail[2]}'
    name = ' '.join((_GREEK_NAMES['tense'][tense], _GREEK_NAMES['voice'][voice],
                     _GREEK_NAMES['mood'][mood]))
    return f'V-{tense}{voice}{mood}{ending}', name


def _verb_definition(stem: str, conjugation: str, tail: str,
                     rmac: dict[str, str]) -> str:
    s, c = STEMS[stem], CONJUGATIONS[conjugation]
    ending = describe_tail(tail)
    heading = f'Verb: {s.name} {c.name}' + (f', {ending}' if ending else '')
    name = c.name[0].upper() + c.name[1:] + (f' ({c.traditional})' if c.traditional else '')
    lines = [
        f'<b>{heading}</b>',
        f'<b>Stem:</b> {s.name}, {s.explanation}',
        f'<b>Conjugation:</b> {name}, {c.explanation}',
    ]
    if ending:
        label = 'Person, gender, number' if tail[0].isdigit() else 'Form'
        lines.append(f'<b>{label}:</b> {ending}')
    greek = greek_equivalent(stem, conjugation, tail)
    if greek and greek[0] in rmac:
        lines.append(f'<i>Nearest Greek equivalent: {greek[1]} ({greek[0]})</i>')
    return '<p>' + '<br/> '.join(lines) + '</p>'


def _with_suffix(definition: str, suffix: str) -> str:
    """Add the pronoun suffix a fused code carries but its entry omits."""
    return definition.replace(
        '</p>', f'<br/> <b>Pronoun suffix:</b> {describe_tail(suffix)}</p>')


_SHORT_DEFINITIONS = {
    'CW':  '<p><b>Conjunctive waw</b><br/> The prefix “and”; depending on '
           'context also “but”, “then”, “so” or “or”</p>',
    'OM':  '<p><b>Direct object marker</b> (<i>et</i>)<br/> Points to the '
           'verb’s object; not translated itself</p>',
    'NEG': '<p><b>Negative particle</b><br/> “not”, “no”</p>',
    'NP':  '<p><b>Proper name</b><br/> When the next word is also a name, '
           'the first part of a compound name such as <i>Tubal</i>-cain</p>',
    'ART': '<p><b>Definite article</b><br/> The prefix “the”</p>',
    'DIR': '<p><b>Directional or paragogic he</b><br/> An ending, <i>-ah</i>, '
           'usually “to” or “toward” a place (“to the ground”, “northward”); in '
           'poetry sometimes only a longer ending with little change in meaning</p>',
}


_RAW_ENDING_RE = re.compile(r'(?<= - )[a-z]{2,3}(?=</p>)')


def _spell_out_ending(definition: str) -> str:
    """rmac.json left some endings, mostly duals, as BSB's own letters:
    "Noun - fd" -> "Noun - feminine dual"."""
    def words(m: re.Match) -> str:
        if m.group() == 'mb':
            return 'masculine'      # see _renamed_definition
        return describe_tail(m.group().upper()) or m.group()
    return _RAW_ENDING_RE.sub(words, definition)


def _renamed_definition(old: str, new: str, rmac: dict[str, str]) -> str:
    base, _, tail = new.partition('-')
    if not tail:
        return _SHORT_DEFINITIONS.get(new) or rmac.get(new) or rmac[old]
    if _PERSON_RE.match(tail) and base != 'NU':
        return _with_suffix(_SHORT_DEFINITIONS[base], tail)
    ending = describe_tail(tail)
    if tail == 'MB':        # `N-proper-mb`, twice in BSB: surely a typo for "ms"
        ending = 'masculine'
    kind = {'NP': 'Proper name', 'NU': 'Number'}[base]
    return f'<p><b>{kind}</b><br/> <b>Form:</b> {ending}</p>'


def build_dictionary(rmac: dict[str, str]) -> dict[str, str]:
    """data/rmac.json plus every Hebrew key defined here.

    Nothing is removed: the old long codes stay, so modules built before the
    short keys still find their entries. Three faults in the old Hebrew
    entries are corrected: ART was described as the conjunctive waw, codes
    with a fused pronoun suffix never mentioned it, and some endings were
    never spelled out.
    """
    entries = {}
    for code, definition in rmac.items():
        definition = _spell_out_ending(definition)
        m = _FUSED_SUFFIX_RE.search(code)
        # PRO-3MS is a pronoun in its own right; its entry already says so.
        if m and not code.startswith('PRO-') and 'person' not in definition:
            definition = _with_suffix(definition, m.group(1))
        entries[code] = definition
    for code in ('ART', 'DIR'):
        entries[code] = _SHORT_DEFINITIONS[code]

    for old in (*rmac, *_EXTRA_RENAMED):
        new = shorten(old)
        # CONJ-W-N-MS and friends fuse a prefix that BSB always tags apart.
        if new != old and not new.startswith('CW-'):
            entries[new] = _renamed_definition(old, new, rmac)

    for suffix in SUFFIXES:
        entries[suffix] = f'<p><b>Pronoun suffix</b><br/> {describe_tail(suffix)}</p>'

    for stem in STEMS:
        for conjugation, tails in _TAILS.items():
            for tail in tails:
                entries[_join_verb_key(stem, conjugation, tail)] = (
                    _verb_definition(stem, conjugation, tail, rmac))
    return entries


_LABELLED_RE = re.compile(r'<b>([^<]+):</b>\s*(.*)')


def short_meaning(entry: str) -> str:
    """One dictionary entry as a single line of plain text, for apps that
    show a meaning beside the code: "Verb: Hifil wayyiqtol, 3rd person
    masculine singular", or "Verb, Present, Active, Indicative, 3rd person,
    Singular" for the Robinson entries."""
    lines = [line.strip() for line in re.split(r'<br\s*/?>', re.sub(r'</?p>', '', entry))]
    labelled = [m.groups() for m in map(_LABELLED_RE.match, lines) if m]
    parts = []
    if not _LABELLED_RE.match(lines[0]):
        # Our own entries open with a heading that sums them up, except for
        # what "Form" and "Pronoun suffix" add; the rest is explanation.
        parts.append(re.sub(r'<[^>]+>', '', lines[0]))
        if parts[0] == 'Pronoun suffix':
            parts.append(lines[1])
        labelled = [(label, value) for label, value in labelled
                    if label in ('Form', 'Pronoun suffix') and value not in parts[0]]
    elif any(label == 'Details' for label, _ in labelled):
        labelled = [(label, value) for label, value in labelled if label != 'Part of speech']

    for label, value in labelled:
        value = re.sub(r'<[^>]+>|\s*\([^()]*\)\s*$', '', value).strip()
        if not value:
            continue
        # Robinson marks the letters a code comes from: "definite arTicle"
        value = re.sub(r'\w*[a-zA-Z][A-Z]\w*', lambda m: m.group().lower(), value)
        if label == 'Person':
            value += ' person'
        elif label == 'Pronoun suffix':
            value = f'with {value} suffix'
        parts.append(value if parts else value[:1].upper() + value[1:])
    return ', '.join(parts)
