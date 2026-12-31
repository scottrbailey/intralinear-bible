"""
main.py — Intralinear Bible module builder

Usage:
    python main.py [config.yaml] [--format FORMAT] [--mode MODE] [--composer SOURCE]

    Files go to a folder per format in config.yaml's output.dir:
    output/esword, output/mysword, output/mybible and output/osis.

    --format    esword     e-Sword LT (.bbli)          [default]
                mysword    MySword (.bbl.mybible)
                mybible    MyBible MP (.SQLite3): BRI+, or BFI+
                           with --mode forward; other modes are ignored
                osis       OSIS XML
                all        e-Sword, MySword and MyBible (not OSIS)

    --mode      intralinear   BTB-L1/L2/L3 (beginner tiers), all three
                              together                              [default]
                L1/L2/L3      one BTB tier alone
                forward       forward interlinear: source words in their own
                              reading order, English below. Table composer
                              only (AlignmentComposer's SOURCE_TO_TARGET join
                              isn't implemented yet)
                reverse       reverse interlinear: English-primary columns,
                              source words below
                interlinear   reverse and forward together, BRI+ and BFI+
                all           every mode the format has
                --format all builds every mode if --mode isn't given, and
                skips a format that doesn't have the mode (MyBible has no
                BTB levels).
                Each mode can have its own settings in config.yaml's "modes".

    --composer  alignment  live join across macula-hebrew/macula-greek/
                           Alignments
                table      read table_db (built by utils/import_bsb_table.py)
                           instead
                Default: config.yaml's "composer" key if set, otherwise
                auto-detected from whether table_db exists on disk — so with
                a database built, no config change is needed at all. Either
                config key or this flag forces one path over the other.

    --zip       Also zip each of this run's output files into its own
                archive: the file name minus its last extension, plus .zip
                (output/esword/BTB-L1.zip for e-Sword's BTB-L1.bbli,
                output/mysword/BTB-L1.bbl.zip for MySword's BTB-L1.bbl.mybible;
                MyBible's two files go together in BRI.mybible.zip,
                and an interlinear's morphology dictionary with its module),
                alongside the originals. MySword's interlinears also get the
                grammars their dictionaries link to, HebrewGrammar.bok.mybible
                and GreekGrammar.bok.mybible, if they are in local/.

    --sample    Also write sample_{format}_{module}.html for each module: its
                CSS and first verse per testament, to look at in a browser.

    --test      Quick-render mode: restrict to Genesis chapter 1 (known
                trouble spots from earlier testing) and Matthew chapters 1-5
                (5 opens the Sermon on the Mount, exercising the
                words-of-Christ red-letter feature; 1-4 included because
                e-Sword's own chapter picker won't let you navigate into a
                book at all if chapter 1 is missing), overriding
                config.yaml's "books"/"chapters" keys in memory (the file
                itself is untouched). For fast iteration on layout/CSS
                changes without a full-Bible build.

Examples:
    python main.py
    python main.py config_nt.yaml --format mysword
    python main.py --format all
    python main.py --format all --mode interlinear --zip
    python main.py --composer table
    python main.py --format mysword --zip
    python main.py --format mysword --mode L2 --test
"""

import argparse
import shutil
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory

import yaml

from mode_settings import FORWARD, INTRALINEAR, MODES, REVERSE, ModeSettings, resolve_modes
from models import MappingDirection
from composer import AlignmentComposer
from table_composer import TableComposer, has_lemma_table
from utils.build_rmac_module import build_modules, dictionary_file
from verse_formatter import (
    ESwordLemmaFormatter,
    ESwordLemmaDetailFormatter,
    ESwordReverseInterlinearFormatter,
    ESwordForwardInterlinearFormatter,
    MySwordLemmaFormatter,
    MySwordLemmaDetailFormatter,
    MySwordScriptFormatter,
    MySwordReverseInterlinearFormatter, ESwordScriptFormatter,
    MySwordForwardInterlinearFormatter,
    MyBibleForwardInterlinearFormatter,
    MyBibleReverseInterlinearFormatter,
)
from esword_writer import ESwordWriter
from mybible_writer import MyBibleWriter
from mysword_writer import MySwordWriter
from osis_writer import OSISWriter


# ----------------------------------------------------------------- config

def load_config(path: str = "config.yaml", composer_override: str = None) -> dict:
    """Load and resolve pipeline configuration from YAML file."""
    with open(path, encoding="utf-8") as f:
        cfg = yaml.safe_load(f)

    cfg["mode_settings"] = resolve_modes(cfg)
    translation = cfg["translation"]
    cfg["table_db"] = Path(cfg.get("table_db", "data/bsb_tables.db"))

    composer = composer_override or cfg.get("composer")
    if not composer:
        # Auto-detect: prefer the precomputed database when it's actually
        # there — far cheaper than a live source/alignment/target join —
        # and only fall back to 'alignment' when no database has been built
        # yet. An explicit 'composer' key (or --composer) always wins over
        # this, so you can still force 'alignment' with a database present.
        composer = "table" if cfg["table_db"].exists() else "alignment"
    cfg["composer"] = composer

    if cfg["composer"] == "alignment":
        data_root = Path(cfg.get("data_root", "../"))
        for testament in ("ot", "nt"):
            src = cfg["sources"][testament]
            for key in ("source", "alignment", "target"):
                src[key] = data_root / src[key]
    # else: table_db is already resolved above, and the 'sources' block
    # (macula-hebrew/macula-greek/Alignments paths) is left untouched, so
    # nothing downstream ever reads or loads those text sources.

    cfg["annotations"] = Path(cfg.get("annotations", "data/bsb_annotations.json"))
    cfg["crossrefs"]   = Path(cfg.get("crossrefs", "data/bsb_xrefs.json"))
    cfg["output"]["dir"] = Path(cfg["output"]["dir"])

    cfg["abbrev"] = {
        "intralinear":         f"{translation}i",
        "intralinear_stacked": f"{translation}is",
        "interlinear":         f"{translation}ri+",
    }

    return cfg


def parse_args():
    parser = argparse.ArgumentParser(
        description="Build an intralinear/interlinear Bible module."
    )
    parser.add_argument(
        "config", nargs="?", default="config.yaml",
        help="Path to YAML config file (default: config.yaml)",
    )
    parser.add_argument(
        "--format", dest="output_format",
        choices=["esword", "mysword", "mybible", "osis", "all"], default="esword",
        help="Output format (default: esword); 'all' builds for e-Sword, "
             "MySword and MyBible, but not OSIS",
    )
    parser.add_argument(
        "--mode", dest="render_mode",
        choices=["intralinear", "forward", "reverse", "all", "L1", "L2", "L3",
                 "intra", "fwd", "rev", "interlinear", "inter"],
        default=None,
        help="Render mode (default: intralinear, which builds all three BTB "
             "tiers together; with --format all, every mode); "
             "L1/L2/L3 build a single tier alone; 'interlinear' builds "
             "reverse and forward together; 'all' builds every mode "
             "the format has",
    )
    parser.add_argument(
        "--composer", dest="composer", choices=["alignment", "table"], default=None,
        help="Data source (default: config.yaml's 'composer' key if set, "
             "otherwise auto-detected from whether table_db exists on disk); "
             "overrides both if given",
    )
    parser.add_argument(
        "--zip", action="store_true",
        help="Also zip each output file into its own archive in the output directory",
    )
    parser.add_argument(
        "--sample", action="store_true",
        help="Also write an HTML sample of each module (its CSS and first "
             "verse per testament) to look at in a browser",
    )
    parser.add_argument(
        "--test", action="store_true",
        help="Quick-render mode: restrict to Genesis chapter 1 and Matthew "
             "chapters 1-5 (5 opens the Sermon on the Mount for red-letter "
             "testing; 1-4 included since e-Sword's chapter picker needs "
             "chapter 1 present to navigate into a book at all), overriding "
             "config.yaml's 'books'/'chapters' keys in memory (the file "
             "itself is untouched). For fast iteration on layout/CSS changes "
             "without a full-Bible build.",
    )
    args = parser.parse_args()

    # Normalize aliases
    if args.render_mode == 'intra':
        args.render_mode = 'intralinear'
    elif args.render_mode == 'fwd':
        args.render_mode = FORWARD
    elif args.render_mode == 'inter':
        args.render_mode = INTERLINEAR
    elif args.render_mode == 'rev':
        args.render_mode = 'reverse'

    return args


# ----------------------------------------------------------------- writer factory

# The modes each format has. The first is what it builds when the requested one
# isn't among them.
FORMAT_MODES = {
    'esword':  (INTRALINEAR, REVERSE, FORWARD),
    'mysword': (INTRALINEAR, REVERSE, FORWARD),
    'mybible': (REVERSE, FORWARD),
    'osis':    (INTRALINEAR,),
}
ALL_FORMATS = ('esword', 'mysword', 'mybible')   # --format all
BTB_LEVELS  = ('L1', 'L2', 'L3')
INTERLINEAR = 'interlinear'                      # --mode for both of these
INTERLINEAR_MODES = (REVERSE, FORWARD)


def plan_builds(output_format: str, render_mode: str | None) -> list[tuple[str, str]]:
    """The (format, mode) pairs a run builds, each a single format and mode.
    render_mode None is a run without --mode."""
    def has(fmt: str, mode: str) -> bool:
        return (INTRALINEAR if mode in BTB_LEVELS else mode) in FORMAT_MODES[fmt]

    if output_format == 'all':
        modes = (MODES if render_mode in (None, 'all') else
                 INTERLINEAR_MODES if render_mode == INTERLINEAR else (render_mode,))
        return [(fmt, mode) for fmt in ALL_FORMATS for mode in modes if has(fmt, mode)]
    if render_mode == 'all':
        return [(output_format, mode) for mode in FORMAT_MODES[output_format]]
    if render_mode == INTERLINEAR and has(output_format, REVERSE):
        return [(output_format, mode) for mode in INTERLINEAR_MODES]
    if render_mode is None or not has(output_format, render_mode):
        render_mode = FORMAT_MODES[output_format][0]
    return [(output_format, render_mode)]


def writer_modes(output_format: str, render_mode: str | None) -> list[str]:
    """The modes (mode_settings.MODES) a run builds modules for."""
    built = {INTRALINEAR if mode in BTB_LEVELS else mode
             for _, mode in plan_builds(output_format, render_mode)}
    return [mode for mode in MODES if mode in built]


def build_writers(output_format: str, render_mode: str | None,
                  settings: dict[str, ModeSettings], version: str,
                  sample: bool = False) -> list:
    """Return a list of configured writers for the requested format/mode,
    each using its own mode's settings."""
    builds = plan_builds(output_format, render_mode)
    if len(builds) > 1:
        return [writer for fmt, mode in builds
                for writer in build_writers(fmt, mode, settings, version, sample)]
    [(output_format, render_mode)] = builds

    def esword(profile_cls, mode: str = INTRALINEAR):
        return ESwordWriter(profile_cls(settings[mode].transliterator()),
                            version=version, sample=sample, **settings[mode].output)

    def mysword(profile_cls, mode: str = INTRALINEAR, **extra):
        return MySwordWriter(profile_cls(settings[mode].transliterator()),
                             version=version, sample=sample, **settings[mode].output, **extra)

    def mybible(profile_cls=MyBibleReverseInterlinearFormatter, mode: str = REVERSE):
        return MyBibleWriter(profile_cls(settings[mode].transliterator()),
                             version=version, sample=sample, **settings[mode].output)

    def osis():
        return OSISWriter(transliterate=settings[INTRALINEAR].transliterator())

    if output_format == 'mybible':
        if render_mode == 'forward':
            return [mybible(MyBibleForwardInterlinearFormatter, FORWARD)]
        return [mybible()]

    if output_format == 'esword':
        if render_mode == 'intralinear':
            return [esword(ESwordLemmaFormatter), esword(ESwordLemmaDetailFormatter),
                    esword(ESwordScriptFormatter)]
        elif render_mode == 'L1':
            return [esword(ESwordLemmaFormatter)]
        elif render_mode == 'L2':
            return [esword(ESwordLemmaDetailFormatter)]
        elif render_mode == 'L3':
            return [esword(ESwordScriptFormatter)]
        elif render_mode == 'forward':
            return [esword(ESwordForwardInterlinearFormatter, FORWARD)]
        else:  # reverse
            return [esword(ESwordReverseInterlinearFormatter, REVERSE)]

    if output_format == 'mysword':
        if render_mode == 'intralinear':
            return [mysword(MySwordLemmaFormatter), mysword(MySwordLemmaDetailFormatter),
                    mysword(MySwordScriptFormatter)]
        elif render_mode == 'L1':
            return [mysword(MySwordLemmaFormatter)]
        elif render_mode == 'L2':
            return [mysword(MySwordLemmaDetailFormatter)]
        elif render_mode == 'L3':
            return [mysword(MySwordScriptFormatter)]
        elif render_mode == 'forward':
            # rtl_ot: forward interlinear reorders Hebrew into its own
            # (right-to-left) word order, unlike intralinear/reverse
            # interlinear where English stays the primary, left-to-right
            # reading order regardless of source language.
            return [mysword(MySwordForwardInterlinearFormatter, FORWARD, rtl_ot=True)]
        else:  # reverse
            return [mysword(MySwordReverseInterlinearFormatter, REVERSE)]

    # osis
    return [osis()]


# ----------------------------------------------------------------- lemma check

# Tiers whose output depends on strongs_lemma (L1's primary line, L2's helper
# line). Without it they still build -- every lemma falls back to the word's
# own transliteration -- but L2 loses its helper text entirely, silently.
LEMMA_TIERS = frozenset({'BTB-L1', 'BTB-L2'})


def lemma_warning(config: dict, writers: list) -> str | None:
    """A warning message if this run builds an L1/L2 module without lemma
    data to fill it, else None."""
    tiers = sorted({writer_abbreviation(w) for w in writers} & LEMMA_TIERS)
    if not tiers:
        return None
    names = '/'.join(tiers)
    if config['composer'] != 'table':
        return (f"WARNING: {names} built with the '{config['composer']}' composer, "
                f"which has no lemma data -- lemma lines fall back to each word's "
                f"own transliteration (L2's helper line will be blank).")
    if not has_lemma_table(config['table_db']):
        return (f"WARNING: {config['table_db']} has no strongs_lemma table -- {names} "
                f"lemma lines fall back to each word's own transliteration (L2's "
                f"helper line will be blank). Run utils/import_lemma_table.py.")
    return None


# ----------------------------------------------------------------- zip

def writer_abbreviation(writer) -> str:
    """A writer's module abbreviation (BTB-L1, BRI+, ...) -- MySword/e-Sword
    writers carry it on their profile (formatter instance); OSISWriter has
    no profile and carries it directly on itself."""
    return getattr(writer, 'profile', writer).abbreviation


def zip_outputs(writers: list) -> list[Path]:
    """Zip each writer's finished module into its own archive beside it (see
    BibleWriter.zip_name). One module's formats share an abbreviation, so the
    names keep their archives apart. An interlinear's archive also gets its
    morphology dictionary, built here and put beside the module, and any
    writer.zip_extras. Returns the archives' paths."""
    dictionaries = [dictionary_file(getattr(writer, 'profile', None)) for writer in writers]
    if any(dictionaries):
        with TemporaryDirectory() as folder:
            built = {path.name: path for path in build_modules(Path(folder))}
            for writer, dictionary in zip(writers, dictionaries):
                if dictionary:
                    shutil.copyfile(built[dictionary], writer.output_path.with_name(dictionary))

    zips = []
    missing: dict[Path, None] = {}    # in order, each once
    for writer, dictionary in zip(writers, dictionaries):
        files = list(writer.output_files)
        if dictionary:
            files.append(writer.output_path.with_name(dictionary))
        zip_path = writer.output_path.with_name(writer.zip_name)
        with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zf:
            for path in files:
                zf.write(path, arcname=path.name)
            extras = {name: path for name, path in writer.zip_extras.items() if path.exists()}
            for name, path in extras.items():
                zf.write(path, arcname=name)
            missing |= {path: None for path in writer.zip_extras.values() if not path.exists()}
        print(f"Zipped {', '.join([*(p.name for p in files), *extras])} to {zip_path}")
        zips.append(zip_path)
    for path in missing:
        print(f"WARNING: {path} not found -- left out of the zip files.")
    return zips


# ----------------------------------------------------------------- main

def write_modules(direction: MappingDirection, writers: list, modes: list[str],
                  config: dict) -> None:
    """Read the Bible once in this direction and write each writer's module."""
    # The composer loads headers/notes/cross-references once for all writers,
    # so it needs whatever any mode wants; each writer then drops what its own
    # mode has turned off.
    settings = config['mode_settings']
    config = {**config, 'output': {
        **config['output'],
        **{key: max(settings[m].output[key] or 0 for m in modes)
           for key in ('headers', 'notes', 'xref')}}}

    if config["composer"] == "table":
        composer = TableComposer(config["table_db"], config=config, direction=direction)
    else:
        composer = AlignmentComposer(config, direction=direction)

    for writer in writers:
        writer.open(config['output']['dir'] / writer.format_name)
    for osis_ref, tokens, header, xrefs in composer.iter_verses():
        for writer in writers:
            writer.add_verse(osis_ref, tokens, header=header, xrefs=xrefs)
    for writer in writers:
        writer.write()


def main():
    args   = parse_args()
    config = load_config(args.config, composer_override=args.composer)

    if args.test:
        config['books']    = ['Gen', 'Matt']
        config['chapters'] = {'Gen': 1, 'Matt': 5}
        print("--test: restricting to Genesis 1 and Matthew 1-5")

    print(f"Config: {args.config}")
    print(f"Translation: {config['translation']} v{config['version']}")
    print(f"Format: {args.output_format}  Mode: {args.render_mode or 'default'}  Composer: {config['composer']}")

    settings = config['mode_settings']
    builds   = plan_builds(args.output_format, args.render_mode)
    if len(builds) > 1 and args.render_mode in (None, 'all', INTERLINEAR) and config['composer'] != 'table':
        print("WARNING: leaving out the forward interlinear (BFI+), which needs the 'table' composer.")
        builds = [(fmt, mode) for fmt, mode in builds if mode != FORWARD]
    for mode in MODES:
        if mode in {m for fmt, built in builds for m in writer_modes(fmt, built)}:
            print(f"Settings, {mode}: {settings[mode]}")

    # The forward interlinears need the Bible in its own word order and the
    # rest in English order, so a run with both reads it twice.
    passes = []
    for direction, forward in ((MappingDirection.TARGET_TO_SOURCE, False),
                               (MappingDirection.SOURCE_TO_TARGET, True)):
        chosen = [(fmt, mode) for fmt, mode in builds if (mode == FORWARD) is forward]
        if chosen:
            passes.append((
                direction,
                [writer for fmt, mode in chosen
                 for writer in build_writers(fmt, mode, settings, config['version'], args.sample)],
                [m for fmt, mode in chosen for m in writer_modes(fmt, mode)]))
    writers = [writer for _, group, _ in passes for writer in group]

    warning = lemma_warning(config, writers)
    if warning:
        print(warning)

    for direction, group, modes in passes:
        write_modules(direction, group, modes, config)

    if args.zip:
        zip_outputs(writers)


if __name__ == '__main__':
    main()
