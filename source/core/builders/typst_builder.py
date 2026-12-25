"""Format builders for Typst sources, standard PDFs, and Print-on-Demand (PoD) packages."""

from __future__ import annotations

from pathlib import Path
import shutil
import subprocess
import tempfile

from source.core.gen_pod import PodDimensions, build_pod_cover
from source.core.gen_typst import render_typst_file
from source.core.paths import TYPST_LIB_DIR
from source.core.publishing import BuildJob


def ensure_typst_installed() -> None:
    """Verifies that the 'typst' CLI binary is available on the system PATH."""
    if shutil.which("typst") is None:
        raise RuntimeError(
            "The 'typst' binary was not found on your PATH. "
            "Please install Typst (e.g. via 'winget install Typst.Typst', "
            "'brew install typst', or https://github.com)."
        )


def _write_rendered_typst(out_dir: Path, job: BuildJob, *, pod: bool = False) -> None:
    """Renders all parsed .typ files into out_dir (monolingual or bilingual)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    for filename, blocks in job.parsed_files.items():
        rendered = render_typst_file(
            filename=filename,
            blocks=blocks,
            translations=job.get_trans(Path(filename).stem),
            source_lang=job.source_lang,
            target_lang=job.target_lang,
            watermark=job.watermark,
            bilingual=job.bilingual,
            pod=pod,
        )
        target_file = out_dir / filename
        target_file.parent.mkdir(parents=True, exist_ok=True)
        target_file.write_text(rendered, encoding="utf-8")


def build_typst_sources_format(out_dir: Path, job: BuildJob) -> None:
    """Reconstructs translated .typ files for a target language."""
    _write_rendered_typst(out_dir, job)
    print(f"[typst:{job.lang_tag}] Updated sources in '{out_dir}'.")


def _compile_pdf(pdf_out: Path, job: BuildJob, *, pod: bool = False) -> None:
    """Compiles a print-ready PDF (monolingual or bilingual) inside an isolated temporary root."""
    pdf_out.parent.mkdir(parents=True, exist_ok=True)
    ensure_typst_installed()

    with tempfile.TemporaryDirectory(prefix="bookflow_typst_") as tmp_dir:
        tmp_root = Path(tmp_dir)

        if job.bilingual or pod:
            _write_rendered_typst(tmp_root, job, pod=pod)
        else:
            if job.typst_source_dir is None:
                raise ValueError(
                    "job.typst_source_dir must not be None when copying Typst sources."
                )
            shutil.copytree(job.typst_source_dir, tmp_root, dirs_exist_ok=True)

        book_images_dir = job.base_dir / "images"
        if book_images_dir.is_dir():
            shutil.copytree(book_images_dir, tmp_root / "images", dirs_exist_ok=True)

        target_lib = tmp_root / "lib"
        target_lib.mkdir(parents=True, exist_ok=True)
        for typ_file in TYPST_LIB_DIR.glob("*.typ"):
            shutil.copy2(typ_file, target_lib / typ_file.name)

        if job.watermark is not None and not job.bilingual and not pod:
            main_typ = tmp_root / "main.typ"
            if main_typ.is_file():
                safe_buyer = job.watermark.buyer_name.replace("\\", "\\\\").replace('"', '\\"')
                safe_order = job.watermark.order_id.replace("\\", "\\\\").replace('"', '\\"')
                safe_fp = job.watermark.fingerprint.replace("\\", "\\\\").replace('"', '\\"')
                wm_snippet = (
                    f'\n#set page(footer: align(center, text(size: 7pt, fill: luma(120), '
                    f'"{safe_buyer} • {safe_order} • {safe_fp}")))\n'
                )
                existing = main_typ.read_text(encoding="utf-8")
                main_typ.write_text(wm_snippet + existing, encoding="utf-8")

        result = subprocess.run(
            [
                "typst",
                "compile",
                "--root",
                str(tmp_root),
                str(tmp_root / "main.typ"),
                str(pdf_out),
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=120,
        )

    if result.returncode != 0:
        raise RuntimeError(
            f"[pdf:{job.lang_tag}] Typst compilation failed (exit {result.returncode}):\n{result.stderr}"
        )
    print(f"[pdf:{job.lang_tag}] Built PDF at '{pdf_out}'.")

def build_pdf_format(pdf_out: Path, job: BuildJob) -> None:
    """Builds a standard digital PDF."""
    _compile_pdf(pdf_out, job, pod=False)


def build_pod_format(pod_interior_out: Path, job: BuildJob) -> None:
    """Compiles a PoD interior PDF and a matching dynamic-spine full-wrap cover PDF."""
    _compile_pdf(pod_interior_out, job, pod=True)
    if not pod_interior_out.is_file():
        return

    book_cover_tpl = job.base_dir / "cover.typ"
    cover_template = (
        book_cover_tpl
        if book_cover_tpl.is_file()
        else (TYPST_LIB_DIR / "pod-cover.typ")
    )
    cover_out = pod_interior_out.with_name(f"{pod_interior_out.stem}_cover.pdf")
    dims = job.pod_dims if job.pod_dims is not None else PodDimensions()

    pages, spine_mm = build_pod_cover(
        cover_typ_template=cover_template,
        interior_pdf=pod_interior_out,
        output_cover_pdf=cover_out,
        title=job.book_title,
        subtitle=job.meta.get("book-subtitle", ""),
        author=job.meta.get("book-author", ""),
        blurb=job.meta.get("book-blurb", ""),
        isbn=job.meta.get("book-isbn", ""),
        dims=dims,
        typst_root=TYPST_LIB_DIR.parent,
    )
    print(
        f"[pod:{job.lang_tag}] Built interior ({pages} pages) + cover "
        f"(spine {spine_mm} mm) at '{cover_out}'."
    )
