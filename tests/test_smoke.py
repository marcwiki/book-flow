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
from source.core.publishing import (
    CallBlock,
    HeadingBlock,
    ParagraphBlock,
    TypstSubsetError,
    WatermarkInfo,
)
from source.core.fulfillment import DeliveryOrder
from source.core.parser import parse_document, parse_folder, extract_translatable_segments, resolve_block_translations
from source.core.runner import run_pipeline
from source.services.db import sqlite_transaction, sqlite_connection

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


def test_nested_footnote_and_inline_call_translation_roundtrip() -> None:
    from source.core.parser import (
        extract_translatable_segments,
        parse_document,
        resolve_block_translations,
    )

    sample = (
        "Typst unterstützt Fussnoten#footnote[Diese werden automatisch nummeriert.]. "
        "Auch Zitate#quote[Wissen ist Macht.] sind direkt im Absatz möglich.\n"
    )
    blocks = parse_document(sample, filename="nested.typ")
    segments = extract_translatable_segments(blocks)

    # Erwartet 2 äussere Sätze + 2 verschachtelte Sub-Segmente (~footnote0 und ~quote0)
    seg_dict = dict(segments)
    assert len(segments) == 4

    base_label = blocks[0].label
    assert seg_dict[f"{base_label}:0"] == "Typst unterstützt Fussnoten#footnote[{0}]."
    assert seg_dict[f"{base_label}:1"] == "Auch Zitate#quote[{1}] sind direkt im Absatz möglich."
    assert seg_dict[f"{base_label}~footnote0"] == "Diese werden automatisch nummeriert."
    assert seg_dict[f"{base_label}~quote1"] == "Wissen ist Macht."

    # Übersetzungen für alle 4 Teilsegmente simulieren
    db_translations = {
        f"{base_label}:0": "Typst supports footnotes#footnote[{0}].",
        f"{base_label}:1": "Quotes#quote[{1}] are also possible directly inside a paragraph.",
        f"{base_label}~footnote0": "These are numbered automatically.",
        f"{base_label}~quote1": "Knowledge is power.",
    }


    resolved = resolve_block_translations(blocks, db_translations)
    assert resolved[base_label] == (
        "Typst supports footnotes#footnote[These are numbered automatically.]. "
        "Quotes#quote[Knowledge is power.] are also possible directly inside a paragraph."
    )



def test_parser_generates_deterministic_auto_labels() -> None:
    sample = """
    = Chapter One Without Label

    A paragraph without a trailing label.

    A paragraph without a trailing label.
    """
    blocks = parse_document(sample, filename="auto.typ")
    labeled = [
        b for b in blocks if isinstance(b, (HeadingBlock, ParagraphBlock, CallBlock))
    ]
    assert len(labeled) == 3
    assert labeled[0].label.startswith("blk_")
    assert labeled[1].label.startswith("blk_")
    assert labeled[2].label == f"{labeled[1].label}#1"



def test_parser_rejects_duplicate_labels_across_files(tmp_path: Path) -> None:
    (tmp_path / "a.typ").write_text("= Title A <dup:id>\n", encoding="utf-8")
    (tmp_path / "b.typ").write_text("= Title B <dup:id>\n", encoding="utf-8")

    with pytest.raises(TypstSubsetError, match="Duplicate explicit label <dup:id>"):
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
    from source.core.publishing import RenderContext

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
def test_webhook_signature_verification(tmp_path: Path) -> None:
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient
    from source.core.config import Settings, get_settings
    import source.interfaces.webhook_server as srv

    test_settings = Settings(
        _env_file=None,
        bookflow_workspace=tmp_path,
        shop_webhook_secret="unit_test_secret",
    )
    srv.app.dependency_overrides[get_settings] = lambda: test_settings

    try:
        client = TestClient(srv.app)
        payload = {
            "order_id": "ORD-900",
            "customer_name": "Test Buyer",
            "customer_email": "buyer@example.com",
            "book_id": "manual",
            "target_language": "de",
        }
        raw_body = json.dumps(payload).encode("utf-8")

        bad_resp = client.post(
            "/webhooks/shop-order",
            content=raw_body,
            headers={"X-Shop-Signature": "invalid_signature"},
        )
        assert bad_resp.status_code == 401

        valid_sig = hmac.new(b"unit_test_secret", raw_body, hashlib.sha256).hexdigest()
        ok_resp = client.post(
            "/webhooks/shop-order",
            content=raw_body,
            headers={"X-Shop-Signature": valid_sig},
        )
        assert ok_resp.status_code == 202
        assert ok_resp.json()["status"] == "accepted"
        assert "job_id" in ok_resp.json()
    finally:
        srv.app.dependency_overrides.clear()

# ==============================================================================
# 5. HYBRID POD (GELATO / LULU), STRIPE & SIGNED PDF DELIVERY TESTS
# ==============================================================================
def test_stripe_signature_and_signed_pod_file_download(tmp_path: Path) -> None:
    """Verifies Stripe HMAC-SHA256 validation and signed /pod-files/ PDF downloads."""
    pytest.importorskip("fastapi")
    import time
    from urllib.parse import parse_qs, urlparse

    from fastapi.testclient import TestClient

    from source.core.config import Settings, get_settings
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

    # 2. Signed /pod-files/ endpoint (using isolated workspace settings)
    test_settings = Settings(
        _env_file=None,
        bookflow_workspace=tmp_path,
        pod_file_secret="pod_test_secret_123",
    )
    order_dir = test_settings.pod_staging_dir / "ORD-77"
    order_dir.mkdir(parents=True)
    pdf_file = order_dir / "manual_de_pod.pdf"
    pdf_file.write_bytes(b"%PDF-1.4 dummy test content")

    srv.app.dependency_overrides[get_settings] = lambda: test_settings
    try:
        signed_url = sign_pod_file_url(
            "ORD-77/manual_de_pod.pdf", ttl_seconds=600, settings=test_settings
        )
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
    finally:
        srv.app.dependency_overrides.clear()

# ==============================================================================
# 6. SQLITE OUTBOX QUEUE (DEDUPLICATION, CRASH RECOVERY & RETRIES)
# ==============================================================================
def test_sqlite_job_queue_deduplication_and_completion(tmp_path: Path) -> None:
    """Ensures duplicate webhook deliveries return the same job ID and complete cleanly."""
    from source.core.config import Settings
    from source.core.fulfillment import DeliveryOrder
    from source.services.fulfillment_service import (
        FulfillmentService,
        deserialize_delivery_order,
    )
    from source.services.job_queue import SqliteJobQueue

    test_settings = Settings(_env_file=None, bookflow_workspace=tmp_path)
    service = FulfillmentService(settings=test_settings)
    queue = SqliteJobQueue(tmp_path / "orders.db")
    order = DeliveryOrder(
        order_id="ORD-Q-001",
        customer_name="Anna Leser",
        customer_email="anna@example.ch",
        book_id="manual",
        target_language="de",
    )

    # Enqueue twice -> must deduplicate to the exact same job ID
    job_id_1 = service.enqueue_digital(queue, order)
    job_id_2 = service.enqueue_digital(queue, order)
    assert job_id_1 == job_id_2

    processed_orders: list[str] = []

    def handle_digital(raw: str) -> None:
        item = deserialize_delivery_order(raw)
        processed_orders.append(item.order_id)

    queue.register_handler("digital", handle_digital)

    assert queue.process_one() is True
    assert processed_orders == ["ORD-Q-001"]
    # Queue is now empty
    assert queue.process_one() is False


def test_sqlite_job_queue_crash_recovery(tmp_path: Path) -> None:
    """Ensures active leases are respected across instances and expired leases are reclaimed."""
    from source.core.config import Settings
    from source.core.fulfillment import DeliveryOrder
    from source.services.db import sqlite_transaction
    from source.services.fulfillment_service import FulfillmentService
    from source.services.job_queue import SqliteJobQueue

    test_settings = Settings(_env_file=None, bookflow_workspace=tmp_path)
    service = FulfillmentService(settings=test_settings)
    db_path = tmp_path / "orders.db"
    queue = SqliteJobQueue(db_path, lease_seconds=300)
    order = DeliveryOrder(
        order_id="ORD-CRASH-1",
        customer_name="Peter Beispiel",
        customer_email="peter@example.ch",
        book_id="manual",
        target_language="en",
    )
    job_id = service.enqueue_digital(queue, order)

    # Simulate worker claiming the job
    claimed = queue.claim_next_job()
    assert claimed is not None
    assert queue.claim_next_job() is None

    # Simulate second instance starting while lease is still active -> must NOT steal the job
    restarted_queue = SqliteJobQueue(db_path, lease_seconds=300)
    assert restarted_queue.claim_next_job() is None

    # Simulate worker crash by expiring the lease in the past -> restarted worker reclaims it
    with sqlite_transaction(db_path) as conn:
        conn.execute(
            "UPDATE fulfillment_jobs SET locked_until = '2000-01-01T00:00:00+00:00' WHERE id = ?",
            (job_id,),
        )

    reclaimed = restarted_queue.claim_next_job()
    assert reclaimed is not None
    assert reclaimed.id == job_id
    assert reclaimed.attempts == 2


def test_sqlite_job_queue_retry_backoff_and_max_attempts(tmp_path: Path) -> None:
    """Ensures transient errors schedule a delayed retry and permanent failures stop at max_attempts."""
    from source.core.config import Settings
    from source.core.fulfillment import FulfillmentOrder, ProductSpec
    from source.services.db import sqlite_connection, sqlite_transaction
    from source.services.fulfillment_service import (
        FulfillmentService,
        deserialize_fulfillment_order,
    )
    from source.services.job_queue import SqliteJobQueue

    test_settings = Settings(_env_file=None, bookflow_workspace=tmp_path)
    service = FulfillmentService(settings=test_settings)
    queue = SqliteJobQueue(tmp_path / "orders.db")
    spec = ProductSpec(product_id="prod_1", book_id="manual", lang="de")
    order = FulfillmentOrder(
        order_id="ORD-FAIL-1",
        customer_name="Max Test",
        customer_email="max@example.de",
        items=[(spec, 1)],
    )
    job_id = service.enqueue_fulfillment(queue, order, max_attempts=2)

    def failing_handler(raw: str) -> None:
        deserialize_fulfillment_order(raw)
        raise RuntimeError("Upstream PoD API timeout")

    queue.register_handler("fulfillment", failing_handler)

    # 1st attempt fails -> rescheduled into the future (not immediately due)
    assert queue.process_one() is True
    assert queue.claim_next_job() is None

    # Force next_run_at back into the past to simulate backoff elapsed
    with sqlite_transaction(queue.db_path) as conn:
        conn.execute(
            "UPDATE fulfillment_jobs SET next_run_at = '2000-01-01T00:00:00+00:00' WHERE id = ?",
            (job_id,),
        )

    # 2nd (final) attempt fails -> permanently marked as 'failed'
    assert queue.process_one() is True
    with sqlite_connection(queue.db_path) as conn:
        row = conn.execute(
            "SELECT status, attempts, last_error FROM fulfillment_jobs WHERE id = ?",
            (job_id,),
        ).fetchone()
    assert row is not None
    assert row[0] == "failed"
    assert row[1] == 2
    assert "Upstream PoD API timeout" in row[2]


def test_sqlite_job_queue_inspection_and_cli_retry(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Verifies listing failed jobs and retrying them via SqliteJobQueue and cli_queue."""
    from source.core.config import Settings
    from source.core.fulfillment import DeliveryOrder
    from source.interfaces import cli_queue
    from source.services.fulfillment_service import (
        FulfillmentService,
        deserialize_delivery_order,
    )
    from source.services.job_queue import SqliteJobQueue

    test_settings = Settings(_env_file=None, bookflow_workspace=tmp_path)
    service = FulfillmentService(settings=test_settings)

    queue = SqliteJobQueue(tmp_path / "workspace" / "orders.db")
    order = DeliveryOrder(
        order_id="ORD-CLI-1",
        customer_name="Clara Leser",
        customer_email="clara@example.ch",
        book_id="manual",
        target_language="de",
    )
    job_id = service.enqueue_digital(queue, order, max_attempts=1)

    def failing_handler(raw: str) -> None:
        deserialize_delivery_order(raw)
        raise RuntimeError("Temporary SMTP outage")

    queue.register_handler("digital", failing_handler)

    # Job fails permanently after 1 attempt
    assert queue.process_one() is True
    failed_jobs = queue.list_jobs(status="failed")
    assert len(failed_jobs) == 1
    assert failed_jobs[0]["id"] == job_id
    assert "Temporary SMTP outage" in str(failed_jobs[0]["last_error"])

    # 1. CLI list --status failed shows the job
    assert cli_queue.main(["list", "--status", "failed"], settings=test_settings) == 0
    out_list = capsys.readouterr().out
    assert f"#{job_id} [FAILED]" in out_list
    assert "Temporary SMTP outage" in out_list

    # 2. CLI retry <job_id> resets status to 'pending' and clears error
    assert cli_queue.main(["retry", str(job_id)], settings=test_settings) == 0
    out_retry = capsys.readouterr().out
    assert f"Job #{job_id} reset to 'pending'" in out_retry

    # 3. Worker can now pick up and complete the retried job
    completed: list[str] = []

    def working_handler(raw: str) -> None:
        item = deserialize_delivery_order(raw)
        completed.append(item.order_id)

    queue.register_handler("digital", working_handler)

    assert queue.process_one() is True
    assert completed == ["ORD-CLI-1"]
    assert queue.list_jobs(status="failed") == []

def test_webhook_server_lifespan_starts_and_stops_worker(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verifies that FastAPI lifespan initializes the queue, registers handlers, and cleanly stops the worker."""
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from source.core.config import Settings, get_settings
    import source.interfaces.webhook_server as srv

    test_settings = Settings(_env_file=None, bookflow_workspace=tmp_path)
    monkeypatch.setattr(srv, "get_settings", lambda: test_settings)
    srv.app.dependency_overrides[get_settings] = lambda: test_settings

    try:
        with TestClient(srv.app) as client:
            resp = client.get("/health")
            assert resp.status_code == 200
            assert resp.json() == {"status": "ok"}
            assert (tmp_path / "workspace" / "orders.db").is_file()
    finally:
        srv.app.dependency_overrides.clear()
