"""Registry mapping config output keys to format builder functions."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from source.core.publishing import BuildJob
from .epub_builder import build_epub_format
from .html_builder import build_html_format
from .obsidian_builder import build_obsidian_format
from .typst_builder import (
    build_pdf_format,
    build_pod_format,
    build_typst_sources_format,
)

FormatBuilder = Callable[[Path, BuildJob], None]

# Maps config output key -> (builder_fn, is_bilingual)
FORMAT_BUILDERS: dict[str, tuple[FormatBuilder, bool]] = {
    "typst": (build_typst_sources_format, False),
    "pdf": (build_pdf_format, False),
    "pdf_bilingual": (build_pdf_format, True),
    "pdf_pod": (build_pod_format, False),
    "pdf_pod_bilingual": (build_pod_format, True),
    "html": (build_html_format, False),
    "html_bilingual": (build_html_format, True),
    "epub": (build_epub_format, False),
    "epub_bilingual": (build_epub_format, True),
    "obsidian": (build_obsidian_format, False),
    "obsidian_bilingual": (build_obsidian_format, True),
}
