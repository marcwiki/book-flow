"""Format builder for standards-compliant EPUB 3 packages."""

from __future__ import annotations

from pathlib import Path

from source.core.gen_epub import build_epub
from source.core.gen_html import render_html_fragment
from source.core.publishing import BuildJob


def build_epub_format(epub_out: Path, job: BuildJob) -> None:
    """Packages all chapters, cover art, and stylesheet into an EPUB 3 file."""
    book_author = job.meta.get("book-author", "Book-Flow")
    cover_file = job.base_dir / "images" / "cover.jpeg"
    base_ctx = job.make_context(html_ext=".xhtml", toc_tag="div")

    epub_chapters = [
        (
            stem,
            render_html_fragment(
                blocks,
                job.make_context(trans, html_ext=".xhtml", toc_tag="div"),
            ),
        )
        for stem, blocks, trans in job.iter_chapters()
    ]

    build_epub(
        epub_path=epub_out,
        title=job.book_title,
        author=book_author,
        chapters=epub_chapters,
        css_path=job.master_css,
        cover_path=cover_file if cover_file.is_file() else None,
        ctx=base_ctx,
    )
    print(f"[epub:{job.lang_tag}] Packaged {len(epub_chapters)} chapters into '{epub_out}'.")
