"""Self-contained deliverable renderer for `.book` workspaces (PDF, PoD, Typst)."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from source.core.book_config import BookConfig
from source.core.book.models import build_actor_watermark, can_actor_produce_pod
from source.core.builders.typst_builder import (
    BuildJob,
    build_pdf_format,
    build_pod_format,
    build_typst_sources_format,
)
from source.core.fulfillment import WatermarkInfo
from source.core.gen_typst import render_typst_file
from source.core.i18n_xliff import read_xliff_file
from source.core.parser import parse_folder, resolve_block_translations
from source.core.segmentation import SegmentationRule

if TYPE_CHECKING:
    from source.core.living_book import LivingBook


def _detect_source_dir(
    typst_root: Path, cfg: BookConfig | None
) -> tuple[Path, str]:
  if cfg is not None:
    src_dir = typst_root / cfg.project.source_dir
    if src_dir.is_dir():
      return src_dir, cfg.source_lang

  candidates = [
      d for d in sorted(typst_root.glob("src_*")) if (d / "main.typ").is_file()
  ]
  if not candidates:
    raise FileNotFoundError(
        "No `typst/src_*` source directory with `main.typ` found in .book"
        " archive."
    )
  return candidates[0], candidates[0].name.removeprefix("src_")

def _load_xliff_translations(i18n_root: Path, target_lang: str) -> dict[str, dict[str, str]]:
    raw_by_stem: dict[str, dict[str, str]] = {}
    xlf_dir = i18n_root / f"target_{target_lang}"
    if not xlf_dir.is_dir():
        return raw_by_stem

    suffix = f"_{target_lang}"
    for xlf_path in sorted(xlf_dir.glob("*.xlf")):
        stem = xlf_path.stem
        file_stem = stem[: -len(suffix)] if stem.endswith(suffix) else stem
        units = read_xliff_file(xlf_path)
        raw_by_stem[file_stem] = {
            u.segment_key: u.target_text
            for u in units
            if u.target_text
        }
    return raw_by_stem


def render_book_deliverable(
    book: LivingBook,
    out_dir: Path,
    *,
    target_lang: str = "de",
    fmt: str = "pdf",
    watermark: WatermarkInfo | None = None,
    actor_id: str | None = None,
) -> Path:
    """
    Renders a single-language deliverable (`pdf`, `pod`, or `typst`) from an active `LivingBook`:
    - Enforces `publisher` / `originator` permissions for `pod`.
    - Materializes translated Typst sources from bundled `i18n/target_<lang>/*.xlf` when needed.
    - Applies buyer `watermark` or automatic team member `actor_id` watermark.
    """
    who = actor_id or book.actor_id
    members = book.get_team_members()

    if fmt == "pod" and not can_actor_produce_pod(members, who):
        raise PermissionError(
            f"Actor '{who}' is not permitted to generate Print-on-Demand ('pod') deliverables (publisher role required)."
        )

    effective_watermark = watermark or build_actor_watermark(members, who, book.book_id)
    out_dir = Path(out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    cfg = BookConfig.from_book(book)

    typst_root = book.workspace_dir / "typst"
    src_dir, source_lang = _detect_source_dir(typst_root, cfg)
    parsed_files = parse_folder(src_dir)

    rules = cfg.core_segmentation_rules(source_lang) if cfg is not None else None

    raw_trans_by_stem = (
        _load_xliff_translations(book.workspace_dir / "i18n", target_lang)
        if target_lang != source_lang
        else {}
    )

    def get_trans(stem: str) -> dict[str, str]:
        if target_lang == source_lang:
            return {}
        blocks = parsed_files.get(f"{stem}.typ", [])
        raw_map = raw_trans_by_stem.get(stem, {})
        if not raw_map:
            return {}
        return resolve_block_translations(blocks, raw_map, rules)

    render_src_dir = src_dir
    if target_lang != source_lang:
        render_src_dir = typst_root / f"src_{target_lang}"
        render_src_dir.mkdir(parents=True, exist_ok=True)
        for typ_file in sorted(src_dir.glob("*.typ")):
            blocks = parsed_files.get(typ_file.name, [])
            rendered = render_typst_file(
                filename=typ_file.name,
                blocks=blocks,
                translations=get_trans(typ_file.stem),
                source_lang=source_lang,
                target_lang=target_lang,
            )
            (render_src_dir / typ_file.name).write_text(rendered, encoding="utf-8")

    included_files = sorted(p.name for p in render_src_dir.glob("*.typ"))
    job = BuildJob(
        base_dir=typst_root,
        book_id=book.book_id,
        book_prefix=book.book_id,
        book_title=str(
            (cfg.title if cfg else None)
            or book.manifest.get("title", book.book_id)
        ),
        source_lang=source_lang,
        target_lang=target_lang,
        included_typ_files=included_files,
        parsed_files=parsed_files,
        get_trans=get_trans,
        meta={},
        toc_entries=[],
        label_to_stem={},
        master_css=typst_root / "master.css",
        watermark=effective_watermark,
        typst_source_dir=render_src_dir,
    )

    if fmt == "pdf":
        pdf_out = out_dir / f"{book.book_id}_{target_lang}.pdf"
        build_pdf_format(pdf_out, job)
        return pdf_out
    if fmt == "pod":
        pod_out = out_dir / f"{book.book_id}_{target_lang}_pod.pdf"
        build_pod_format(pod_out, job)
        return pod_out
    if fmt == "typst":
        typst_out = out_dir / f"{book.book_id}_{target_lang}_typst"
        build_typst_sources_format(typst_out, job)
        return typst_out
    raise ValueError(f"Unsupported deliverable format: {fmt}")


def render_book_bundle(
    book: LivingBook,
    out_dir: Path,
    *,
    watermark: WatermarkInfo | None = None,
    actor_id: str | None = None,
) -> list[Path]:
    """
    Renders all configured deliverables in `config.yaml` (all target languages,
    bilingual editions, PDF, EPUB 3, HTML, Obsidian) directly from a `.book`
    archive—excluding `pod` outputs.
    """
    import copy
    import shutil
    import tempfile
    from source.core.runner import run_pipeline

    who = actor_id or book.actor_id
    members = book.get_team_members()
    effective_watermark = watermark or build_actor_watermark(members, who, book.book_id)

    out_dir = Path(out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    cfg_file = book.workspace_dir / "config.yaml"
    if not cfg_file.is_file():
        raise FileNotFoundError("No `config.yaml` found inside `.book` archive.")

    cfg = BookConfig.from_book(book)
    if cfg is None:
      raise FileNotFoundError("No `config.yaml` found inside `.book` archive.")

    staged_cfg_model = cfg.model_copy(deep=True)

    with tempfile.TemporaryDirectory(prefix=f"bf_bundle_{book.book_id}_") as tmp_dir:
        stage_dir = Path(tmp_dir)

        # 1. Stage `typst/*` (`src_<lang>`, `images`, `master.css`, `lib`) at `stage_dir` root
        typst_root = book.workspace_dir / "typst"
        if typst_root.is_dir():
            for item in typst_root.iterdir():
                dst = stage_dir / item.name
                if item.is_dir():
                    shutil.copytree(item, dst, dirs_exist_ok=True)
                else:
                    shutil.copy2(item, dst)

        # 2. Stage `i18n/`
        i18n_root = book.workspace_dir / "i18n"
        if i18n_root.is_dir():
            shutil.copytree(i18n_root, stage_dir / "i18n", dirs_exist_ok=True)

        # 3. Strip `pod` formats/outputs and redirect all outputs directly to `out_dir`
        prefix = str(
            (staged_cfg_model.project.model_extra or {}).get("output_prefix")
            or book.book_id
        )
        if staged_cfg_model.outputs:
          staged_cfg_model.outputs = {
              key: str(out_dir / Path(str(val)).name)
              for key, val in staged_cfg_model.outputs.items()
              if "pod" not in str(key).lower()
          }
        else:
          staged_cfg_model.outputs = {"dir": str(out_dir)}

        for tgt in staged_cfg_model.targets:
          tgt.outputs = {
              k: str(out_dir / Path(v).name)
              for k, v in tgt.outputs.items()
              if "pod" not in k.lower()
          }
          if tgt.model_extra and isinstance(
              tgt.model_extra.get("formats"), list
          ):
            tgt.model_extra["formats"] = [
                f
                for f in tgt.model_extra["formats"]
                if str(f).lower() != "pod"
            ]

        staged_cfg = stage_dir / "config.yaml"
        staged_cfg.write_text(
            staged_cfg_model.to_yaml_text(), encoding="utf-8"
        )

        run_pipeline(staged_cfg, mode="all", watermark=effective_watermark)

    return sorted(out_dir.glob(f"{prefix}*"))
