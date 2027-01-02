"""Unit & integration tests for ShopSession (catalog scan, purchases, watermark fulfillment)."""

from __future__ import annotations

from pathlib import Path
import pytest

from source.core.book.container import BookContainer
from source.core.book.living_book import LivingBook
from source.services.shop_session import ShopSession

def _pack_shop_book(tmp_path: Path, book_name: str = "alpen_handbuch") -> Path:
    book_src = tmp_path / book_name
    (book_src / "src_de").mkdir(parents=True)
    (book_src / "i18n" / "target_en").mkdir(parents=True)
    (book_src / "i18n" / "target_en" / "main_en.xlf").write_text(
        "<xliff version='1.2'></xliff>",
        encoding="utf-8",
    )

    (book_src / "config.yaml").write_text(
        'project:\n'
        '  source_lang: "de"\n'
        'title: "Alpen-Handbuch"\n'
        'subtitle: "Souveränes Publizieren"\n'
        'author: "Marc G."\n'
        'description: "Praktischer Leitfaden für Typst & Book-Flow."\n'
        "price_cents: 3900\n"
        'currency: "CHF"\n',
        encoding="utf-8",
    )
    (book_src / "src_de" / "main.typ").write_text(
        "= Alpen-Handbuch <sec_title>\n\nWillkommen im Shop. <p_welcome>\n",
        encoding="utf-8",
    )

    out_dir = tmp_path / "shop_books"
    out_dir.mkdir(parents=True, exist_ok=True)
    return BookContainer.pack_from_directory(book_src, out_dir / f"{book_name}.book")


def test_shop_catalog_scans_book_archives(tmp_path: Path) -> None:
    _pack_shop_book(tmp_path, "alpen_handbuch")

    session = ShopSession(
        books_dir=tmp_path / "shop_books",
        shop_db_path=tmp_path / "shop.sqlite3",
        deliverables_dir=tmp_path / "deliverables",
    )

    catalog = session.refresh_catalog()
    assert len(catalog) == 1
    item = catalog[0]
    assert item.book_id == "alpen_handbuch"
    assert item.title == "Alpen-Handbuch"
    assert item.subtitle == "Souveränes Publizieren"
    assert item.author == "Marc G."
    assert item.price_cents == 3900
    assert item.currency == "CHF"
    assert item.price_display == "CHF 39.00"
    assert item.available_langs == ["de", "en"]

def test_shop_record_purchase_and_customer_library_isolation(tmp_path: Path) -> None:
    _pack_shop_book(tmp_path, "alpen_handbuch")
    session = ShopSession(
        books_dir=tmp_path / "shop_books",
        shop_db_path=tmp_path / "shop.sqlite3",
        deliverables_dir=tmp_path / "deliverables",
    )

    # Kunde A kauft das Buch
    session.set_customer("anna@beispiel.ch", "Anna Beispiel")
    purchase = session.record_purchase("alpen_handbuch", lang="de", order_id="ORD-CHF-001")
    assert purchase.order_id == "ORD-CHF-001"
    assert purchase.book_title == "Alpen-Handbuch"
    assert len(session.state.library) == 1

    # Kunde B hat eine eigene, zunächst leere Bibliothek
    session.set_customer("lukas@beispiel.ch", "Lukas Tester")
    assert session.state.library == []

    # Zurück zu Kunde A -> Kauf ist weiterhin da
    session.set_customer("anna@beispiel.ch")
    assert len(session.state.library) == 1
    assert session.state.library[0].order_id == "ORD-CHF-001"

    # Nicht vorhandenes Buch wirft FileNotFoundError
    with pytest.raises(FileNotFoundError):
        session.record_purchase("unbekanntes_buch")

def test_shop_fulfill_download_produces_watermarked_pdf(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _pack_shop_book(tmp_path, "alpen_handbuch")
    session = ShopSession(
        books_dir=tmp_path / "shop_books",
        shop_db_path=tmp_path / "shop.sqlite3",
        deliverables_dir=tmp_path / "deliverables",
    )

    session.set_customer("clara@unteraegeri.ch", "Clara Leser")
    session.record_purchase("alpen_handbuch", lang="de", order_id="ORD-WM-42")

    captured: dict = {}

    def _fake_produce_deliverable(self, out_dir: Path, *, target_lang: str = "de", fmt: str = "pdf", watermark=None) -> Path:
        captured["target_lang"] = target_lang
        captured["fmt"] = fmt
        captured["watermark"] = watermark
        out_dir.mkdir(parents=True, exist_ok=True)
        pdf_path = out_dir / f"{self.book_id}_{target_lang}.pdf"
        pdf_path.write_bytes(b"%PDF-1.4\n% Watermarked test deliverable\n")
        return pdf_path

    monkeypatch.setattr(LivingBook, "produce_deliverable", _fake_produce_deliverable)

    artifact = session.fulfill_download("ORD-WM-42")
    assert artifact.is_file()
    assert artifact.name == "alpen_handbuch_de.pdf"
    assert captured["target_lang"] == "de"
    assert captured["fmt"] == "pdf"
    assert captured["watermark"] is not None
    assert captured["watermark"].buyer_name == "Clara Leser"
    assert captured["watermark"].order_id == "ORD-WM-42"
    assert len(captured["watermark"].fingerprint) == 16
