"""
main.py — Intralinear Bible module builder

Usage:
    python main.py [config.yaml] [--format FORMAT] [--mode MODE] [--composer SOURCE]

    --format    esword     e-Sword LT (.bbli)          [default]
                mysword    MySword (.bbl.mybible)
                mybible    MyBible MP (.SQLite3): BRI+, or the forward
                           interlinears BFI-OT+ and BFI-NT+ with --mode interlinear;
                           other modes are ignored
                osis       OSIS XML
                all        build every output target in one pass

    --mode      intralinear   BTB-L1/L2/L3 (beginner tiers), all three
                              together                              [default]
                L1/L2/L3      one BTB tier alone
                interlinear   forward interlinear: source words in their own
                              reading order, English glossed below. ROUGH
                              DRAFT -- layout/CSS not settled, table composer
                              only (AlignmentComposer's SOURCE_TO_TARGET join
                              isn't implemented yet)
                reverse       reverse interlinear: English-primary columns,
                              source words below
                Ignored when --format=all (fixed target-to-source set).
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
                (output/BTB-L1.zip for e-Sword's BTB-L1.bbli,
                output/BTB-L1.bbl.zip for MySword's BTB-L1.bbl.mybible;
                MyBible's two files go together in BRI.mybible.zip,
                and an interlinear's morphology dictionary with its module),
                alongside the originals.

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
    python main.py --composer table
    python main.py --format mysword --zip
    python main.py --format mysword --mode L2 --test
"""

import argparse
import zipfile
from pathlib import Path

import yaml

from mode_settings import INTERLINEAR, INTRALINEAR, REVERSE, ModeSettings, resolve_modes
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
    MyBibleForwardInterlinearNTFormatter,
    MyBibleForwardInterlinearOTFormatter,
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
        help="Output format (default: esword); 'all' builds every target",
    )
    parser.add_argument(
        "--mode", dest="render_mode",
        choices=["intralinear", "interlinear", "reverse", "L1", "L2", "L3", "intra", "inter", "rev"],
        default="intralinear",
        help="Render mode (default: intralinear, which builds all three BTB "
             "tiers together); L1/L2/L3 build a single tier alone; ignored "
             "when --format=all",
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
    elif args.render_mode == 'inter':
        args.render_mode = 'interlinear'
    elif args.render_mode == 'rev':
        args.render_mode = 'reverse'

    return args


# ----------------------------------------------------------------- writer factory

def writer_modes(output_format: str, render_mode: str) -> list[str]:
    """The modes (mode_settings.MODES) a run builds modules for."""
    if output_format == 'all':
        return [INTRALINEAR, REVERSE]
    if output_format == 'mybible':
        return [INTERLINEAR if render_mode == 'interlinear' else REVERSE]
    if output_format == 'osis' or render_mode in ('L1', 'L2', 'L3'):
        return [INTRALINEAR]
    return [render_mode]


def build_writers(output_format: str, render_mode: str,
                  settings: dict[str, ModeSettings], version: str) -> list:
    """Return a list of configured writers for the requested format/mode,
    each using its own mode's settings."""

    def esword(profile_cls, mode: str = INTRALINEAR):
        return ESwordWriter(profile_cls(settings[mode].transliterator()),
                            version=version, **settings[mode].output)

    def mysword(profile_cls, mode: str = INTRALINEAR, **extra):
        return MySwordWriter(profile_cls(settings[mode].transliterator()),
                             version=version, **settings[mode].output, **extra)

    def mybible(profile_cls=MyBibleReverseInterlinearFormatter, mode: str = REVERSE):
        return MyBibleWriter(profile_cls(settings[mode].transliterator()),
                             version=version, **settings[mode].output)

    def osis():
        return OSISWriter(transliterate=settings[INTRALINEAR].transliterator())

    if output_format == 'all':
        return [
            esword(ESwordLemmaFormatter),
            esword(ESwordLemmaDetailFormatter),
            esword(ESwordScriptFormatter),
            esword(ESwordReverseInterlinearFormatter, REVERSE),
            mysword(MySwordLemmaFormatter),
            mysword(MySwordLemmaDetailFormatter),
            mysword(MySwordScriptFormatter),
            mysword(MySwordReverseInterlinearFormatter, REVERSE),
            mybible(),
            osis(),
        ]

    if output_format == 'mybible':
        if render_mode == 'interlinear':
            return [mybible(MyBibleForwardInterlinearOTFormatter, INTERLINEAR),
                    mybible(MyBibleForwardInterlinearNTFormatter, INTERLINEAR)]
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
        elif render_mode == 'interlinear':
            return [esword(ESwordForwardInterlinearFormatter, INTERLINEAR)]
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
        elif render_mode == 'interlinear':
            # rtl_ot: forward interlinear reorders Hebrew into its own
            # (right-to-left) word order, unlike intralinear/reverse
            # interlinear where English stays the primary, left-to-right
            # reading order regardless of source language.
            return [mysword(MySwordForwardInterlinearFormatter, INTERLINEAR, rtl_ot=True)]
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
    morphology dictionary, built here. Returns the archives' paths."""
    dictionaries = [dictionary_file(getattr(writer, 'profile', None)) for writer in writers]
    if any(dictionaries):
        build_modules(writers[0].output_path.parent)

    zips = []
    for writer, dictionary in zip(writers, dictionaries):
        files = list(writer.output_files)
        if dictionary:
            files.append(writer.output_path.with_name(dictionary))
        zip_path = writer.output_path.with_name(writer.zip_name)
        with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zf:
            for path in files:
                zf.write(path, arcname=path.name)
        print(f"Zipped {', '.join(p.name for p in files)} to {zip_path}")
        zips.append(zip_path)
    return zips


# ----------------------------------------------------------------- main

def main():
    args   = parse_args()
    config = load_config(args.config, composer_override=args.composer)

    if args.test:
        config['books']    = ['Gen', 'Matt']
        config['chapters'] = {'Gen': 1, 'Matt': 5}
        print("--test: restricting to Genesis 1 and Matthew 1-5")

    print(f"Config: {args.config}")
    print(f"Translation: {config['translation']} v{config['version']}")
    print(f"Format: {args.output_format}  Mode: {args.render_mode}  Composer: {config['composer']}")

    settings = config['mode_settings']
    modes    = writer_modes(args.output_format, args.render_mode)
    for mode in modes:
        print(f"Settings, {mode}: {settings[mode]}")

    output_dir = config['output']['dir']
    writers    = build_writers(args.output_format, args.render_mode,
                               settings, config['version'])

    # The composer loads headers/notes/cross-references once for the whole
    # run, so it needs whatever any mode wants; each writer then drops what
    # its own mode has turned off.
    config['output'] = {**config['output'],
                        **{key: max(settings[m].output[key] or 0 for m in modes)
                           for key in ('headers', 'notes', 'xref')}}

    warning = lemma_warning(config, writers)
    if warning:
        print(warning)

    for writer in writers:
        writer.open(output_dir)

    # render_mode is ignored for --format=all (fixed target-to-source set),
    # so the forward-interlinear join is only requested for an explicit,
    # single-format --mode interlinear run.
    direction = (MappingDirection.SOURCE_TO_TARGET
                 if args.render_mode == 'interlinear' and args.output_format != 'all'
                 else MappingDirection.TARGET_TO_SOURCE)

    if config["composer"] == "table":
        composer = TableComposer(config["table_db"], config=config, direction=direction)
    else:
        composer = AlignmentComposer(config, direction=direction)
    for osis_ref, tokens, header, xrefs in composer.iter_verses():
        for writer in writers:
            writer.add_verse(osis_ref, tokens, header=header, xrefs=xrefs)

    for writer in writers:
        writer.write()

    if args.zip:
        zip_outputs(writers)


if __name__ == '__main__':
    main()
