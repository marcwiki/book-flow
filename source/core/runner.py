"""Orchestrates extraction, SQLite-TM synchronization, and multi-format compilation."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
import re
import yaml

from .builders import FORMAT_BUILDERS
from .builders.typst_builder import ensure_typst_installed as ensure_typst_installed
from .fulfillment import WatermarkInfo
from .gen_pod import PodDimensions
from .i18n_props import load_target_translations as load_legacy_properties
from .parser import (
    extract_translatable_segments,
    parse_folder,
    resolve_block_translations,
)
from .paths import DEFAULT_CSS_PATH
from .publishing import (
    Block,
    BuildJob as BuildJob,
    CallBlock,
    HeadingBlock,
    ParagraphBlock,
)
from .segmentation import SegmentationRule
from .toc import build_book_toc
from source.services.migration_service import migrate_properties_book
from source.services.tm_repository import (
    export_chapter_to_xliff,
    import_xliff_to_db,
    init_tm_schema,
    load_target_translations_from_db,
    sync_book_segments,
)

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


def _resolve_db_path(base_dir: Path, project_cfg: dict) -> Path:
    """Resolves the shared workspace SQLite TM database (or a book-specific override)."""
    if project_cfg.get("tm_db"):
        return (base_dir / project_cfg["tm_db"]).resolve()
    # Standard: <workspace_root>/data/bookflow.db (gemeinsames TM für alle Bücher)
    return (base_dir.parent.parent / "data" / "bookflow.db").resolve()


def _load_segmentation_rules(config: dict, lang: str) -> list[SegmentationRule]:
    """Loads OmegaT-style break/exception segmentation rules for a language from config.yaml."""
    raw_rules = config.get("segmentation", {}).get(lang, [])
    return [SegmentationRule.from_dict(r) for r in raw_rules]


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
    """Executes the Book-Flow extraction, TM sync, and/or multi-format build pipeline."""
    base_dir = config_path.resolve().parent
    book_id = base_dir.name
    config = yaml.safe_load(config_path.read_text(encoding="utf-8"))

    proj = config["project"]
    book_prefix = proj.get("book_prefix", "man")
    src_dir = (base_dir / proj["source_dir"]).resolve()
    source_lang = proj["source_dir"].split("_")[-1]
    db_path = _resolve_db_path(base_dir, proj)
    rules = _load_segmentation_rules(config, source_lang)

    init_tm_schema(db_path)

    # Modus 'migrate': Übernimmt bestehende .properties einmalig ins SQLite-TM
    if mode == "migrate":
        i18n_root = (base_dir / proj.get("i18n_source_dir", "i18n/source")).resolve().parent
        target_dirs = {
            t["lang"]: (base_dir / t["i18n_target_dir"]).resolve()
            for t in config.get("targets", [])
            if t.get("i18n_target_dir")
        }
        stats = migrate_properties_book(
            db_path=db_path,
            book_id=book_id,
            i18n_dir=i18n_root,
            source_lang=source_lang,
            target_dirs=target_dirs,
            rules=rules or None,
        )
        print(
            f"[TM Migrate] Book '{book_id}': {stats['files']} files, "
            f"{stats['book_segments']} segments, {stats['tm_pairs']} TM pairs imported into '{db_path}'."
        )
        return

    parsed_files = parse_folder(src_dir)

    # 1. Quell-Segmente pro Datei extrahieren & mit SQLite synchronisieren
    file_segments: dict[str, list[tuple[str, str]]] = {}
    for filename, blocks in parsed_files.items():
        stem = Path(filename).stem
        segs = extract_translatable_segments(blocks, rules or None)
        file_segments[stem] = segs
        if mode in ("extract", "all"):
            sync_book_segments(db_path, book_id, stem, source_lang, segs)

    # 2. Optionaler XLIFF-Export für OmegaT (solange kein Web-Studio genutzt wird)
    if mode in ("extract", "all"):
        total_exported = 0
        for target in config.get("targets", []):
            t_lang = target["lang"]
            t_dir_rel = target.get("i18n_target_dir")
            if not t_dir_rel or t_lang == source_lang:
                continue
            xliff_out_dir = (base_dir / t_dir_rel / "xliff_source").resolve()
            for stem, segs in file_segments.items():
                if segs:
                    total_exported += export_chapter_to_xliff(
                        db_path=db_path,
                        book_id=book_id,
                        file_stem=stem,
                        source_lang=source_lang,
                        target_lang=t_lang,
                        ordered_segments=segs,
                        out_xliff_path=xliff_out_dir / f"{stem}_{t_lang}.xlf",
                    )
        print(
            f"[TM Extract] Synced {sum(len(s) for s in file_segments.values())} segments "
            f"to '{db_path}' ({total_exported} XLIFF units exported)."
        )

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
        t_dir_rel = target.get("i18n_target_dir")
        t_dir = (base_dir / t_dir_rel).resolve() if t_dir_rel else None
        outputs = target.get("outputs", {})

        # Vor dem Build: Falls übersetzte XLIFF-Dateien aus OmegaT vorliegen, automatisch ins TM importieren
        if t_dir and t_lang != source_lang:
            for stem in file_segments:
                for candidate in (
                    t_dir / f"{stem}_{t_lang}.xlf",
                    t_dir / f"{stem}.xlf",
                ):
                    if candidate.is_file():
                        import_xliff_to_db(db_path, book_id, stem, source_lang, t_lang, candidate)
                        break

        def get_trans(
            stem: str,
            legacy_dir: Path | None = t_dir,
            lang: str = t_lang,
        ) -> dict[str, str]:
            if lang == source_lang:
                return {}

            blocks = parsed_files.get(f"{stem}.typ", [])
            # 1. Primär: Aus SQLite-TM laden & Satz-Segmente wieder zu Blöcken zusammensetzen
            raw_db_trans = load_target_translations_from_db(
                db_path, book_id, stem, source_lang, lang
            )
            if raw_db_trans:
                return resolve_block_translations(blocks, raw_db_trans, rules or None)

            # 2. Fallback: Bestehende .properties-Dateien (falls Migration noch nicht lief)
            return load_legacy_properties(legacy_dir, stem, lang) if legacy_dir else {}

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

