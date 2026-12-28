"""
mode_settings.py — per-mode settings from config.yaml.

config.yaml's top-level "transliteration" and "output" blocks are shared by
every module. Its "modes" block lists only what one mode does differently:

    modes:
      reverse:
        transliteration:
          hebrew: null

Settings belong to a mode, never to one module: the three BTB levels are all
"intralinear" and can't drift apart, and a module comes out the same in every
app. Anything unrecognized is an error, so a typo can't be silently ignored.
"""

from collections.abc import Callable, Iterable
from dataclasses import dataclass

from translit import make_transliterator

INTRALINEAR = 'intralinear'   # BTB-L1/L2/L3 and OSIS
REVERSE     = 'reverse'       # BRI+
INTERLINEAR = 'interlinear'   # BFI+, BFI-OT+, BFI-NT+ (forward interlinear)
MODES = (INTRALINEAR, REVERSE, INTERLINEAR)

# Every setting a mode can change, with its default.
_TRANSLITERATION = {'hebrew': 'brill_simple', 'greek': 'SIMPLE',
                    'syllable_sep': None, 'stress_marker': None}
_OUTPUT = {'headers': 1, 'notes': 1, 'xref': 0, 'red_letter': 0}
_BLOCKS = {'transliteration': _TRANSLITERATION, 'output': _OUTPUT}
_SHARED_ONLY = {'output': {'dir'}}


@dataclass(frozen=True)
class ModeSettings:
    """One mode's final settings: the shared ones plus its own differences."""

    transliteration: dict
    output: dict

    def transliterator(self) -> Callable:
        """A transliterate() function using this mode's schemes."""
        t = self.transliteration
        return make_transliterator(
            hebrew_scheme=t['hebrew'], greek_scheme=t['greek'],
            syllable_sep=t['syllable_sep'], stress_marker=t['stress_marker'],
        )

    def __str__(self) -> str:
        values = {**self.transliteration, **self.output}
        return ', '.join(f"{k}={'null' if v is None else v}" for k, v in values.items())


def _block(parent: dict, name: str, where: str) -> dict:
    """parent[name] as a dict: an absent or empty block is {}."""
    value = parent.get(name)
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise ValueError(f"config: {where} must be a block of settings, not {value!r}")
    return value


def _check(names: Iterable, allowed: Iterable, where: str) -> None:
    """Raise ValueError if any name isn't allowed there."""
    unknown = [str(n) for n in names if n not in allowed]
    if unknown:
        raise ValueError(f"config: unknown name(s) in {where}: {', '.join(unknown)}. "
                         f"Allowed: {', '.join(sorted(allowed))}")


def resolve_modes(config: dict) -> dict[str, ModeSettings]:
    """Every mode's final settings from a loaded config.yaml. Raises
    ValueError on a mode or setting name that doesn't exist."""
    modes = _block(config, 'modes', 'modes')
    levels = [str(m) for m in modes if str(m).upper().removeprefix('BTB-') in ('L1', 'L2', 'L3')]
    if levels:
        raise ValueError(f"config: {', '.join(levels)} can't have settings of its own under "
                         f"modes: the BTB levels share '{INTRALINEAR}'")
    _check(modes, MODES, 'modes')

    shared = {}
    for name, defaults in _BLOCKS.items():
        block = _block(config, name, name)
        _check(block, defaults.keys() | _SHARED_ONLY.get(name, set()), name)
        shared[name] = {k: block.get(k, default) for k, default in defaults.items()}

    resolved = {}
    for mode in MODES:
        own = _block(modes, mode, f'modes.{mode}')
        _check(own, _BLOCKS, f'modes.{mode}')
        final = {}
        for name, defaults in _BLOCKS.items():
            where = f'modes.{mode}.{name}'
            block = _block(own, name, where)
            _check(block, defaults, where)
            final[name] = {**shared[name], **block}
        resolved[mode] = ModeSettings(**final)
    return resolved
