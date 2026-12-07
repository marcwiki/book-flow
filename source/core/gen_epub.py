"""Standards-compliant EPUB 3 packager with XML ID sanitization and Social DRM metadata."""

from __future__ import annotations

from datetime import datetime, timezone
import html
from pathlib import Path
import re
import uuid
import zipfile

from .gen_html import render_exlibris_html
from .models import RenderContext, TocEntry

_VOID_TAGS_RE = re.compile(r"<(meta|link|br|hr|img)(\b[^>]*?)(?<!/)>", re.IGNORECASE)
_ID_ATTR_RE = re.compile(r'\bid="([^"]+)"')
_HREF_FRAG_RE = re.compile(r'href="([^"#]*#)([^"]+)"')

_NS_XHTML = "http://www.w3.org/1999/xhtml"
_NS_EPUB = "http://www.idpf.org/2007/ops"
_NS_OPF = "http://www.idpf.org/2007/opf"
_NS_DC = "http://purl.org"
_NS_DCTERMS = "http://purl.org"


def _sanitize_xml_ids(xhtml_str: str) -> str:
    """Replaces colons in id attributes and fragment links for strict EPUB 3 XML parsers."""
    xhtml_str = _ID_ATTR_RE.sub(
        lambda m: f'id="{m.group(1).replace(":", "__")}"', xhtml_str
    )
    xhtml_str = _HREF_FRAG_RE.sub(
        lambda m: f'href="{m.group(1)}{m.group(2).replace(":", "__")}"', xhtml_str
    )
    return xhtml_str


def _to_xhtml(html_str: str) -> str:
    """Self-closes HTML5 void elements to ensure well-formed XHTML."""
    return _VOID_TAGS_RE.sub(r"<\1\2/>", html_str)


def _wrap_xhtml_chapter(
    title: str,
    lang: str,
    body_html: str,
    css_class: str = "book-pdf-look",
    ctx: RenderContext | None = None,
) -> str:
    """Wraps a chapter HTML fragment inside an EPUB 3 compliant XHTML document."""
    body_xhtml = _sanitize_xml_ids(_to_xhtml(body_html))
    bilingual_style = ""
    if ctx is not None and ctx.bilingual:
        bp = max(int(ctx.bilingual_breakpoint), 200)
        bilingual_style = (
            '\n  <style type="text/css">\n'
            "    .bilingual-row { display: grid; grid-template-columns: 1fr 1fr; gap: 1.5rem; align-items: start; margin-bottom: 1em; }\n"
            "    .bilingual-source { opacity: 0.82; border-right: 1px solid rgba(128, 128, 128, 0.25); padding-right: 1rem; }\n"
            "    .bilingual-row > div > :first-child { margin-top: 0; }\n"
            "    .bilingual-row > div > :last-child { margin-bottom: 0; }\n"
            f"    @media (max-width: {bp}px) {{\n"
            "      .bilingual-row { grid-template-columns: 1fr; gap: 0.4rem; }\n"
            "      .bilingual-source { border-right: none; border-left: 2px solid rgba(128, 128, 128, 0.35); padding-right: 0; padding-left: 0.75rem; font-size: 0.92em; }\n"
            "    }\n"
            "  </style>"
        )

    return (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        "<!DOCTYPE html>\n"
        f'<html xmlns="{_NS_XHTML}" xmlns:epub="{_NS_EPUB}" '
        f'xml:lang="{html.escape(lang)}" lang="{html.escape(lang)}">\n'
        "<head>\n"
        '  <meta charset="utf-8"/>\n'
        f"  <title>{html.escape(title)}</title>\n"
        f'  <link rel="stylesheet" type="text/css" href="styles.css"/>{bilingual_style}\n'
        "</head>\n"
        f'<body class="{html.escape(css_class)}">\n'
        f"{body_xhtml}\n"
        "</body>\n"
        "</html>\n"
    )



def _build_nav_xhtml(
    title: str,
    nav_title: str,
    lang: str,
    toc_entries: list[TocEntry],
    css_class: str,
) -> str:
    """Generates the EPUB 3 navigation document (nav.xhtml) from resolved TocEntries."""
    items: list[str] = []
    for entry in toc_entries:
        # Include top-level chapters and sections (H1 & H2) in the e-reader TOC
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
    return (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        "<!DOCTYPE html>\n"
        f'<html xmlns="{_NS_XHTML}" xmlns:epub="{_NS_EPUB}" '
        f'xml:lang="{html.escape(lang)}" lang="{html.escape(lang)}">\n'
        "<head>\n"
        '  <meta charset="utf-8"/>\n'
        f"  <title>{html.escape(title)}</title>\n"
        '  <link rel="stylesheet" type="text/css" href="styles.css"/>\n'
        "</head>\n"
        f'<body class="{html.escape(css_class)}">\n'
        '  <nav epub:type="toc" id="toc">\n'
        f"    <h1>{html.escape(nav_title)}</h1>\n"
        "    <ol>\n"
        f"{nav_list}\n"
        "    </ol>\n"
        "  </nav>\n"
        "</body>\n"
        "</html>\n"
    )


def _build_content_opf(
    title: str,
    author: str,
    lang: str,
    chapter_stems: list[str],
    has_cover: bool,
    cover_filename: str,
    ctx: RenderContext,
) -> str:
    """Builds the EPUB 3 package document (metadata, manifest, and reading spine)."""
    book_uuid = f"urn:uuid:{uuid.uuid4()}"
    modified = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    watermark_meta = ""
    if ctx.watermark is not None:
        wm = ctx.watermark
        watermark_meta = (
            f'\n    <dc:identifier id="license-id">urn:license:{html.escape(wm.fingerprint, quote=True)}</dc:identifier>'
            f'\n    <dc:rights>Licensed to {html.escape(wm.buyer_name, quote=True)} (Order {html.escape(wm.order_id, quote=True)})</dc:rights>'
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

    return (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        f'<package xmlns="{_NS_OPF}" xmlns:dc="{_NS_DC}" xmlns:dcterms="{_NS_DCTERMS}" '
        f'version="3.0" unique-identifier="BookId" xml:lang="{html.escape(lang, quote=True)}">\n'
        "  <metadata>\n"
        f'    <dc:identifier id="BookId">{book_uuid}</dc:identifier>{watermark_meta}\n'
        f"    <dc:title>{html.escape(title, quote=True)}</dc:title>\n"
        f"    <dc:creator>{html.escape(author, quote=True)}</dc:creator>\n"
        f"    <dc:language>{html.escape(lang, quote=True)}</dc:language>\n"
        f'    <meta property="dcterms:modified">{modified}</meta>\n'
        "  </metadata>\n"
        "  <manifest>\n"
        f"{chr(10).join(manifest_items)}\n"
        "  </manifest>\n"
        "  <spine>\n"
        f"{chr(10).join(spine_items)}\n"
        "  </spine>\n"
        "</package>\n"
    )


def _build_cover_xhtml(title: str, lang: str, cover_filename: str) -> str:
    """Creates a full-bleed cover XHTML page for the start of the EPUB."""
    return (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        "<!DOCTYPE html>\n"
        f'<html xmlns="{_NS_XHTML}" xmlns:epub="{_NS_EPUB}" '
        f'xml:lang="{html.escape(lang, quote=True)}" lang="{html.escape(lang, quote=True)}">\n'
        "<head>\n"
        '  <meta charset="utf-8"/>\n'
        f"  <title>{html.escape(title, quote=True)}</title>\n"
        '  <style type="text/css">\n'
        "    body { margin: 0; padding: 0; text-align: center; background-color: #000000; }\n"
        "    .cover-wrap { height: 100vh; display: flex; align-items: center; justify-content: center; }\n"
        "    img { max-width: 100%; max-height: 100vh; object-fit: contain; }\n"
        "  </style>\n"
        "</head>\n"
        '<body epub:type="cover">\n'
        '  <div class="cover-wrap">\n'
        f'    <img src="{html.escape(cover_filename, quote=True)}" alt="{html.escape(title, quote=True)}"/>\n'
        "  </div>\n"
        "</body>\n"
        "</html>\n"
    )


def build_epub(
    epub_path: Path,
    title: str,
    author: str,
    chapters: list[tuple[str, str]],
    css_path: Path,
    cover_path: Path | None,
    ctx: RenderContext,
) -> None:
    """Packages all chapters, stylesheet, navigation, and cover into an EPUB 3 archive."""
    epub_path.parent.mkdir(parents=True, exist_ok=True)
    has_cover = cover_path is not None and cover_path.is_file()
    cover_name = cover_path.name if has_cover and cover_path else ""

    container_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">\n'
        "  <rootfiles>\n"
        '    <rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/>\n'
        "  </rootfiles>\n"
        "</container>\n"
    )

    with zipfile.ZipFile(epub_path, "w") as zf:
        # 1. mimetype MUST be the first entry in the archive and stored uncompressed
        zf.writestr("mimetype", "application/epub+zip", compress_type=zipfile.ZIP_STORED)

        # 2. OCF container descriptor
        zf.writestr("META-INF/container.xml", container_xml, compress_type=zipfile.ZIP_DEFLATED)

        # 3. Stylesheet and optional cover page
        if css_path.is_file():
            zf.write(css_path, "OEBPS/styles.css", compress_type=zipfile.ZIP_DEFLATED)
        if has_cover and cover_path:
            zf.write(cover_path, f"OEBPS/{cover_name}", compress_type=zipfile.ZIP_DEFLATED)
            cover_xhtml = _build_cover_xhtml(title, ctx.lang, cover_name)
            zf.writestr("OEBPS/cover.xhtml", cover_xhtml, compress_type=zipfile.ZIP_DEFLATED)

        # 4. Chapter XHTML files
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
                title, ctx.lang, full_fragment, ctx.css_class, ctx=ctx
            )
            zf.writestr(
                f"OEBPS/{stem}.xhtml", xhtml_doc, compress_type=zipfile.ZIP_DEFLATED
            )

        # 5. EPUB 3 navigation and package manifest
        nav_title = ctx.meta.get("nav-title", "Contents")
        nav_xhtml = _build_nav_xhtml(
            title, nav_title, ctx.lang, ctx.toc_entries, ctx.css_class
        )
        zf.writestr("OEBPS/nav.xhtml", nav_xhtml, compress_type=zipfile.ZIP_DEFLATED)

        content_opf = _build_content_opf(
            title, author, ctx.lang, stems, has_cover, cover_name, ctx
        )
        zf.writestr("OEBPS/content.opf", content_opf, compress_type=zipfile.ZIP_DEFLATED)
