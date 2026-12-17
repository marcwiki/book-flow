"""Format builder for self-contained Obsidian Knowledge Vaults with MOCs."""

from __future__ import annotations

import json
from pathlib import Path
import shutil

from source.core.obsidian_tree import build_book_tree, render_book_tree_to_files
from source.core.publishing import Block, BuildJob, DocNode, strip_label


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


def build_obsidian_format(obs_dir: Path, job: BuildJob) -> None:
    """Generates a self-contained Obsidian Knowledge Vault with MOCs and CSS snippet."""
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
