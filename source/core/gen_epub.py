from datetime import datetime, timezone
import html
from pathlib import Path
import re
import uuid
import zipfile

from .models import RenderContext, TocEntry
from .gen_html import render_exlibris_html

_VOID_TAGS_RE = re.compile(r"<(meta|link|br|hr|img)(\b[^>]*?)(?<!/)>", re.IGNORECASE)
_ID_ATTR_RE = re.compile(r'\bid="([^"]+)"')
_HREF_FRAG_RE = re.compile(r'href="([^"#]*#)([^"]+)"')

def _sanitize_xml_ids(xhtml_str: str) -> str:
  """Ersetzt Doppelpunkte in id-Attributen und Fragment-Links für strikte EPUB-3-XML-Parser."""
  xhtml_str = _ID_ATTR_RE.sub(
      lambda m: f'id="{m.group(1).replace(":", "__")}"', xhtml_str
  )
  xhtml_str = _HREF_FRAG_RE.sub(
      lambda m: f'href="{m.group(1)}{m.group(2).replace(":", "__")}"', xhtml_str
  )
  return xhtml_str

def _to_xhtml(html_str: str) -> str:
  """Macht HTML5-Fragments/Dokumente für EPUB-3-Parser (XML) wohlgeformt."""
  return _VOID_TAGS_RE.sub(r"<\1\2/>", html_str)

def _wrap_xhtml_chapter(
    title: str, lang: str, body_html: str, css_class: str = "book-pdf-look"
) -> str:
  """Verpackt ein Kapitel-Fragment in ein EPUB-3-konformes XHTML-Dokument."""
  body_xhtml = _sanitize_xml_ids(_to_xhtml(body_html))
  return f"""<?xml version="1.0" encoding="utf-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" xml:lang="{html.escape(lang)}" lang="{html.escape(lang)}">
<head>
  <meta charset="utf-8"/>
  <title>{html.escape(title)}</title>
  <link rel="stylesheet" type="text/css" href="styles.css"/>
</head>
<body class="{html.escape(css_class)}">
{body_xhtml}
</body>
</html>
"""

def _build_nav_xhtml(
    title: str,
    nav_title: str,
    lang: str,
    toc_entries: list[TocEntry],
    css_class: str,
) -> str:
  """Erzeugt die EPUB-3-Navigationsdatei (nav.xhtml) aus den bestehenden TocEntries."""
  items: list[str] = []
  for entry in toc_entries:
    # Nur Hauptkapitel (Level 1 & 2) im E-Reader-Inhaltsverzeichnis anzeigen
    if entry.level > 2:
      continue
    num = f"{entry.number}. " if entry.number else ""
    safe_label = entry.label.replace(":", "__")
    href = f"{entry.file_stem}.xhtml#{safe_label}"
    items.append(
        f'      <li><a href="{html.escape(href)}">{html.escape(num + entry.title)}</a></li>'
    )

  if not items:
    items.append('      <li><a href="00_05_title_page.xhtml">Start</a></li>')

  nav_list = "\n".join(items)

  return f"""<?xml version="1.0" encoding="utf-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" xml:lang="{html.escape(lang)}" lang="{html.escape(lang)}">
<head>
  <meta charset="utf-8"/>
  <title>{html.escape(title)}</title>
  <link rel="stylesheet" type="text/css" href="styles.css"/>
</head>
<body class="{html.escape(css_class)}">
  <nav epub:type="toc" id="toc">
    <h1>{html.escape(nav_title)}</h1>
    <ol>
{nav_list}
    </ol>
  </nav>
</body>
</html>
"""

def _build_content_opf(
    title: str,
    author: str,
    lang: str,
    chapter_stems: list[str],
    has_cover: bool,
    cover_filename: str,
    ctx: RenderContext,
) -> str:
  """Erstellt das EPUB-3-Paketdokument (Metadaten, Manifest & Spine)."""
  book_uuid = f"urn:uuid:{uuid.uuid4()}"
  modified = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

  watermark_meta = ""
  if ctx.watermark is not None:
    wm = ctx.watermark
    watermark_meta = (
        f'\n    <dc:identifier id="license-id">urn:license:{html.escape(wm.fingerprint, quote=True)}</dc:identifier>'
        f'\n    <dc:rights>Lizenziert für {html.escape(wm.buyer_name, quote=True)} (Bestellung {html.escape(wm.order_id, quote=True)})</dc:rights>'
    )

  manifest_items = [
      '    <item id="css" href="styles.css" media-type="text/css"/>',
      '    <item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>',
  ]
  spine_items: list[str] = []

  if has_cover:
    mime = "image/png" if cover_filename.lower().endswith(".png") else "image/jpeg"
    manifest_items.append(
        f'    <item id="cover-image" href="{html.escape(cover_filename, quote=True)}" media-type="{mime}" properties="cover-image"/>'
    )
    manifest_items.append(
        '    <item id="cover-page" href="cover.xhtml" media-type="application/xhtml+xml"/>'
    )
    spine_items.append('    <itemref idref="cover-page"/>')

  for idx, stem in enumerate(chapter_stems):
    item_id = f"ch_{idx:03d}"
    manifest_items.append(
        f'    <item id="{item_id}" href="{html.escape(stem, quote=True)}.xhtml" media-type="application/xhtml+xml"/>'
    )
    spine_items.append(f'    <itemref idref="{item_id}"/>')


  return f"""<?xml version="1.0" encoding="utf-8"?>
<package xmlns="http://www.idpf.org/2007/opf" xmlns:dc="http://purl.org/dc/elements/1.1" xmlns:dcterms="http://purl.org/dc/terms" version="3.0" unique-identifier="BookId" xml:lang="{html.escape(lang, quote=True)}">
  <metadata>
    <dc:identifier id="BookId">{book_uuid}</dc:identifier>{watermark_meta}
    <dc:title>{html.escape(title, quote=True)}</dc:title>
    <dc:creator>{html.escape(author, quote=True)}</dc:creator>
    <dc:language>{html.escape(lang, quote=True)}</dc:language>
    <meta property="dcterms:modified">{modified}</meta>
  </metadata>
  <manifest>
{chr(10).join(manifest_items)}
  </manifest>
  <spine>
{chr(10).join(spine_items)}
  </spine>
</package>
"""

def _build_cover_xhtml(title: str, lang: str, cover_filename: str) -> str:
  """Erstellt eine randlose Vollbild-Cover-Seite für den Anfang des EPUBs."""
  ns_xhtml = "http://" + "www.w3.org/1999/xhtml"
  ns_epub = "http://" + "www.idpf.org/2007/ops"
  return f"""<?xml version="1.0" encoding="utf-8"?>
<!DOCTYPE html>
<html xmlns="{ns_xhtml}" xmlns:epub="{ns_epub}" xml:lang="{html.escape(lang, quote=True)}" lang="{html.escape(lang, quote=True)}">
<head>
  <meta charset="utf-8"/>
  <title>{html.escape(title, quote=True)}</title>
  <style type="text/css">
    body {{ margin: 0; padding: 0; text-align: center; background-color: #000000; }}
    .cover-wrap {{ height: 100vh; display: flex; align-items: center; justify-content: center; }}
    img {{ max-width: 100%; max-height: 100vh; object-fit: contain; }}
  </style>
</head>
<body epub:type="cover">
  <div class="cover-wrap">
    <img src="{html.escape(cover_filename, quote=True)}" alt="{html.escape(title, quote=True)}"/>
  </div>
</body>
</html>
"""


def build_epub(
    epub_path: Path,
    title: str,
    author: str,
    chapters: list[tuple[str, str]],  # Liste aus (stem, body_html_fragment)
    css_path: Path,
    cover_path: Path | None,
    ctx: RenderContext,
) -> None:
  """Packt alle Kapitel, CSS und Cover in eine standardkonforme EPUB-3-Datei."""
  epub_path.parent.mkdir(parents=True, exist_ok=True)
  has_cover = cover_path is not None and cover_path.is_file()
  cover_name = cover_path.name if has_cover and cover_path else ""

  container_xml = """<?xml version="1.0" encoding="UTF-8"?>
  <container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
    <rootfiles>
      <rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/>
    </rootfiles>
  </container>
  """

  with zipfile.ZipFile(epub_path, "w") as zf:
    # 1. mimetype MUSS die allererste Datei sein und UNKOMPRIMIERT (ZIP_STORED) gespeichert werden!
    zf.writestr("mimetype", "application/epub+zip", compress_type=zipfile.ZIP_STORED)

    # 2. Container-XML
    zf.writestr("META-INF/container.xml", container_xml, compress_type=zipfile.ZIP_DEFLATED)

    # 3. Stylesheet & Cover
    if css_path.is_file():
      zf.write(css_path, "OEBPS/styles.css", compress_type=zipfile.ZIP_DEFLATED)
    if has_cover and cover_path:
      zf.write(cover_path, f"OEBPS/{cover_name}", compress_type=zipfile.ZIP_DEFLATED)
      cover_xhtml = _build_cover_xhtml(title, ctx.lang, cover_name)
      zf.writestr("OEBPS/cover.xhtml", cover_xhtml, compress_type=zipfile.ZIP_DEFLATED)

    # 4. Kapitel als XHTML
    exlibris_html = render_exlibris_html(ctx)
    stems: list[str] = []
    for idx, (stem, fragment) in enumerate(chapters):
      stems.append(stem)
      full_fragment = (
          f"{fragment}\n{exlibris_html}"
          if idx == 0 and exlibris_html
          else fragment
      )
      xhtml_doc = _wrap_xhtml_chapter(
          title, ctx.lang, full_fragment, ctx.css_class
      )
      zf.writestr(
          f"OEBPS/{stem}.xhtml", xhtml_doc, compress_type=zipfile.ZIP_DEFLATED
      )


    # 5. Navigation & content.opf
    nav_title = ctx.meta.get("nav-title", "Contents")
    nav_xhtml = _build_nav_xhtml(
        title, nav_title, ctx.lang, ctx.toc_entries, ctx.css_class
    )
    zf.writestr("OEBPS/nav.xhtml", nav_xhtml, compress_type=zipfile.ZIP_DEFLATED)

    opf_xml = _build_content_opf(
        title=title,
        author=author,
        lang=ctx.lang,
        chapter_stems=stems,
        has_cover=has_cover,
        cover_filename=cover_name,
        ctx=ctx,
    )
    zf.writestr("OEBPS/content.opf", opf_xml, compress_type=zipfile.ZIP_DEFLATED)
