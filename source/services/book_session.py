"""Book-domain base session specializing `BaseContainerSession` for `LivingBook`."""

from __future__ import annotations

from abc import ABC

from source.core.book.book_config import BookConfig
from source.core.container.session import BaseContainerSession, StateT
from source.core.book.living_book import LivingBook


class BookDomainSession(BaseContainerSession[StateT], ABC):
    """Shared base presenter for book-domain panels (Author, Translator, Review)."""

    def __init__(self, book: LivingBook) -> None:
        super().__init__(book)

    @property
    def book(self) -> LivingBook:
        return self.runtime  # type: ignore[return-value]

    def open_book(self, *, online: bool = True) -> StateT:
        """Backwards-compatible alias for `open(online=...)`."""
        return self.open(online=online)

    def load_book_config(self) -> BookConfig | None:
        return BookConfig.from_book(self.book)

    def detect_source_lang(self, requested: str | None = None, *, fallback: str = "de") -> str:
        if requested:
            return requested
        cfg = self.load_book_config()
        if cfg is not None:
            return cfg.source_lang
        src_dirs = sorted((self.book.workspace_dir / "typst").glob("src_*"))
        if src_dirs:
            return src_dirs[0].name.removeprefix("src_")
        return fallback
