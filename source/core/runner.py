"""Orchestrates extraction and multi-format compilation (Typst, PDF, HTML, EPUB 3, Obsidian)."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from dataclasses import dataclass, replace
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import yaml

from .gen_epub import build_epub
from .gen_html import render_html_fragment, wrap_html_document
from .gen_typst import render_typst_file
from .i18n_props import export_all_properties, load_target_translations
from .models import (
    Block,
    CallBlock,
    DocNode,
    HeadingBlock,
    ParagraphBlock,
    RenderContext,
    TocEntry,
    WatermarkInfo,
    strip_label,
)
from .obsidian_tree import build_book_tree, render_book_tree_to_files
from .parser import parse_folder
from .paths import DEFAULT_CSS_PATH, TYPST_LIB_DIR
from .toc import build_book_toc
from .gen_pod import PodDimensions, build_pod_cover

TranslationLookup = Callable[[str], dict[str, str]]


@dataclass(frozen=True)
class BuildJob:
    """Encapsulates all shared configuration and data for building a single target edition."""

    base_dir: Path
    book_id: str
    book_prefix: str
    book_title: str
    source_lang: str
    target_lang: str
    included_typ_files: list[str]
    parsed_files: dict[str, list[Block]]
    get_trans: TranslationLookup
    meta: dict[str, str]
    toc_entries: list[TocEntry]
    label_to_stem: dict[str, str]
    master_css: Path
    watermark: WatermarkInfo | None
    bilingual: bool = False
    bilingual_breakpoint: int = 640
    pod_dims: PodDimensions = PodDimensions()

    @property
    def lang_tag(self) -> str:
        return (
            f"{self.source_lang}-{self.target_lang}"
            if self.bilingual and self.source_lang
            else self.target_lang
        )

    def iter_chapters(self) -> Iterator[tuple[str, list[Block], dict[str, str]]]:
        for filename in self.included_typ_files:
            if filename in self.parsed_files:
                stem = Path(filename).stem
                yield stem, self.parsed_files[filename], self.get_trans(stem)

    def make_context(
        self,
        translations: dict[str, str] | None = None,
        *,
        use_labels: bool = True,
        html_ext: str = ".html",
        toc_tag: str = "nav",
    ) -> RenderContext:
        return RenderContext(
            lang=self.target_lang,
            translations=translations or {},
            meta=self.meta,
            toc_entries=self.toc_entries,
            label_to_target=dict(self.label_to_stem) if use_labels else None,
            html_ext=html_ext,
            toc_tag=toc_tag,
            watermark=self.watermark,
            bilingual=self.bilingual,
            source_lang=self.source_lang,
            bilingual_breakpoint=self.bilingual_breakpoint,
        )


def ensure_typst_installed() -> None:
    """Verifies that the 'typst' CLI binary is available on the system PATH."""
    if shutil.which("typst") is None:
        raise RuntimeError(
            "The 'typst' binary was not found on your PATH. "
            "Please install Typst (e.g. via 'winget install Typst.Typst', "
            "'brew install typst', or https://github.com)."
        )


def _enable_obsidian_snippet(snippets_dir: Path, css_filename: str) -> None:
    """Activates a CSS snippet inside .obsidian/appearance.json (creating it if needed)."""
    snippet_stem = Path(css_filename).stem
    appearance_path = snippets_dir.parent / "appearance.json"

    data: dict = {}
    if appearance_path.is_file():
        try:
            data = json.loads(appearance_path.read_text(encoding="utf-8"))
        except Exception:
            data = {}

    enabled = data.get("enabledCssSnippets")
    if not isinstance(enabled, list):
        enabled = []

    if snippet_stem not in enabled:
        enabled.append(snippet_stem)

    data["enabledCssSnippets"] = enabled
    appearance_path.write_text(
        json.dumps(data, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def _copy_readonly(src: Path, dst: Path) -> None:
    """Copies a file and marks the destination as read-only."""
    if not src.is_file():
        return
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists():
        dst.chmod(0o644)
    shutil.copy2(src, dst)
    dst.chmod(0o444)


def _resolve_master_css(base_dir: Path, project_cfg: dict) -> Path:
    """Resolves either a book-specific stylesheet override or the embedded default CSS."""
    master_css = (
        (base_dir / project_cfg["stylesheet"]).resolve()
        if project_cfg.get("stylesheet")
        else DEFAULT_CSS_PATH
    )
    if not master_css.is_file():
        print(f"[WARNING] Stylesheet not found at: '{master_css}'")
    return master_css


def _resolve_target_meta(
    main_blocks: list[Block], main_trans: dict[str, str]
) -> dict[str, str]:
    """Extracts translated '#meta-set(_key: "...")' values from main.typ."""
    return {
        block.params["_key"]: main_trans.get(block.label, block.body.strip())
        for block in main_blocks
        if isinstance(block, CallBlock)
        and block.func == "meta-set"
        and "_key" in block.params
        and block.body
    }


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



def _build_typst_sources(out_dir: Path, job: BuildJob) -> None:
    """Reconstructs translated .typ files for a target language."""
    _write_rendered_typst(out_dir, job)
    print(f"[typst:{job.lang_tag}] Updated sources in '{out_dir}'.")


def _build_pdf(
    pdf_out: Path,
    job: BuildJob,
    typst_source_folder: Path | None = None,
    *,
    pod: bool = False,
) -> None:
    """Compiles a print-ready PDF (monolingual or bilingual) inside an isolated temporary root."""
    pdf_out.parent.mkdir(parents=True, exist_ok=True)
    ensure_typst_installed()

    with tempfile.TemporaryDirectory(prefix="bookflow_typst_") as tmp_dir:
        tmp_root = Path(tmp_dir)

        if job.bilingual or pod:
            _write_rendered_typst(tmp_root, job, pod=pod)
        else:
            if typst_source_folder is None:
                raise ValueError("typst_source_folder must not be None when copying Typst sources.")
            shutil.copytree(typst_source_folder, tmp_root, dirs_exist_ok=True)

        book_images_dir = job.base_dir / "images"
        if book_images_dir.is_dir():
            shutil.copytree(book_images_dir, tmp_root / "images", dirs_exist_ok=True)

        target_lib = tmp_root / "lib"
        target_lib.mkdir(parents=True, exist_ok=True)
        for typ_file in TYPST_LIB_DIR.glob("*.typ"):
            shutil.copy2(typ_file, target_lib / typ_file.name)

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
        )

    if result.returncode == 0:
        print(f"[pdf:{job.lang_tag}] Built PDF at '{pdf_out}'.")
    else:
        print(f"[ERROR pdf:{job.lang_tag}] Typst compilation failed:\n{result.stderr}")

def _build_pod(
    pod_interior_out: Path,
    job: BuildJob,
    typst_source_folder: Path | None = None,
) -> None:
    """Compiles a PoD interior PDF and a matching dynamic-spine full-wrap cover PDF."""
    _build_pdf(pod_interior_out, job, typst_source_folder, pod=True)
    if not pod_interior_out.is_file():
        return

    # Allow a book-specific cover template override in books/<id>/cover.typ
    book_cover_tpl = job.base_dir / "cover.typ"
    cover_template = (
        book_cover_tpl if book_cover_tpl.is_file() else (TYPST_LIB_DIR / "pod-cover.typ")
    )
    cover_out = pod_interior_out.with_name(f"{pod_interior_out.stem}_cover.pdf")

    pages, spine_mm = build_pod_cover(
        cover_typ_template=cover_template,
        interior_pdf=pod_interior_out,
        output_cover_pdf=cover_out,
        title=job.book_title,
        subtitle=job.meta.get("book-subtitle", ""),
        author=job.meta.get("book-author", ""),
        blurb=job.meta.get("book-blurb", ""),
        isbn=job.meta.get("book-isbn", ""),
        dims=job.pod_dims,
        typst_root=TYPST_LIB_DIR.parent,
    )
    print(
        f"[pod:{job.lang_tag}] Built interior ({pages} pages) + cover "
        f"(spine {spine_mm} mm) at '{cover_out}'."
    )

def _build_html(html_dir: Path, job: BuildJob) -> None:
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

    full_book_path = book_out_root / f"{job.book_id}_{job.lang_tag}.html"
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


def _build_epub(epub_out: Path, job: BuildJob) -> None:
    """Packages all chapters, cover art, and stylesheet into a standards-compliant EPUB 3."""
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


def _build_obsidian(obs_dir: Path, job: BuildJob) -> None:
    """Generates a self-contained Obsidian Knowledge Vault with MOCs and enabled CSS snippet."""
    obs_dir.mkdir(parents=True, exist_ok=True)

    if job.master_css.is_file():
        snippets_dir = obs_dir / ".obsidian" / "snippets"
        snippets_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(job.master_css, snippets_dir / job.master_css.name)
        _enable_obsidian_snippet(snippets_dir, job.master_css.name)

    merged_trans: dict[str, str] = {}
    chapter_files: list[tuple[str, list[Block]]] = []
    for filename in job.included_typ_files:
        if filename in job.parsed_files:
            merged_trans.update(job.get_trans(Path(filename).stem))
            chapter_files.append((filename, job.parsed_files[filename]))

    obs_ctx = job.make_context(merged_trans)
    book_root = build_book_tree(chapter_files, obs_ctx, book_prefix=job.book_prefix)

    for sub in ("moc", "content"):
        sub_dir = obs_dir / sub
        if sub_dir.exists():
            shutil.rmtree(sub_dir)
        sub_dir.mkdir(parents=True, exist_ok=True)

    md_files = render_book_tree_to_files(book_root, obs_ctx)
    for rel_path, md_content in md_files.items():
        (obs_dir / rel_path).write_text(md_content, encoding="utf-8")

    toc_by_label = {entry.label: entry for entry in job.toc_entries}

    def _index_line(top_node: DocNode) -> str:
        entry = toc_by_label.get(top_node.label)
        if (
            job.bilingual
            and entry
            and entry.src_title
            and strip_label(entry.src_title) != strip_label(entry.title)
        ):
            return f"- [[{top_node.stem}|{entry.src_title} / {entry.title}]]"
        return f"- [[{top_node.stem}|{top_node.title}]]"

    toc_lines = [f"# {job.book_title}", ""] + [
        _index_line(top_node) for top_node in book_root.children
    ]
    (obs_dir / "_Book_Index.md").write_text("\n".join(toc_lines) + "\n", encoding="utf-8")
    print(
        f"[obsidian:{job.lang_tag}] Created {len(md_files)} note files + _Book_Index.md in '{obs_dir}'."
    )


def run_pipeline(
    config_path: Path, mode: str, watermark: WatermarkInfo | None = None
) -> None:
    """Executes the Book-Flow extraction and/or multi-format build pipeline for a book."""
    base_dir = config_path.resolve().parent
    book_id = base_dir.name
    config = yaml.safe_load(config_path.read_text(encoding="utf-8"))

    proj = config["project"]
    book_prefix = proj.get("book_prefix", "man")
    src_dir = (base_dir / proj["source_dir"]).resolve()
    i18n_src_dir = (base_dir / proj["i18n_source_dir"]).resolve()
    source_lang = proj["source_dir"].split("_")[-1]

    parsed_files = parse_folder(src_dir)

    if mode in ("extract", "all"):
        export_all_properties(parsed_files, i18n_src_dir)

    if mode not in ("build", "all"):
        return

    label_to_stem: dict[str, str] = {
        block.label: Path(fname).stem
        for fname, blocks in parsed_files.items()
        if fname != "main.typ"
        for block in blocks
        if isinstance(block, (HeadingBlock, ParagraphBlock, CallBlock))
    }

    main_blocks = parsed_files.get("main.typ", [])
    main_raw = "\n".join(block.raw for block in main_blocks)
    included_typ_files = re.findall(r'#include\s+"([^"]+\.typ)"', main_raw)
    master_css = _resolve_master_css(base_dir, proj)

    builders: list[tuple[str, bool, Callable[[Path, BuildJob], None]]] = [
        ("html", False, _build_html),
        ("html_bilingual", True, _build_html),
        ("epub", False, _build_epub),
        ("epub_bilingual", True, _build_epub),
        ("obsidian", False, _build_obsidian),
        ("obsidian_bilingual", True, _build_obsidian),
    ]

    for target in config.get("targets", []):
        t_lang = target["lang"]
        t_prop_rel = target.get("i18n_target_dir")
        t_prop_dir = (base_dir / t_prop_rel).resolve() if t_prop_rel else None
        outputs = target.get("outputs", {})

        def get_trans(
            stem: str, prop_dir: Path | None = t_prop_dir, lang: str = t_lang
        ) -> dict[str, str]:
            return load_target_translations(prop_dir, stem, lang) if prop_dir else {}

        target_meta = _resolve_target_meta(main_blocks, get_trans("main"))
        book_title = target_meta.get("book-title", f"Book ({t_lang})")
        bp = int(target.get("bilingual_breakpoint", 640))

        pod_cfg = target.get("pod", config.get("pod", {}))
        pod_dims = PodDimensions(
            trim_width_mm=float(pod_cfg.get("trim_width_mm", 148.0)),
            trim_height_mm=float(pod_cfg.get("trim_height_mm", 210.0)),
            bleed_mm=float(pod_cfg.get("bleed_mm", 3.0)),
            paper_thickness_mm=float(pod_cfg.get("paper_thickness_mm", 0.11)),
            cover_board_mm=float(pod_cfg.get("cover_board_mm", 0.6)),
        )

        needs_toc = any(key in outputs for key, _, _ in builders)
        toc_entries = (
            build_book_toc(included_typ_files, parsed_files, get_trans)
            if needs_toc
            else []
        )

        mono_job = BuildJob(
            base_dir=base_dir,
            book_id=book_id,
            book_prefix=book_prefix,
            book_title=book_title,
            source_lang=source_lang,
            target_lang=t_lang,
            included_typ_files=included_typ_files,
            parsed_files=parsed_files,
            get_trans=get_trans,
            meta=target_meta,
            toc_entries=toc_entries,
            label_to_stem=label_to_stem,
            master_css=master_css,
            watermark=watermark,
            bilingual=False,
            bilingual_breakpoint=bp,
            pod_dims=pod_dims,
        )
        # Creates an exact copy of mono_job, but with `bilingual=True`
        bi_job = replace(mono_job, bilingual=True)

        typst_src = (
            (base_dir / outputs["typst"]).resolve()
            if "typst" in outputs
            else src_dir
        )

        if "typst" in outputs:
            _build_typst_sources(typst_src, mono_job)

        if "pdf" in outputs:
            _build_pdf((base_dir / outputs["pdf"]).resolve(), mono_job, typst_src)

        if "pdf_bilingual" in outputs:
            _build_pdf((base_dir / outputs["pdf_bilingual"]).resolve(), bi_job)

        if "pdf_pod" in outputs:
            _build_pod((base_dir / outputs["pdf_pod"]).resolve(), mono_job, typst_src)

        if "pdf_pod_bilingual" in outputs:
            _build_pod((base_dir / outputs["pdf_pod_bilingual"]).resolve(), bi_job)

        for out_key, is_bilingual, builder_fn in builders:
            if out_key in outputs:
                job = bi_job if is_bilingual else mono_job
                builder_fn((base_dir / outputs[out_key]).resolve(), job)
