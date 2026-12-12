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

def test_underscore_labels_skip_i18n_and_passthrough_typst() -> None:
    """Ensures '_'-prefixed labels are excluded from .properties and preserved verbatim in Typst."""
    from source.core.gen_typst import render_typst_file
    from source.core.i18n_props import _collect_file_entries

    sample = (
        "#layout-main-toc(h1-font: font-serif) <_outline_toc>\n\n"
        "#custom-widget(mode: auto)[Unchanged] <_widget>\n\n"
        "Translatable paragraph. <p:text>\n"
    )
    blocks = parse_document(sample, filename="toc.typ")

    # 1. Only <p:text> should be exported to .properties
    entries = _collect_file_entries(blocks)
    assert entries == [("p:text", "Translatable paragraph.")]

    # 2. Both '_' blocks must pass through verbatim in monolingual and bilingual Typst
    for bilingual in (False, True):
        typst_out = render_typst_file(
            "toc.typ",
            blocks,
            {"p:text": "Translated paragraph."},
            "de",
            "en",
            bilingual=bilingual,
        )
        assert "#layout-main-toc(h1-font: font-serif) <_outline_toc>" in typst_out
        assert "#custom-widget(mode: auto)[Unchanged] <_widget>" in typst_out

# ==============================================================================
# 2. .PROPERTIES ROUND-TRIP TESTS
# ==============================================================================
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

@pytest.mark.skipif(
    shutil.which("typst") is None,
    reason="Typst CLI binary is not installed in this environment",
)
def test_pod_interior_and_dynamic_cover_compilation(tmp_path: Path) -> None:
    """Compiles a minimal book with pdf_pod enabled and verifies even pages + dynamic cover."""
    from source.core.gen_pod import count_pdf_pages

    book_dir = tmp_path / "books" / "pod_sample"
    src_dir = book_dir / "src_de"
    i18n_dir = book_dir / "i18n" / "source"
    src_dir.mkdir(parents=True)
    i18n_dir.mkdir(parents=True)

    (book_dir / "config.yaml").write_text(
        """
project:
  source_dir: "src_de"
  i18n_source_dir: "i18n/source"

pod:
  trim_width_mm: 148.0
  trim_height_mm: 210.0
  bleed_mm: 3.0
  paper_thickness_mm: 0.11

targets:
  - lang: "de"
    outputs:
      pdf_pod: "../../out/pod_sample/pod_sample_de_pod.pdf"
""".strip(),
        encoding="utf-8",
    )

    # Deliberately create 1 content page so finalize-pod-pages() must pad to 2 pages
    (src_dir / "main.typ").write_text(
        """
#import "/lib/mod.typ": *

#meta-set(_key: "book-title")[PoD Testbuch] <meta:title>
#meta-set(_key: "book-author")[Marc Autor] <meta:author>
#meta-set(_key: "book-subtitle")[Ein Untertitel] <meta:subtitle>
#meta-set(_key: "book-blurb")[Klappentext für die Rückseite.] <meta:blurb>
#meta-set(_key: "book-isbn")[978-3-00-000000-0] <meta:isbn>

#show: book-template.with(lang: "de")
#include "01_chap.typ"
""".strip(),
        encoding="utf-8",
    )
    (src_dir / "01_chap.typ").write_text(
        """
#import "/lib/mod.typ": *

== Erstes Kapitel <h1:ch1>

Ein kurzer Absatz auf einer einzelnen Seite. <p:1>
""".strip(),
        encoding="utf-8",
    )

    run_pipeline(book_dir / "config.yaml", mode="build")

    out_dir = tmp_path / "out" / "pod_sample"
    interior_pdf = out_dir / "pod_sample_de_pod.pdf"
    cover_pdf = out_dir / "pod_sample_de_pod_cover.pdf"

    assert interior_pdf.is_file()
    assert cover_pdf.is_file()

    # Interior must be padded to an even page count (2 pages) for duplex PoD printing
    assert count_pdf_pages(interior_pdf) % 2 == 0
    # Full-wrap cover is always a single landscape sheet
    assert count_pdf_pages(cover_pdf) == 1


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

# ==============================================================================
# 5. HYBRID POD (GELATO / LULU), STRIPE & SIGNED PDF DELIVERY TESTS
# ==============================================================================
def test_pod_spine_calculation_and_hybrid_routing(tmp_path: Path) -> None:
    """Verifies dynamic spine calculation, CH->Gelato / EU->Lulu routing, and SQLite ledger."""
    from source.core.gen_pod import PodDimensions, calculate_spine_width_mm
    from source.core.models import FulfillmentOrder, ProductSpec, ShippingAddress
    from source.interfaces.pod_router import HybridPrintRouter, OrderLedger

    # 1. Spine width for 200 pages (~100 sheets * 0.11mm + 0.6mm cover = 11.6mm)
    dims = PodDimensions(paper_thickness_mm=0.11, cover_board_mm=0.6)
    assert calculate_spine_width_mm(200, dims) == 11.6

    class DummyProvider:
        def __init__(self, name: str) -> None:
            self.name = name

        def submit_print_job(self, *args, **kwargs) -> str:
            return f"{self.name}-job-1"

    router = HybridPrintRouter(
        providers={
            "gelato": DummyProvider("gelato"),
            "lulu": DummyProvider("lulu"),
        },
        default_provider="lulu",
        country_overrides={"CH": "gelato"},
    )

    spec = ProductSpec(product_id="prod_1", book_id="manual", lang="de")
    ch_order = FulfillmentOrder(
        order_id="ORD-CH-1",
        customer_name="Heidi Muster",
        customer_email="heidi@example.ch",
        items=[(spec, 1)],
        shipping=ShippingAddress(
            name="Heidi Muster",
            street="Hauptstrasse 1",
            city="Unterägeri",
            postal_code="6314",
            country_code="CH",
        ),
    )
    de_order = FulfillmentOrder(
        order_id="ORD-DE-1",
        customer_name="Max Muster",
        customer_email="max@example.de",
        items=[(spec, 1)],
        shipping=ShippingAddress(
            name="Max Muster",
            street="Berliner Str. 10",
            city="Berlin",
            postal_code="10115",
            country_code="DE",
        ),
    )

    assert router.select_provider(ch_order).name == "gelato"
    assert router.select_provider(de_order).name == "lulu"

    # 2. SQLite idempotency ledger
    ledger = OrderLedger(tmp_path / "orders.db")
    assert ledger.get_existing_job("ORD-CH-1:1") is None
    ledger.record_job("ORD-CH-1:1", "gelato", "gel-999")
    assert ledger.get_existing_job("ORD-CH-1:1") == "gel-999"


def test_stripe_signature_and_signed_pod_file_download(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verifies Stripe HMAC-SHA256 validation and signed /pod-files/ PDF downloads."""
    pytest.importorskip("fastapi")
    import time
    from urllib.parse import parse_qs, urlparse

    from fastapi.testclient import TestClient

    from source.interfaces.pod_ports import sign_pod_file_url
    from source.interfaces.shops.stripe_adapter import StripeShopAdapter
    import source.interfaces.webhook_server as srv

    # 1. Stripe signature verification
    secret = "whsec_test_secret_123"
    adapter = StripeShopAdapter(webhook_secret=secret, api_key="sk_test_dummy")
    raw_body = b'{"type": "payment_intent.succeeded"}'
    ts = str(int(time.time()))
    sig = hmac.new(
        secret.encode("utf-8"), f"{ts}.".encode("utf-8") + raw_body, hashlib.sha256
    ).hexdigest()

    assert adapter.verify_signature(raw_body, {"Stripe-Signature": f"t={ts},v1={sig}"})
    assert not adapter.verify_signature(raw_body, {"Stripe-Signature": f"t={ts},v1=bad"})

    # 2. Signed /pod-files/ endpoint
    staging = tmp_path / "pod_staging"
    order_dir = staging / "ORD-77"
    order_dir.mkdir(parents=True)
    pdf_file = order_dir / "manual_de_pod.pdf"
    pdf_file.write_bytes(b"%PDF-1.4 dummy test content")

    monkeypatch.setattr(srv, "POD_STAGING_DIR", staging.resolve())
    signed_url = sign_pod_file_url("ORD-77/manual_de_pod.pdf", ttl_seconds=600)
    parsed = urlparse(signed_url)
    qs = parse_qs(parsed.query)

    client = TestClient(srv.app)
    ok_resp = client.get(
        parsed.path,
        params={"expires": qs["expires"][0], "sig": qs["sig"][0]},
    )
    assert ok_resp.status_code == 200
    assert ok_resp.content.startswith(b"%PDF-1.4")

    # Tampered signature must return 403
    bad_resp = client.get(
        parsed.path,
        params={"expires": qs["expires"][0], "sig": "tampered_sig"},
    )
    assert bad_resp.status_code == 403
