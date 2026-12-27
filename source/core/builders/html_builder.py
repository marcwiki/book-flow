"""Format builder for multi-chapter and single-page HTML editions."""

from __future__ import annotations

from pathlib import Path
import shutil

from source.core.gen_html import render_html_fragment, wrap_html_document
from source.core.publishing import BuildJob


def _copy_readonly(src: Path, dst: Path) -> None:
    """Copies a file and marks the destination as read-only."""
    if not src.is_file():
        return
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists():
        dst.chmod(0o644)
    shutil.copy2(src, dst)
    dst.chmod(0o444)


def build_html_format(html_dir: Path, job: BuildJob) -> None:
    """Generates both per-chapter HTML files and a combined single-page HTML edition."""
    html_dir.mkdir(parents=True, exist_ok=True)
    book_out_root = html_dir.parent
    css_name = job.master_css.name
    _copy_readonly(job.master_css, book_out_root / css_name)

    all_sections_html: list[str] = []
    base_ctx = job.make_context(use_labels=False)

    for stem, blocks, trans in job.iter_chapters():
        chapter_ctx = job.make_context(trans, use_labels=True)
        chapter_doc = wrap_html_document(
            job.book_title,
            job.target_lang,
            render_html_fragment(blocks, chapter_ctx),
            stylesheet=f"../{css_name}",
            ctx=chapter_ctx,
        )
        (html_dir / f"{stem}.html").write_text(chapter_doc, encoding="utf-8")

        single_ctx = job.make_context(trans, use_labels=False)
        single_fragment = render_html_fragment(blocks, single_ctx)
        all_sections_html.append(
            f'<section id="file-{stem}">\n{single_fragment}\n</section>'
        )

    stem_base = html_dir.name.removesuffix("_html")
    full_book_path = book_out_root / f"{stem_base}.html"
    full_book_doc = wrap_html_document(
        job.book_title,
        job.target_lang,
        "\n<hr>\n".join(all_sections_html),
        stylesheet=css_name,
        ctx=base_ctx,
    )
    full_book_path.write_text(full_book_doc, encoding="utf-8")
    print(
        f"[html:{job.lang_tag}] Built {len(all_sections_html)} chapters in '{html_dir}'"
        f" + '{full_book_path}'."
    )
