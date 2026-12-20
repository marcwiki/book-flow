"""FastAPI endpoints for the Author (Typst live preview) and Translator (CAT + RapidFuzz TM) Studio."""

from __future__ import annotations

from datetime import datetime, timezone
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import yaml
import json
import re

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from source.core.parser import extract_translatable_segments, parse_document
from source.core.publishing import TypstSubsetError
from source.core.segmentation import SegmentationRule
from source.core.paths import TYPST_LIB_DIR
from source.interfaces.api.auth import get_current_user, get_db_path
from source.services.db import sqlite_connection, sqlite_transaction
from source.services.tm_repository import (
    find_fuzzy_matches,
    init_tm_schema,
    sync_book_segments,
    upsert_tm_entry,
)
from source.services.user_repository import UserRecord, check_book_access, init_user_schema

router = APIRouter(prefix="/api/studio", tags=["studio"])

def _get_books_root() -> Path:
    return Path(os.environ.get("BOOKFLOW_BOOKS_DIR", "books")).resolve()

def _load_book_config(book_id: str) -> tuple[Path, dict]:
    base_dir = (_get_books_root() / book_id).resolve()
    cfg_path = base_dir / "config.yaml"
    if not cfg_path.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Buch '{book_id}' nicht gefunden.")
    return base_dir, yaml.safe_load(cfg_path.read_text(encoding="utf-8"))

def _safe_chapter_path(src_dir: Path, filename: str) -> Path:
    """Verhindert Path-Traversal (z. B. '../../secret') bei Dateizugriffen."""
    if not filename.endswith(".typ") or "/" in filename or "\\" in filename or ".." in filename:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Ungültiger Typst-Dateiname.")
    target = (src_dir / filename).resolve()
    if target.parent != src_dir.resolve():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Ungültiger Dateipfad.")
    return target

def _cleanup_dir(path: Path) -> None:
    shutil.rmtree(path, ignore_errors=True)

# --- Pydantic Schemas ---

class BookSummaryOut(BaseModel):
    book_id: str
    source_lang: str
    target_langs: list[str]
    files: list[str]
    roles: list[str]

class FileSaveRequest(BaseModel):
    content: str

class PreviewRequest(BaseModel):
    filename: str = "main.typ"
    draft_content: str | None = None

class SegmentItemOut(BaseModel):
    segment_key: str
    source_text: str
    target_text: str
    status: str  # 'untranslated', 'draft', 'approved'

class FuzzySearchRequest(BaseModel):
    query_text: str
    source_lang: str
    target_lang: str
    min_score: float = 65.0
    limit: int = 5

class SaveTranslationRequest(BaseModel):
    file_stem: str
    segment_key: str
    source_lang: str
    target_lang: str
    source_text: str
    target_text: str
    status: str = Field(default="approved", pattern="^(draft|approved)$")

# --- 1. Bücher & Übersicht ---

@router.get("/books", response_model=list[BookSummaryOut])
def list_studio_books(
    user: UserRecord = Depends(get_current_user),
    db_path: Path = Depends(get_db_path),
) -> list[BookSummaryOut]:
    """Listet alle Bücher auf, auf die der eingeloggte Autor, Übersetzer oder Verleger Zugriff hat."""
    init_user_schema(db_path)
    books_root = _get_books_root()
    if not books_root.is_dir():
        return []

    with sqlite_connection(db_path) as conn:
        perm_rows = conn.execute(
            "SELECT book_id, role FROM book_permissions WHERE user_id = ?",
            (user.id,),
        ).fetchall()

    perms_by_book: dict[str, list[str]] = {}
    for row in perm_rows:
        perms_by_book.setdefault(row["book_id"], []).append(row["role"])

    results: list[BookSummaryOut] = []
    for cfg_file in sorted(books_root.glob("*/config.yaml")):
        book_id = cfg_file.parent.name
        is_global_admin = user.system_role in ("publisher", "admin")
        book_roles = perms_by_book.get(book_id, [])

        if not is_global_admin and not book_roles:
            continue

        cfg = yaml.safe_load(cfg_file.read_text(encoding="utf-8")) or {}
        proj = cfg.get("project", {})
        src_dir = (cfg_file.parent / proj.get("source_dir", "src_de")).resolve()
        source_lang = proj.get("source_dir", "src_de").split("_")[-1]
        target_langs = [t["lang"] for t in cfg.get("targets", []) if t.get("lang") != source_lang]
        files = sorted(p.name for p in src_dir.glob("*.typ")) if src_dir.is_dir() else []

        effective_roles = [user.system_role] + book_roles if is_global_admin else book_roles
        results.append(
            BookSummaryOut(
                book_id=book_id,
                source_lang=source_lang,
                target_langs=target_langs,
                files=files,
                roles=list(dict.fromkeys(effective_roles)),
            )
        )

    return results

# --- 2. Autoren-Studio: Typst-Dateien & Live-PDF-Vorschau ---

@router.get("/books/{book_id}/files/{filename}")
def read_typst_file(
    book_id: str,
    filename: str,
    user: UserRecord = Depends(get_current_user),
    db_path: Path = Depends(get_db_path),
) -> dict[str, str]:
    if not check_book_access(db_path, user, book_id, ("author", "editor", "translator")):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Kein Lesezugriff auf dieses Buch.")

    base_dir, cfg = _load_book_config(book_id)
    src_dir = (base_dir / cfg["project"]["source_dir"]).resolve()
    file_path = _safe_chapter_path(src_dir, filename)
    if not file_path.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Datei '{filename}' nicht gefunden.")

    return {"book_id": book_id, "filename": filename, "content": file_path.read_text(encoding="utf-8")}

@router.put("/books/{book_id}/files/{filename}")
def save_typst_file(
    book_id: str,
    filename: str,
    body: FileSaveRequest,
    user: UserRecord = Depends(get_current_user),
    db_path: Path = Depends(get_db_path),
) -> dict:
    """
    Validiert den Typst-Code mit dem Book-Flow-Linter, speichert die Datei
    und synchronisiert die neuen/geänderten Segmente direkt mit dem SQLite-TM.
    """
    if not check_book_access(db_path, user, book_id, ("author", "editor")):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Nur Autoren/Lektoren dürfen Manuskripte ändern.")

    base_dir, cfg = _load_book_config(book_id)
    proj = cfg["project"]
    src_dir = (base_dir / proj["source_dir"]).resolve()
    source_lang = proj["source_dir"].split("_")[-1]
    file_path = _safe_chapter_path(src_dir, filename)

    # 1. Linter-Validierung vor dem Speichern
    try:
        blocks = parse_document(body.content, filename=filename)
    except TypstSubsetError as err:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(err))

    # 2. Datei schreiben
    file_path.write_text(body.content, encoding="utf-8")

    # 3. Segmente in SQLite aktualisieren
    init_tm_schema(db_path)
    raw_rules = cfg.get("segmentation", {}).get(source_lang, [])
    rules = [SegmentationRule.from_dict(r) for r in raw_rules] or None
    segments = extract_translatable_segments(blocks, rules)
    sync_book_segments(db_path, book_id, Path(filename).stem, source_lang, segments)

    return {"status": "saved", "filename": filename, "segment_count": len(segments)}

@router.post("/books/{book_id}/preview")
def compile_live_preview(
    book_id: str,
    body: PreviewRequest,
    background_tasks: BackgroundTasks,
    user: UserRecord = Depends(get_current_user),
    db_path: Path = Depends(get_db_path),
) -> FileResponse:
    """
    Compiles the current editor draft into a preview PDF for PDF.js in about 1 second.
    """
    if not check_book_access(db_path, user, book_id, ("author", "editor", "translator")):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Keine Berechtigung für Vorschau.")

    base_dir, cfg = _load_book_config(book_id)
    src_dir = (base_dir / cfg["project"]["source_dir"]).resolve()
    _safe_chapter_path(src_dir, body.filename)

    workspace_root = base_dir.parent.parent
    preview_base = workspace_root / ".preview_tmp"
    preview_base.mkdir(parents=True, exist_ok=True)
    tmp_dir = Path(tempfile.mkdtemp(prefix="prev_", dir=preview_base))
    background_tasks.add_task(_cleanup_dir, tmp_dir)

    work_src = tmp_dir / "src"
    shutil.copytree(src_dir, work_src)

    # Make the Typst Master library available in /lib (exactly as in the regular builder)
    if TYPST_LIB_DIR.is_dir():
        shutil.copytree(TYPST_LIB_DIR, tmp_dir / "lib")

    book_images_dir = base_dir / "images"
    if book_images_dir.is_dir():
        shutil.copytree(book_images_dir, tmp_dir / "images", dirs_exist_ok=True)

    if body.draft_content is not None:
        (work_src / body.filename).write_text(body.draft_content, encoding="utf-8")

    entry_typ = work_src / "main.typ" if (work_src / "main.typ").is_file() else (work_src / body.filename)
    out_pdf = tmp_dir / "preview.pdf"

    # 1. PDF kompilieren
    cmd = [
        "typst",
        "compile",
        "--root",
        str(tmp_dir),
        str(entry_typ),
        str(out_pdf),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0 or not out_pdf.is_file():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Typst-Kompilierungsfehler:\n{proc.stderr}",
        )

    # 2. Exakte Seiten- & Y-Positionen aller Überschriften UND Absätze via `typst query` ermitteln
    jump_map: list[dict[str, object]] = []
    query_cmd = [
        "typst",
        "query",
        "--root",
        str(tmp_dir),
        str(entry_typ),
        "selector(heading).or(selector(par))",
    ]
    q_proc = subprocess.run(query_cmd, capture_output=True, text=True)
    if q_proc.returncode == 0 and q_proc.stdout.strip():
        try:
            items = json.loads(q_proc.stdout)
            for item in items:
                loc = item.get("location", {})
                page = loc.get("page")
                y_raw = str(loc.get("y", "0pt")).replace("pt", "").strip()
                raw_json = json.dumps(item.get("body", {}), ensure_ascii=False)
                texts = re.findall(r'"text":\s*"([^"]+)"', raw_json)
                snippet = " ".join(texts).strip()
                if page and len(snippet) >= 4:
                    jump_map.append({
                        "text": snippet[:80],
                        "page": int(page),
                        "y": float(y_raw) if y_raw else 0.0,
                    })
        except Exception:
            pass

    return FileResponse(
        path=out_pdf,
        media_type="application/pdf",
        filename="preview.pdf",
        headers={
            "X-Jump-Map": json.dumps(jump_map, ensure_ascii=False),
            "Access-Control-Expose-Headers": "X-Jump-Map",
        },
    )


# --- 3. Übersetzer-Studio: Segment-Editor & RapidFuzz-TM ---

@router.get("/books/{book_id}/segments", response_model=list[SegmentItemOut])
def get_chapter_segments(
    book_id: str,
    file_stem: str = Query(...),
    target_lang: str = Query(...),
    user: UserRecord = Depends(get_current_user),
    db_path: Path = Depends(get_db_path),
) -> list[SegmentItemOut]:
    """
    Liefert alle Segmente eines Kapitels in exakter Dokumentreihenfolge (aus .typ-AST)
    inklusive bestehender Übersetzungen und 100%-TM-Vorschlägen.
    """
    if not check_book_access(
        db_path, user, book_id, ("originator", "translator", "editor", "author"), target_lang=target_lang
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Kein Zugriff auf diese Sprachversion.",
        )

    init_tm_schema(db_path)
    base_dir, cfg = _load_book_config(book_id)
    proj = cfg["project"]
    src_dir = (base_dir / proj["source_dir"]).resolve()
    source_lang = proj["source_dir"].split("_")[-1]
    typ_path = _safe_chapter_path(src_dir, f"{file_stem}.typ")

    if not typ_path.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Kapitel '{file_stem}.typ' nicht gefunden.",
        )

    blocks = parse_document(typ_path.read_text(encoding="utf-8"), filename=typ_path.name)
    raw_rules = cfg.get("segmentation", {}).get(source_lang, [])
    rules = [SegmentationRule.from_dict(r) for r in raw_rules] or None
    ordered_segments = extract_translatable_segments(blocks, rules)

    with sqlite_connection(db_path) as conn:
        bt_rows = conn.execute(
            """
            SELECT segment_key, target_text, status FROM book_translations
            WHERE book_id = ? AND file_stem = ? AND target_lang = ?
            """,
            (book_id, file_stem, target_lang),
        ).fetchall()
        book_map = {r["segment_key"]: (r["target_text"], r["status"]) for r in bt_rows}

        tm_rows = conn.execute(
            "SELECT source_text, target_text FROM tm_entries WHERE source_lang = ? AND target_lang = ?",
            (source_lang, target_lang),
        ).fetchall()
        tm_map = {r["source_text"]: r["target_text"] for r in tm_rows}

    output: list[SegmentItemOut] = []
    for seg_key, src_text in ordered_segments:
        if seg_key in book_map:
            tgt_text, seg_status = book_map[seg_key]
        elif src_text in tm_map:
            tgt_text, seg_status = tm_map[src_text], "draft"
        else:
            tgt_text, seg_status = "", "untranslated"

        output.append(
            SegmentItemOut(
                segment_key=seg_key,
                source_text=src_text,
                target_text=tgt_text,
                status=seg_status,
            )
        )

    return output


@router.post("/tm/matches")
def search_tm_matches(
    body: FuzzySearchRequest,
    user: UserRecord = Depends(get_current_user),
    db_path: Path = Depends(get_db_path),
) -> list[dict]:
    """Liefert RapidFuzz-Treffer aus dem globalen Translation Memory für den aktuellen Satz."""
    init_tm_schema(db_path)
    matches = find_fuzzy_matches(
        db_path=db_path,
        query_text=body.query_text,
        source_lang=body.source_lang,
        target_lang=body.target_lang,
        min_score=body.min_score,
        limit=body.limit,
    )
    return [
        {
            "source_text": m.source_text,
            "target_text": m.target_text,
            "score": m.score,
            "origin": m.origin,
        }
        for m in matches
    ]


@router.put("/books/{book_id}/translations")
def save_segment_translation(
    book_id: str,
    body: SaveTranslationRequest,
    user: UserRecord = Depends(get_current_user),
    db_path: Path = Depends(get_db_path),
) -> dict[str, str]:
    """Speichert eine Segment-Übersetzung in book_translations und im globalen TM."""
    if not check_book_access(
        db_path, user, book_id, ("translator", "editor"), target_lang=body.target_lang
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Keine Übersetzungsrechte für diese Sprache.",
        )

    init_tm_schema(db_path)
    now = datetime.now(timezone.utc).isoformat()

    with sqlite_transaction(db_path) as conn:
        conn.execute("PRAGMA foreign_keys=ON;")
        conn.execute(
            """
            INSERT INTO book_segments (book_id, file_stem, segment_key, source_lang, source_text, updated_at)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(book_id, file_stem, segment_key) DO UPDATE SET
                source_text = excluded.source_text
            """,
            (book_id, body.file_stem, body.segment_key, body.source_lang, body.source_text, now),
        )
        conn.execute(
            """
            INSERT INTO book_translations (book_id, file_stem, segment_key, target_lang, target_text, status, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(book_id, file_stem, segment_key, target_lang) DO UPDATE SET
                target_text = excluded.target_text,
                status = excluded.status,
                updated_at = excluded.updated_at
            """,
            (
                book_id,
                body.file_stem,
                body.segment_key,
                body.target_lang,
                body.target_text.strip(),
                body.status,
                now,
            ),
        )
        if body.target_text.strip():
            upsert_tm_entry(
                conn,
                source_lang=body.source_lang,
                target_lang=body.target_lang,
                source_text=body.source_text,
                target_text=body.target_text,
                origin=f"studio:{user.email}",
            )

    return {"status": "saved", "segment_key": body.segment_key}
