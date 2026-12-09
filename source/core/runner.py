"""Orchestrates extraction and multi-format compilation (Typst, PDF, HTML, EPUB 3, Obsidian)."""

from __future__ import annotations

from collections.abc import Callable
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
    HeadingBlock,
    ParagraphBlock,
    RenderContext,
    TocEntry,
    WatermarkInfo,
    DocNode,
    strip_label,
)
from .obsidian_tree import build_book_tree, render_book_tree_to_files
from .parser import parse_folder
from .paths import DEFAULT_CSS_PATH, TYPST_LIB_DIR
from .toc import build_book_toc

TranslationLookup = Callable[[str], dict[str, str]]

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
    if project_cfg.get("stylesheet"):
        master_css = (base_dir / project_cfg["stylesheet"]).resolve()
    else:
        master_css = DEFAULT_CSS_PATH

    if not master_css.is_file():
        print(f"[WARNING] Stylesheet not found at: '{master_css}'")
    return master_css


def _resolve_target_meta(
    main_blocks: list[Block], main_trans: dict[str, str]
) -> dict[str, str]:
    """Extracts translated '#meta-set(_key: "...")' values from main.typ."""
    meta: dict[str, str] = {}
    for block in main_blocks:
        if (
            isinstance(block, CallBlock)
            and block.func == "meta-set"
            and "_key" in block.params
            and block.body
        ):
            key = block.params["_key"]
            meta[key] = main_trans.get(block.label, block.body.strip())
    return meta


def _build_typst_sources(
    out_dir: Path,
    parsed_files: dict[str, list[Block]],
    get_trans: TranslationLookup,
    source_lang: str,
    target_lang: str,
    watermark: WatermarkInfo | None,
) -> None:
    """Reconstructs translated .typ files for a target language."""
    out_dir.mkdir(parents=True, exist_ok=True)
    for filename, blocks in parsed_files.items():
        trans = get_trans(Path(filename).stem)
        rendered = render_typst_file(
            filename, blocks, trans, source_lang, target_lang, watermark=watermark
        )
        (out_dir / filename).write_text(rendered, encoding="utf-8")
    print(f"[typst:{target_lang}] Updated sources in '{out_dir}'.")


def _build_pdf(
    pdf_out: Path,
    typst_source_folder: Path | None,
    base_dir: Path,
    target_lang: str,
    *,
    bilingual: bool = False,
    source_lang: str = "",
    included_typ_files: list[str] | None = None,
    parsed_files: dict[str, list[Block]] | None = None,
    get_trans: TranslationLookup | None = None,
    watermark: WatermarkInfo | None = None,
) -> None:
    """Compiles a print-ready PDF (monolingual or bilingual) inside an isolated temporary root."""
    pdf_out.parent.mkdir(parents=True, exist_ok=True)
    ensure_typst_installed()

    with tempfile.TemporaryDirectory(prefix="bookflow_typst_") as tmp_dir:
        tmp_root = Path(tmp_dir)

        if bilingual:
            # Zweisprachige .typ-Dateien direkt aus dem AST ins tmp_root schreiben
            if bilingual:
                assert parsed_files and get_trans
                for filename, blocks in parsed_files.items():
                    stem = Path(filename).stem
                    typ_content = render_typst_file(
                        filename=filename,
                        blocks=blocks,
                        translations=get_trans(stem),
                        source_lang=source_lang,
                        target_lang=target_lang,
                        watermark=watermark,
                        bilingual=True,
                    )
                    out_file = tmp_root / filename
                    out_file.parent.mkdir(parents=True, exist_ok=True)
                    out_file.write_text(typ_content, encoding="utf-8")

        else:
            # Bestehender Weg für einsprachiges PDF
            assert typst_source_folder is not None
            shutil.copytree(typst_source_folder, tmp_root, dirs_exist_ok=True)

        book_images_dir = base_dir / "images"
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

    lang_label = f"{source_lang}-{target_lang}" if bilingual and source_lang else target_lang
    if result.returncode == 0:
        print(f"[pdf:{lang_label}] Built PDF at '{pdf_out}'.")
    else:
        print(f"[ERROR pdf:{lang_label}] Typst compilation failed:\n{result.stderr}")



def _build_html(
    html_dir: Path,
    book_id: str,
    book_title: str,
    target_lang: str,
    included_typ_files: list[str],
    parsed_files: dict[str, list[Block]],
    get_trans: TranslationLookup,
    target_meta: dict[str, str],
    toc_entries: list[TocEntry],
    label_to_stem: dict[str, str],
    master_css: Path,
    watermark: WatermarkInfo | None,
    source_lang: str = "",
    bilingual= False,
    bilingual_breakpoint: int = 640,
) -> None:
    """Generates both per-chapter HTML files and a combined single-page HTML edition."""
    html_dir.mkdir(parents=True, exist_ok=True)
    book_out_root = html_dir.parent
    css_name = master_css.name
    _copy_readonly(master_css, book_out_root / css_name)

    all_sections_html: list[str] = []

    single_page_ctx = RenderContext(
        lang=target_lang,
        translations={},
        meta=target_meta,
        toc_entries=toc_entries,
        label_to_target=None,
        watermark=watermark,
    )

    for filename in included_typ_files:
        if filename not in parsed_files:
            continue
        stem = Path(filename).stem
        blocks = parsed_files[filename]
        trans = get_trans(stem)

        chapter_ctx = RenderContext(
            lang=target_lang,
            translations=trans,
            meta=target_meta,
            toc_entries=toc_entries,
            label_to_target=label_to_stem,
            watermark=watermark,
            bilingual=bilingual,
            source_lang=source_lang,
            bilingual_breakpoint=bilingual_breakpoint,
        )

        chapter_fragment = render_html_fragment(blocks, chapter_ctx)
        chapter_doc = wrap_html_document(
            book_title,
            target_lang,
            chapter_fragment,
            stylesheet=f"../{css_name}",
            ctx=chapter_ctx,
        )
        (html_dir / f"{stem}.html").write_text(chapter_doc, encoding="utf-8")

        single_page_ctx = RenderContext(
            lang=target_lang,
            translations=trans,
            meta=target_meta,
            toc_entries=toc_entries,
            label_to_target=None,
            watermark=watermark,
            bilingual=bilingual,
            source_lang=source_lang,
            bilingual_breakpoint=bilingual_breakpoint,
        )
        single_page_fragment = render_html_fragment(blocks, single_page_ctx)
        all_sections_html.append(
            f'<section id="file-{stem}">\n{single_page_fragment}\n</section>'
        )

    lang_tag = (
        f"{source_lang}-{target_lang}"
        if bilingual and source_lang
        else target_lang
    )
    full_book_path = book_out_root / f"{book_id}_{lang_tag}.html"
    full_book_doc = wrap_html_document(
        book_title,
        target_lang,
        "\n<hr>\n".join(all_sections_html),
        stylesheet=css_name,
        ctx=single_page_ctx,
    )
    full_book_path.write_text(full_book_doc, encoding="utf-8")
    print(
        f"[html:{target_lang}] Built {len(included_typ_files)} chapters in '{html_dir}'"
        f" + '{full_book_path}'."
    )


def _build_epub(
    epub_out: Path,
    base_dir: Path,
    book_title: str,
    target_lang: str,
    included_typ_files: list[str],
    parsed_files: dict[str, list[Block]],
    get_trans: TranslationLookup,
    target_meta: dict[str, str],
    toc_entries: list[TocEntry],
    label_to_stem: dict[str, str],
    master_css: Path,
    watermark: WatermarkInfo | None,
    source_lang: str = "",
    bilingual: bool = False,
    bilingual_breakpoint: int = 640,
) -> None:
    """Packages all chapters, cover art, and stylesheet into a standards-compliant EPUB 3."""
    book_author = target_meta.get("book-author", "Book-Flow")
    cover_file = base_dir / "images" / "cover.jpeg"

    epub_ctx = RenderContext(
        lang=target_lang,
        translations={},
        meta=target_meta,
        toc_entries=toc_entries,
        label_to_target=label_to_stem,
        html_ext=".xhtml",
        toc_tag="div",
        watermark=watermark,
        bilingual=bilingual,
        source_lang=source_lang,
        bilingual_breakpoint=bilingual_breakpoint,
    )

    epub_chapters: list[tuple[str, str]] = []
    for filename in included_typ_files:
        if filename not in parsed_files:
            continue
        stem = Path(filename).stem
        epub_ctx = RenderContext(
            lang=target_lang,
            translations=get_trans(stem),
            meta=target_meta,
            toc_entries=toc_entries,
            label_to_target=label_to_stem,
            html_ext=".xhtml",
            toc_tag="div",
            watermark=watermark,
            bilingual=bilingual,
            source_lang=source_lang,
            bilingual_breakpoint=bilingual_breakpoint,
        )
        fragment = render_html_fragment(parsed_files[filename], epub_ctx)
        epub_chapters.append((stem, fragment))


    build_epub(
        epub_path=epub_out,
        title=book_title,
        author=book_author,
        chapters=epub_chapters,
        css_path=master_css,
        cover_path=cover_file if cover_file.is_file() else None,
        ctx=epub_ctx,
    )
    print(f"[epub:{target_lang}] Packaged {len(epub_chapters)} chapters into '{epub_out}'.")


def _build_obsidian(
    obs_dir: Path,
    book_title: str,
    target_lang: str,
    included_typ_files: list[str],
    parsed_files: dict[str, list[Block]],
    get_trans: TranslationLookup,
    target_meta: dict[str, str],
    toc_entries: list[TocEntry],
    label_to_stem: dict[str, str],
    master_css: Path,
    watermark: WatermarkInfo | None,
    source_lang: str = "",
    bilingual: bool = False,
    bilingual_breakpoint: int = 640,
    book_prefix: str = "man",
) -> None:
    """Generates a self-contained Obsidian Knowledge Vault with MOCs and enabled CSS snippet."""
    obs_dir.mkdir(parents=True, exist_ok=True)

    if master_css.is_file():
        snippets_dir = obs_dir / ".obsidian" / "snippets"
        snippets_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(master_css, snippets_dir / master_css.name)
        _enable_obsidian_snippet(snippets_dir, master_css.name)

    merged_trans: dict[str, str] = {}
    chapter_files: list[tuple[str, list[Block]]] = []
    for filename in included_typ_files:
        if filename not in parsed_files:
            continue
        merged_trans.update(get_trans(Path(filename).stem))
        chapter_files.append((filename, parsed_files[filename]))

    obs_ctx = RenderContext(
        lang=target_lang,
        translations=merged_trans,
        meta=target_meta,
        toc_entries=toc_entries,
        label_to_target=dict(label_to_stem),
        watermark=watermark,
        bilingual=bilingual,
        source_lang=source_lang,
        bilingual_breakpoint=bilingual_breakpoint,
    )

    book_root = build_book_tree(chapter_files, obs_ctx, book_prefix=book_prefix)

    for sub in ("moc", "content"):
        sub_dir = obs_dir / sub
        if sub_dir.exists():
            shutil.rmtree(sub_dir)
        sub_dir.mkdir(parents=True, exist_ok=True)

    md_files = render_book_tree_to_files(book_root, obs_ctx)
    for rel_path, md_content in md_files.items():
        (obs_dir / rel_path).write_text(md_content, encoding="utf-8")

    toc_by_label = {entry.label: entry for entry in toc_entries}

    def _index_line(top_node: DocNode) -> str:
        entry = toc_by_label.get(top_node.label)
        if (
            bilingual
            and entry
            and entry.src_title
            and strip_label(entry.src_title) != strip_label(entry.title)
        ):
            return f"- [[{top_node.stem}|{entry.src_title} / {entry.title}]]"
        return f"- [[{top_node.stem}|{top_node.title}]]"

    toc_lines = [f"# {book_title}", ""] + [
        _index_line(top_node) for top_node in book_root.children
    ]
    (obs_dir / "_Book_Index.md").write_text("\n".join(toc_lines) + "\n", encoding="utf-8")
    print(
        f"[obsidian:{target_lang}] Created {len(md_files)} note files + _Book_Index.md in '{obs_dir}'."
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

    for target in config.get("targets", []):
        t_lang = target["lang"]
        t_prop_rel = target.get("i18n_target_dir")
        t_prop_dir = (base_dir / t_prop_rel).resolve() if t_prop_rel else None
        outputs = target.get("outputs", {})
        stacked_funcs = set(
            target.get("bilingual_stacked_funcs")
            or proj.get("bilingual_stacked_funcs", [])
        )

        def get_trans(
            stem: str, prop_dir: Path | None = t_prop_dir, lang: str = t_lang
        ) -> dict[str, str]:
            return load_target_translations(prop_dir, stem, lang) if prop_dir else {}

        target_meta = _resolve_target_meta(main_blocks, get_trans("main"))
        book_title = target_meta.get("book-title", f"Book ({t_lang})")

        if "typst" in outputs:
            _build_typst_sources(
                (base_dir / outputs["typst"]).resolve(),
                parsed_files,
                get_trans,
                source_lang,
                t_lang,
                watermark,
            )

        if "pdf" in outputs:
            typst_src = (
                (base_dir / outputs["typst"]).resolve()
                if "typst" in outputs
                else src_dir
            )
            _build_pdf(
                (base_dir / outputs["pdf"]).resolve(),
                typst_src,
                base_dir,
                t_lang,
            )

        if "pdf_bilingual" in outputs:
            _build_pdf(
                (base_dir / outputs["pdf_bilingual"]).resolve(),
                None,
                base_dir,
                t_lang,
                bilingual=True,
                source_lang=source_lang,
                included_typ_files=included_typ_files,
                parsed_files=parsed_files,
                get_trans=get_trans,
                watermark=watermark,
            )

        bp = int(target.get("bilingual_breakpoint", 640))

        toc_entries = (
            build_book_toc(included_typ_files, parsed_files, get_trans)
            if any(
                fmt in outputs
                for fmt in (
                    "html",
                    "html_bilingual",
                    "epub",
                    "epub_bilingual",
                    "obsidian",
                    "obsidian_bilingual",
                )
            )
            else []
        )

        for out_key, is_bilingual in (("html", False), ("html_bilingual", True)):
            if out_key in outputs:
                _build_html(
                    (base_dir / outputs[out_key]).resolve(),
                    book_id,
                    book_title,
                    t_lang,
                    included_typ_files,
                    parsed_files,
                    get_trans,
                    target_meta,
                    toc_entries,
                    label_to_stem,
                    master_css,
                    watermark,
                    source_lang=source_lang,
                    bilingual=is_bilingual,
                    bilingual_breakpoint=bp,
                )

        for out_key, is_bilingual in (("epub", False), ("epub_bilingual", True)):
            if out_key in outputs:
                _build_epub(
                    (base_dir / outputs[out_key]).resolve(),
                    base_dir,
                    book_title,
                    t_lang,
                    included_typ_files,
                    parsed_files,
                    get_trans,
                    target_meta,
                    toc_entries,
                    label_to_stem,
                    master_css,
                    watermark,
                    source_lang=source_lang,
                    bilingual=is_bilingual,
                    bilingual_breakpoint=bp,
                )

        for out_key, is_bilingual in (("obsidian", False), ("obsidian_bilingual", True)):
            if out_key in outputs:
                _build_obsidian(
                    (base_dir / outputs[out_key]).resolve(),
                    book_title,
                    t_lang,
                    included_typ_files,
                    parsed_files,
                    get_trans,
                    target_meta,
                    toc_entries,
                    label_to_stem,
                    master_css,
                    watermark,
                    source_lang=source_lang,
                    bilingual=is_bilingual,
                    bilingual_breakpoint=bp,
                    book_prefix=book_prefix,
                )
