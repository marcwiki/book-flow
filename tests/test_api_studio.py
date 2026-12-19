"""End-to-end API integration tests for Auth, Library, and Author/Translator Studio."""

from __future__ import annotations

from pathlib import Path
import shutil

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest

from source.interfaces.api.auth import router as auth_router
from source.interfaces.api.library_routes import router as library_router
from source.interfaces.api.studio_routes import router as studio_router
from source.services.user_repository import (
    add_library_item,
    get_user_by_email,
    grant_book_permission,
    init_user_schema,
)


@pytest.fixture()
def api_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict:
    """Richtet eine isolierte Test-App mit eigener SQLite-DB und Dummy-Buch ein."""
    db_path = tmp_path / "data" / "test_bookflow.db"
    books_dir = tmp_path / "books"
    book_dir = books_dir / "demo"
    src_dir = book_dir / "src_de"
    src_dir.mkdir(parents=True)

    (book_dir / "config.yaml").write_text(
        """
project:
  book_prefix: "dem"
  source_dir: "src_de"

targets:
  - lang: "de"
    outputs: {}
  - lang: "en"
    outputs: {}
  - lang: "ru"
    outputs: {}
""",
        encoding="utf-8",
    )

    (src_dir / "main.typ").write_text(
        '#include "kap01.typ"\n',
        encoding="utf-8",
    )
    (src_dir / "kap01.typ").write_text(
        "= Einführung\n\nDies ist der erste Satz. Und hier folgt der zweite Satz.\n",
        encoding="utf-8",
    )

    monkeypatch.setenv("BOOKFLOW_DB_PATH", str(db_path))
    monkeypatch.setenv("BOOKFLOW_BOOKS_DIR", str(books_dir))
    monkeypatch.setenv("BOOKFLOW_SECRET_KEY", "test-secret-key-for-pytest-only")

    app = FastAPI()
    app.include_router(auth_router)
    app.include_router(library_router)
    app.include_router(studio_router)

    return {
        "client": TestClient(app),
        "db_path": db_path,
        "src_dir": src_dir,
    }


def test_guest_purchase_claims_library_on_register(api_env: dict) -> None:
    client: TestClient = api_env["client"]
    db_path: Path = api_env["db_path"]

    # 1. Gast-Kauf verbuchen (wie beim Stripe-Webhook vor Registrierung)
    init_user_schema(db_path)
    add_library_item(
        db_path=db_path,
        buyer_email="Leser@Example.ch",
        buyer_name="Anna Muster",
        book_id="demo",
        edition_key="de_digital_bundle",
        target_lang="de",
        order_ref="cs_test_12345",
    )

    # 2. Leser registriert sich nachträglich mit derselben E-Mail
    reg = client.post(
        "/api/auth/register",
        json={"email": "leser@example.ch", "password": "SuperSecretPassword123"},
    )
    assert reg.status_code == 200
    token = reg.json()["access_token"]

    # 3. Bücherregal muss das zuvor gekaufte Buch enthalten
    lib = client.get("/api/library", headers={"Authorization": f"Bearer {token}"})
    assert lib.status_code == 200
    items = lib.json()
    assert len(items) == 1
    assert items[0]["book_id"] == "demo"
    assert items[0]["order_ref"] == "cs_test_12345"
    assert set(items[0]["available_formats"]) == {"pdf", "epub", "html", "obsidian"}


def test_translator_workflow_permissions_and_rapidfuzz_tm(api_env: dict) -> None:
    client: TestClient = api_env["client"]
    db_path: Path = api_env["db_path"]

    # Übersetzer registrieren & nur für 'demo' + Englisch ('en') freischalten
    reg = client.post(
        "/api/auth/register",
        json={"email": "translator@example.ch", "password": "Password12345"},
    )
    assert reg.status_code == 200
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
    user = get_user_by_email(db_path, "translator@example.ch")
    assert user is not None
    grant_book_permission(db_path, user.id, "demo", role="translator", allowed_langs="en")

    # 1. Zugriff auf Englisch ('en') erlaubt -> liefert 3 Segmente in exakter Reihenfolge
    segs_en = client.get(
        "/api/studio/books/demo/segments",
        params={"file_stem": "kap01", "target_lang": "en"},
        headers=headers,
    )
    assert segs_en.status_code == 200
    data = segs_en.json()
    assert [s["source_text"] for s in data] == [
        "Einführung",
        "Dies ist der erste Satz.",
        "Und hier folgt der zweite Satz.",
    ]

    # 2. Zugriff auf Russisch ('ru') verweigert -> HTTP 403
    segs_ru = client.get(
        "/api/studio/books/demo/segments",
        params={"file_stem": "kap01", "target_lang": "ru"},
        headers=headers,
    )
    assert segs_ru.status_code == 403

    # 3. Übersetzer darf keine Autoren-Manuskripte überschreiben -> HTTP 403
    write_attempt = client.put(
        "/api/studio/books/demo/files/kap01.typ",
        json={"content": "= Manipuliert\n"},
        headers=headers,
    )
    assert write_attempt.status_code == 403

    # 4. Übersetzung speichern & im RapidFuzz-TM wiederfinden
    first_seg = data[1]
    save_res = client.put(
        "/api/studio/books/demo/translations",
        json={
            "file_stem": "kap01",
            "segment_key": first_seg["segment_key"],
            "source_lang": "de",
            "target_lang": "en",
            "source_text": first_seg["source_text"],
            "target_text": "This is the first sentence.",
            "status": "approved",
        },
        headers=headers,
    )
    assert save_res.status_code == 200

    # Ähnlichen Satz im TM suchen (Fuzzy-Match)
    tm_res = client.post(
        "/api/studio/tm/matches",
        json={
            "query_text": "Dies ist der allererste Satz.",
            "source_lang": "de",
            "target_lang": "en",
            "min_score": 60.0,
        },
        headers=headers,
    )
    assert tm_res.status_code == 200
    matches = tm_res.json()
    assert len(matches) >= 1
    assert matches[0]["target_text"] == "This is the first sentence."
    assert matches[0]["score"] > 75.0


def test_author_linter_and_live_preview(api_env: dict) -> None:
    client: TestClient = api_env["client"]
    db_path: Path = api_env["db_path"]

    reg = client.post(
        "/api/auth/register",
        json={"email": "author@example.ch", "password": "AuthorPassword123"},
    )
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
    user = get_user_by_email(db_path, "author@example.ch")
    assert user is not None
    grant_book_permission(db_path, user.id, "demo", role="author")

    # 1. Kaputtes Typst (unbalancierte Klammer) wird vom Linter mit 422 abgewiesen
    bad_save = client.put(
        "/api/studio/books/demo/files/kap01.typ",
        json={"content": "#box[Unclosed bracket\n"},
        headers=headers,
    )
    assert bad_save.status_code == 422

    # 2. Gültiges Typst wird gespeichert & Segmente synchronisiert
    good_save = client.put(
        "/api/studio/books/demo/files/kap01.typ",
        json={"content": "= Neues Kapitel\n\nEin sauberer neuer Absatz.\n"},
        headers=headers,
    )
    assert good_save.status_code == 200
    assert good_save.json()["segment_count"] == 2

    # 3. Live-PDF-Vorschau (wenn typst CLI installiert ist)
    if shutil.which("typst"):
        prev = client.post(
            "/api/studio/books/demo/preview",
            json={"filename": "kap01.typ", "draft_content": "= Live Entwurf\n\nVorschau-Text.\n"},
            headers=headers,
        )
        assert prev.status_code == 200
        assert prev.headers["content-type"] == "application/pdf"
        assert prev.content.startswith(b"%PDF-")
