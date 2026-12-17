"""Orchestrates extraction and multi-format compilation via registered format builders."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
import re
import yaml

from .builders import FORMAT_BUILDERS
from .builders.typst_builder import ensure_typst_installed as ensure_typst_installed
from .fulfillment import WatermarkInfo
from .gen_pod import PodDimensions
from .i18n_props import export_all_properties, load_target_translations
from .parser import parse_folder
from .paths import DEFAULT_CSS_PATH
from .publishing import (
    Block,
    BuildJob as BuildJob,
    CallBlock,
    HeadingBlock,
    ParagraphBlock,
)
from .toc import build_book_toc

_TOC_OUTPUT_KEYS = frozenset(
    {"html", "html_bilingual", "epub", "epub_bilingual", "obsidian", "obsidian_bilingual"}
)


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

        toc_entries = (
            build_book_toc(included_typ_files, parsed_files, get_trans)
            if any(key in outputs for key in _TOC_OUTPUT_KEYS)
            else []
        )

        typst_src = (
            (base_dir / outputs["typst"]).resolve()
            if "typst" in outputs
            else src_dir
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
            typst_source_dir=typst_src,
        )
        bi_job = replace(mono_job, bilingual=True)

        ordered_keys = sorted(
            outputs.keys(), key=lambda k: (0 if k == "typst" else 1)
        )
        for out_key in ordered_keys:
            entry = FORMAT_BUILDERS.get(out_key)
            if entry is None:
                supported = ", ".join(sorted(FORMAT_BUILDERS.keys()))
                raise ValueError(
                    f"Unknown output format '{out_key}' in {config_path}. "
                    f"Supported formats: {supported}"
                )
            builder_fn, is_bilingual = entry
            job = bi_job if is_bilingual else mono_job
            builder_fn((base_dir / outputs[out_key]).resolve(), job)

