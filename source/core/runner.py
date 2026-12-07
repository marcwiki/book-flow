from pathlib import Path
import re
import shutil
import yaml
import subprocess
import tempfile
import json  # oben bei den Imports ergänzen


from .gen_html import render_html_fragment, wrap_html_document
from .gen_epub import build_epub
from .gen_typst import render_typst_file
from .i18n_props import export_all_properties, load_target_translations
from .models import Block, CallBlock, HeadingBlock, ParagraphBlock, RenderContext, WatermarkInfo
from .obsidian_tree import build_book_tree, render_book_tree_to_files
from .parser import parse_folder
from .toc import build_book_toc
from .paths import DEFAULT_CSS_PATH, TYPST_LIB_DIR

import json

def _enable_obsidian_snippet(snippets_dir: Path, css_filename: str) -> None:
    """Aktiviert das CSS-Snippet in .obsidian/appearance.json (legt die Datei bei Bedarf an)."""
    snippet_stem = Path(css_filename).stem  # z. B. "styles" aus "styles.css"
    obsidian_dir = snippets_dir.parent
    appearance_path = obsidian_dir / "appearance.json"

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
  """Kopiert eine Datei und setzt das Ziel anschließend auf Read-Only."""
  if not src.is_file():
    return
  dst.parent.mkdir(parents=True, exist_ok=True)
  if dst.exists():
    dst.chmod(0o644)
  shutil.copy2(src, dst)
  dst.chmod(0o444)

def ensure_typst_installed() -> None:
    if shutil.which("typst") is None:
        raise RuntimeError(
            "Das Programm 'typst' wurde nicht gefunden. "
            "Bitte installiere Typst (z. B. via 'winget install Typst.Typst', "
            "'brew install typst' oder https://github.com)."
        )

def run_pipeline(config_path: Path, mode: str, watermark: WatermarkInfo) -> None:
  base_dir = config_path.resolve().parent
  book_id = base_dir.name  # z. B. "buch_1"
  config = yaml.safe_load(config_path.read_text(encoding="utf-8"))

  proj = config["project"]
  src_dir = (base_dir / proj["source_dir"]).resolve()
  i18n_src_dir = (base_dir / proj["i18n_source_dir"]).resolve()
  source_lang = proj["source_dir"].split("_")[-1]

  parsed_files = parse_folder(src_dir)

  if mode in ("extract", "all"):
    export_all_properties(parsed_files, i18n_src_dir)

  if mode in ("build", "all"):
    # Einheitlicher Index: welches <label> liegt in welchem Dateistamm (ohne Endung)?
    label_to_stem: dict[str, str] = {}
    for fname, blocks in parsed_files.items():
      if fname == "main.typ":
        continue
      stem = Path(fname).stem
      for b in blocks:
        if isinstance(b, (HeadingBlock, ParagraphBlock, CallBlock)):
          label_to_stem[b.label] = stem

    # Reihenfolge der #include-Dateien aus main.typ auslesen
    main_blocks = parsed_files.get("main.typ", [])
    main_raw = "\n".join(b.raw for b in main_blocks)
    included_typ_files = re.findall(r'#include\s+"([^"]+\.typ)"', main_raw)

    # Master-Stylesheet auflösen (Buch-spezifisches Override aus config.yaml oder Paket-Standard)
    if "stylesheet" in proj and proj["stylesheet"]:
        master_css = (base_dir / proj["stylesheet"]).resolve()
    else:
        master_css = DEFAULT_CSS_PATH
    if not master_css.is_file():
        print(f"[WARNUNG] Stylesheet nicht gefunden unter: '{master_css}'")
    css_name = master_css.name

    for target in config.get("targets", []):
      t_lang = target["lang"]
      t_prop_rel = target.get("i18n_target_dir")
      t_prop_dir = (base_dir / t_prop_rel).resolve() if t_prop_rel else None
      outputs = target.get("outputs", {})

      def get_trans(stem: str) -> dict[str, str]:
        if not t_prop_dir:
          return {}
        return load_target_translations(t_prop_dir, stem, t_lang)

      # Alle #meta-set(_key: "...") aus main.typ für diese Zielsprache auflösen
      main_trans = get_trans("main")
      target_meta: dict[str, str] = {}
      for b in main_blocks:
        if (
            isinstance(b, CallBlock)
            and b.func == "meta-set"
            and "_key" in b.params
            and b.body
        ):
          m_key = b.params["_key"]
          target_meta[m_key] = main_trans.get(b.label, b.body.strip())

      book_title = target_meta.get("book-title", f"Book ({t_lang})")

      # 1. Typst-Zielordner bauen (z. B. out/buch_1/buch_1_de_typst)
      if "typst" in outputs:
        out_dir = (base_dir / outputs["typst"]).resolve()
        out_dir.mkdir(parents=True, exist_ok=True)
        for filename, blocks in parsed_files.items():
          trans = get_trans(Path(filename).stem)
          rendered = render_typst_file(
              filename, blocks, trans, source_lang, t_lang, watermark=watermark
          )
          (out_dir / filename).write_text(rendered, encoding="utf-8")
        print(f"[typst:{t_lang}] Dateien unter '{out_dir}' aktualisiert.")

      # Buch-Inhaltsverzeichnis einmalig aufbauen, falls HTML oder Obsidian aktiv ist
      toc_entries = []
      if "html" in outputs or "obsidian" in outputs:
        toc_entries = build_book_toc(included_typ_files, parsed_files, get_trans)

      # 1b. PDF über Typst-CLI kompilieren
      if "pdf" in outputs:
          pdf_out = (base_dir / outputs["pdf"]).resolve()
          pdf_out.parent.mkdir(parents=True, exist_ok=True)

          # Wenn ein eigener Typst-Output gebaut wurde (z. B. DE), diesen nehmen; sonst src_dir (z. B. RU)
          typst_source_folder = (
              (base_dir / outputs["typst"]).resolve()
              if "typst" in outputs
              else src_dir
          )

          ensure_typst_installed()

          # Isolierter Build-Kontext mit eingebetteter Typst-Library unter /lib/
          with tempfile.TemporaryDirectory(prefix="bookflow_typst_") as tmp_dir:
              tmp_root = Path(tmp_dir)

              # 1. Buch-Quellen (main.typ, Kapitel) in tmp_root kopieren
              shutil.copytree(typst_source_folder, tmp_root, dirs_exist_ok=True)

              # 1b. Buch-Bilder (falls vorhanden) nach tmp_root/images/ kopieren
              book_images_dir = base_dir / "images"
              if book_images_dir.is_dir():
                  shutil.copytree(book_images_dir, tmp_root / "images", dirs_exist_ok=True)

              # 2. Mitgelieferte Typst-Library aus dem Paket nach tmp_root/lib/ kopieren
              target_lib = tmp_root / "lib"
              target_lib.mkdir(parents=True, exist_ok=True)
              for typ_file in TYPST_LIB_DIR.glob("*.typ"):
                  shutil.copy2(typ_file, target_lib / typ_file.name)

              main_typ = tmp_root / "main.typ"

              result = subprocess.run(
                  [
                      "typst",
                      "compile",
                      "--root",
                      str(tmp_root),
                      str(main_typ),
                      str(pdf_out),
                  ],
                  capture_output=True,
                  text=True,
                  encoding="utf-8",
              )

          if result.returncode == 0:
              print(f"[pdf:{t_lang}] PDF unter '{pdf_out}' erstellt.")
          else:
              print(f"[FEHLER pdf:{t_lang}] Typst-Kompilierung fehlgeschlagen:\n{result.stderr}")


      single_page_ctx = None
      epub_ctx = None

      # 2. HTML-Zielordner bauen (Einzelkapitel in out/buch_1/buch_1_de_html/ + Gesamt-HTML in out/buch_1/buch_1_de.html)
      if "html" in outputs:
        html_dir = (base_dir / outputs["html"]).resolve()
        html_dir.mkdir(parents=True, exist_ok=True)
        book_out_root = html_dir.parent  # z. B. out/buch_1/
        all_sections_html: list[str] = []

        # Read-Only-Kopie von book.css auf die gemeinsame Ebene out/buch_1/styles.css legen
        _copy_readonly(master_css, book_out_root / css_name)

        for filename in included_typ_files:
          if filename not in parsed_files:
            continue
          stem = Path(filename).stem
          blocks = parsed_files[filename]
          trans = get_trans(stem)

          # Einzelkapitel (liegt in buch_1_<lang>_html/ -> referenziert ../styles.css)
          chapter_ctx = RenderContext(
              lang=t_lang,
              translations=trans,
              meta=target_meta,
              toc_entries=toc_entries,
              label_to_target=label_to_stem,
              watermark=watermark,
          )
          chapter_fragment = render_html_fragment(blocks, chapter_ctx)
          chapter_doc = wrap_html_document(
              book_title,
              t_lang,
              chapter_fragment,
              stylesheet=f"../{css_name}",
              ctx=chapter_ctx,
          )
          (html_dir / f"{stem}.html").write_text(chapter_doc, encoding="utf-8")

          # Gesamt-HTML: label_to_target=None -> Links bleiben #label in derselben Datei
          single_page_ctx = RenderContext(
              lang=t_lang,
              translations=trans,
              meta=target_meta,
              toc_entries=toc_entries,
              label_to_target=None,
              watermark=watermark,
          )
          single_page_fragment = render_html_fragment(blocks, single_page_ctx)
          all_sections_html.append(
              f'<section id="file-{stem}">\n{single_page_fragment}\n</section>'
          )

        # Gesamt-HTML liegt direkt auf out/buch_1/<buch_id>_<lang>.html -> referenziert styles.css
        full_book_filename = f"{book_id}_{t_lang}.html"
        full_book_doc = wrap_html_document(
            book_title,
            t_lang,
            "\n<hr>\n".join(all_sections_html),
            stylesheet=css_name,
            ctx=single_page_ctx,
        )
        (book_out_root / full_book_filename).write_text(
            full_book_doc, encoding="utf-8"
        )
        print(
            f"[html:{t_lang}] {len(included_typ_files)} Kapitel in '{html_dir}'"
            f" + '{book_out_root / full_book_filename}' erstellt."
        )

      # 2b. EPUB-3-Datei bauen (z. B. out/buch_1/buch_1_de.epub)
      if "epub" in outputs:
          epub_out = (base_dir / outputs["epub"]).resolve()
          book_author = target_meta.get("book-author", "I. V. Arepjev")
          cover_file = base_dir / "images" / "cover.jpeg"

          epub_chapters: list[tuple[str, str]] = []
          for filename in included_typ_files:
              if filename not in parsed_files:
                  continue
              stem = Path(filename).stem
              blocks = parsed_files[filename]
              trans = get_trans(stem)

              epub_ctx = RenderContext(
                  lang=t_lang,
                  translations=trans,
                  meta=target_meta,
                  toc_entries=toc_entries,
                  label_to_target=label_to_stem,
                  html_ext=".xhtml",
                  toc_tag="div",
                  watermark=watermark,
              )
              fragment = render_html_fragment(blocks, epub_ctx)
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
          print(
              f"[epub:{t_lang}] {len(epub_chapters)} Kapitel in '{epub_out}' gepackt."
          )

      # 3. Obsidian-Markdown-Ordner bauen (z. B. buch_1_de_obsidian)
      if "obsidian" in outputs:
        obs_dir = (base_dir / outputs["obsidian"]).resolve()
        obs_dir.mkdir(parents=True, exist_ok=True)

        if master_css.is_file():
          snippets_dir = obs_dir / ".obsidian" / "snippets"
          snippets_dir.mkdir(parents=True, exist_ok=True)
          shutil.copy2(master_css, snippets_dir / css_name)
          _enable_obsidian_snippet(snippets_dir, css_name)


        obs_label_to_target: dict[str, str] = (
            dict(label_to_stem) if label_to_stem else {}
        )

        # Alle Übersetzungen des Buches zusammenführen
        merged_trans: dict[str, str] = {}
        chapter_files: list[tuple[str, list[Block]]] = []
        for filename in included_typ_files:
          if filename not in parsed_files:
            continue
          stem = Path(filename).stem
          merged_trans.update(get_trans(stem))
          chapter_files.append((filename, parsed_files[filename]))

        obs_ctx = RenderContext(
            lang=t_lang,
            translations=merged_trans,
            meta=target_meta,
            toc_entries=toc_entries,
            label_to_target=obs_label_to_target,
            watermark=watermark,
        )

        # PASS 1: Gesamtbaum über alle Dateien aufbauen
        book_root = build_book_tree(chapter_files, obs_ctx, book_prefix="b1")

        # PASS 2: Bestehende generierte Unterordner (moc/ & content/) sauber leeren & schreiben
        for sub in ("moc", "content"):
          sub_dir = obs_dir / sub
          if sub_dir.exists():
            shutil.rmtree(sub_dir)
          sub_dir.mkdir(parents=True, exist_ok=True)

        md_files = render_book_tree_to_files(book_root, obs_ctx)
        for rel_path, md_content in md_files.items():
          (obs_dir / rel_path).write_text(md_content, encoding="utf-8")

        # _Book_Index.md aus den obersten Knoten des Gesamtbaums erstellen
        toc_lines: list[str] = [f"# {book_title}", ""]
        for top_node in book_root.children:
          toc_lines.append(f"- [[{top_node.stem}]]")

        (obs_dir / "_Book_Index.md").write_text(
            "\n".join(toc_lines) + "\n", encoding="utf-8"
        )
        print(
            f"[obsidian:{t_lang}] {len(md_files)} Knoten-Dateien +"
            f" _Book_Index.md unter '{obs_dir}' erstellt."
        )
