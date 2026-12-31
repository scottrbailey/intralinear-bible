"""
bible_writer.py

BibleWriter: abstract base for all Bible module writers.
"""

from abc import ABC, abstractmethod
from pathlib import Path


class BibleWriter(ABC):
    """Abstract base for all Bible module writers.

    A writer owns one output file and knows how to persist verses to it.
    Verse rendering is delegated to the VerseFormatter injected at construction.
    Concrete writers set self.output_path in open() to the file they'll
    produce, so callers (main.py's --zip) can find it after write().
    """

    format_name: str = 'output'   # its folder in the output directory
    output_path: Path | None = None

    @property
    def output_files(self) -> list[Path]:
        """Every file that makes up the finished module."""
        return [self.output_path]

    @property
    def zip_name(self) -> str:
        """Release archive name: the file name minus its last extension
        (BTB-L1.bbli -> BTB-L1.zip, BTB-L1.bbl.mybible -> BTB-L1.bbl.zip)."""
        return f'{self.output_path.stem}.zip'

    @property
    def zip_extras(self) -> dict[str, Path]:
        """Files that only the release archive carries, by their path in it.
        One that doesn't exist is left out, with a warning."""
        return {}

    @abstractmethod
    def open(self, output_dir: Path) -> None:
        """Open (or create) the output file inside output_dir."""

    @abstractmethod
    def add_verse(self, osis_ref: str, tokens: list,
                  header: str = None, xrefs: dict = None) -> None:
        """Render and persist one verse."""

    @abstractmethod
    def write(self) -> None:
        """Finalize and close the output file."""
