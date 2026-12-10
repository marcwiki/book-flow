"""End-to-end smoke tests for the Book-Flow parser, i18n, builders, bundler, and webhook."""

from __future__ import annotations

import hashlib
import hmac
import json
from pathlib import Path
import shutil
import zipfile

import pytest

from source.core.build_bundle import create_delivery_bundle
from source.core.i18n_props import read_properties, write_properties
from source.core.models import (
    CallBlock,
    DeliveryOrder,
    HeadingBlock,
    ParagraphBlock,
    TypstSubsetError,
    WatermarkInfo,
)
from source.core.parser import parse_document, parse_folder
from source.core.runner import run_pipeline

MANUAL_DIR = Path(__file__).resolve().parent.parent / "books" / "manual"


# ==============================================================================
# 1. SUBSET PARSER & LINTER TESTS
# ==============================================================================
def test_parser_accepts_valid_subset() -> None:
    sample = """
    #import "/lib/mod.typ": *

    = Chapter One <h1:ch1>

    A normal paragraph with *bold* and `<code>` text. <p:intro>

    #summary-box(title: "Note:", _type: "info")[Box body] <box:1>
    """
    blocks = parse_document(sample, filename="sample.typ")
    labeled = [
        b for b in blocks if isinstance(b, (HeadingBlock, ParagraphBlock, CallBlock))
    ]
    assert [b.label for b in labeled] == ["h1:ch1", "p:intro", "box:1"]


def test_parser_rejects_missing_label() -> None:
    with pytest.raises(TypstSubsetError, match="Missing mandatory <label>"):
        parse_document("A paragraph without a trailing label.\n", filename="bad.typ")


def test_parser_rejects_duplicate_labels_across_files(tmp_path: Path) -> None:
    (tmp_path / "a.typ").write_text("= Title A <dup:id>\n", encoding="utf-8")
    (tmp_path / "b.typ").write_text("= Title B <dup:id>\n", encoding="utf-8")

    with pytest.raises(TypstSubsetError, match="Duplicate label <dup:id>"):
        parse_folder(tmp_path)

def test_properties_roundtrip_preserves_special_chars(tmp_path: Path) -> None:
    prop_file = tmp_path / "chapter.properties"
    entries = [
        ("h1:intro", "Einführung: Übung = Erfolg"),
        ("p:multiline", "First line\nSecond line with Кириллица"),
        ("p:backslash", r"Path C:\notes\new_file and literal \n sequence"),
    ]
    write_properties(entries, prop_file)
    loaded = read_properties(prop_file)

    assert loaded == dict(entries)

# ==============================================================================
# 2. .PROPERTIES ROUND-TRIP TESTS
# ==============================================================================
def test_properties_roundtrip_preserves_special_chars(tmp_path: Path) -> None:
    prop_file = tmp_path / "chapter.properties"
    entries = [
        ("h1:intro", "Einführung: Übung = Erfolg"),
        ("p:multiline", "First line\nSecond line with Кириллица"),
    ]
    write_properties(entries, prop_file)
    loaded = read_properties(prop_file)

    assert loaded == dict(entries)


# ==============================================================================
# 3. FULL MULTI-FORMAT BUILD & SOCIAL DRM BUNDLE TEST
# ==============================================================================
@pytest.mark.skipif(
    shutil.which("typst") is None,
    reason="Typst CLI binary is not installed in this environment",
)
def test_full_manual_pipeline_and_delivery_bundle(tmp_path: Path) -> None:
    # Copy books/manual into an isolated workspace structure: tmp_path/books/manual
    book_copy = tmp_path / "books" / "manual"
    shutil.copytree(MANUAL_DIR, book_copy)
    cfg_path = book_copy / "config.yaml"

    watermark = WatermarkInfo.from_raw("Jane Reader|ORD-TEST-001")
    assert watermark is not None

    run_pipeline(cfg_path, mode="all", watermark=watermark)

    out_dir = tmp_path / "out" / "manual"
    assert (out_dir / "manual_de.pdf").is_file()
    assert (out_dir / "manual_de.html").is_file()
    assert (out_dir / "manual_de_html").is_dir()

    # Verify EPUB 3 structure (mimetype must be first and uncompressed)
    epub_path = out_dir / "manual_de.epub"
    assert epub_path.is_file()
    with zipfile.ZipFile(epub_path, "r") as zf:
        names = zf.namelist()
        assert names[0] == "mimetype"
        assert zf.getinfo("mimetype").compress_type == zipfile.ZIP_STORED
        assert "OEBPS/content.opf" in names
        assert "OEBPS/nav.xhtml" in names

    # Verify Obsidian Vault & auto-enabled CSS snippet
    obs_dir = out_dir / "manual_de_obsidian"
    assert (obs_dir / "_Book_Index.md").is_file()
    assert (obs_dir / ".obsidian" / "snippets" / "styles.css").is_file()
    appearance = json.loads(
        (obs_dir / ".obsidian" / "appearance.json").read_text(encoding="utf-8")
    )
    assert "styles" in appearance["enabledCssSnippets"]

    #verifay bilingual features
    bilingual_html = (out_dir / "manual_de-en.html").read_text(encoding="utf-8")
    assert "bilingual-row" in bilingual_html

    bilingual_obs = out_dir / "manual_de-en_obsidian"
    assert any(
        "[!quote]- Original" in md.read_text(encoding="utf-8")
        for md in bilingual_obs.rglob("*.md")
    )

    # Verify Social DRM delivery ZIP bundle & SHA-256 manifest
    order = DeliveryOrder(
        order_id="ORD-TEST-001",
        customer_name="Jane Reader",
        customer_email="jane@example.com",
        book_id="manual",
        target_language="en",
    )
    bundles_dir = tmp_path / "workspace" / "bundles"
    bundles_dir.mkdir(parents=True)
    zip_path = create_delivery_bundle(order, out_dir, bundles_dir)
    assert zip_path.is_file()

    with zipfile.ZipFile(zip_path, "r") as zf:
        bundled_names = set(zf.namelist())
        assert "manifest.json" in bundled_names
        assert "manual_en.pdf" in bundled_names
        assert "manual_de-en.pdf" in bundled_names
        assert "manual_de-en.html" in bundled_names
        assert any(name.startswith("manual_de-en_obsidian/") for name in bundled_names)
        assert not any(name.startswith("manual_en_typst/") for name in bundled_names)

        manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
        assert manifest["order_id"] == "ORD-TEST-001"
        assert len(manifest["files"]) >= 5

def test_bilingual_block_renderers() -> None:
    """Verifies TypstRenderer, HtmlRenderer, and ObsidianRenderer via RenderContext."""
    from source.core.gen_html import render_html_fragment
    from source.core.gen_obsidian import render_obsidian_blocks
    from source.core.gen_typst import render_typst_file
    from source.core.models import RenderContext

    blocks = parse_document(
        "= Kapitel 1 <h1:k1>\n\nOriginaltext im Absatz. <p:k1>\n",
        filename="01_k1.typ",
    )
    translations = {"h1:k1": "Chapter 1", "p:k1": "Translated paragraph."}

    typst_out = render_typst_file(
        "01_k1.typ", blocks, translations, "de", "en", bilingual=True
    )
    assert "#bilingual-head[Kapitel 1][Chapter 1] <h1:k1>" in typst_out
    assert "#bilingual-pair[" in typst_out

    ctx = RenderContext(
        lang="en", source_lang="de", translations=translations, bilingual=True
    )
    html_out = render_html_fragment(blocks, ctx)
    assert 'class="bilingual-row"' in html_out

    obs_out = render_obsidian_blocks(blocks, ctx)
    assert "> [!quote]- Original (DE)" in obs_out

# ==============================================================================
# 4. SHOP WEBHOOK SIGNATURE TESTS
# ==============================================================================
def test_webhook_signature_verification(monkeypatch: pytest.MonkeyPatch) -> None:
    fastapi = pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient
    import source.interfaces.webhook_server as srv

    monkeypatch.setattr(srv, "WEBHOOK_SECRET", "unit_test_secret")
    # Stub out background worker so the HTTP test does not trigger a real build
    monkeypatch.setattr(srv, "process_order_pipeline", lambda order: None)

    client = TestClient(srv.app)
    payload = {
        "order_id": "ORD-900",
        "customer_name": "Test Buyer",
        "customer_email": "buyer@example.com",
        "book_id": "manual",
        "target_language": "de",
    }
    raw_body = json.dumps(payload).encode("utf-8")

    # 1. Invalid signature -> 401
    bad_resp = client.post(
        "/webhooks/shop-order",
        content=raw_body,
        headers={"X-Shop-Signature": "invalid_signature"},
    )
    assert bad_resp.status_code == 401

    # 2. Valid HMAC-SHA256 signature -> 202
    valid_sig = hmac.new(b"unit_test_secret", raw_body, hashlib.sha256).hexdigest()
    ok_resp = client.post(
        "/webhooks/shop-order",
        content=raw_body,
        headers={"X-Shop-Signature": valid_sig},
    )
    assert ok_resp.status_code == 202
    assert ok_resp.json()["status"] == "accepted"
