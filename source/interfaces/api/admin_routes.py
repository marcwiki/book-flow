"""Publisher & Admin API for user permissions and Print-on-Demand fulfillment monitoring."""

from __future__ import annotations

from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field

from source.core.config import Settings, get_settings
from source.interfaces.api.auth import get_current_user, get_db_path, hash_password
from source.services.db import sqlite_connection, sqlite_transaction
from source.services.job_queue import SqliteJobQueue
from source.services.user_repository import (
    UserRecord,
    create_or_get_user,
    grant_book_permission,
    init_user_schema,
)

router = APIRouter(prefix="/api/admin", tags=["admin"])

def require_publisher(user: UserRecord = Depends(get_current_user)) -> UserRecord:
    if user.system_role not in ("publisher", "admin"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Nur Verleger oder Administratoren haben Zugriff auf diesen Bereich.",
        )
    return user

class PermissionOut(BaseModel):
    book_id: str
    role: str
    allowed_langs: str

class UserWithPermsOut(BaseModel):
    id: str
    email: str
    display_name: str
    system_role: str
    created_at: str
    permissions: list[PermissionOut]

class GrantPermissionRequest(BaseModel):
    email: str = Field(..., min_length=4, max_length=255)
    display_name: str = Field(default="", max_length=120)
    book_id: str = Field(..., min_length=1, max_length=100)
    role: str = Field(..., pattern="^(author|editor|translator)$")
    allowed_langs: str = Field(default="*", max_length=100)

class RevokePermissionRequest(BaseModel):
    user_id: str
    book_id: str
    role: str

class OutboxJobOut(BaseModel):
    id: int
    job_type: str
    idempotency_key: str
    status: str
    attempts: int
    max_attempts: int
    last_error: str | None
    created_at: str
    updated_at: str

@router.get("/users", response_model=list[UserWithPermsOut])
def list_users_and_permissions(
    _admin: UserRecord = Depends(require_publisher),
    db_path: Path = Depends(get_db_path),
) -> list[UserWithPermsOut]:
    """Lists all users and their assigned book roles."""
    init_user_schema(db_path)
    with sqlite_connection(db_path) as conn:
        user_rows = conn.execute(
            "SELECT id, email, display_name, system_role, created_at FROM users ORDER BY created_at DESC"
        ).fetchall()
        perm_rows = conn.execute(
            "SELECT user_id, book_id, role, allowed_langs FROM book_permissions ORDER BY book_id, role"
        ).fetchall()

    perms_by_user: dict[str, list[PermissionOut]] = {}
    for p in perm_rows:
        perms_by_user.setdefault(p["user_id"], []).append(
            PermissionOut(
                book_id=p["book_id"],
                role=p["role"],
                allowed_langs=p["allowed_langs"],
            )
        )

    return [
        UserWithPermsOut(
            id=u["id"],
            email=u["email"],
            display_name=u["display_name"],
            system_role=u["system_role"],
            created_at=u["created_at"],
            permissions=perms_by_user.get(u["id"], []),
        )
        for u in user_rows
    ]

@router.post("/permissions")
def assign_book_permission(
    body: GrantPermissionRequest,
    _admin: UserRecord = Depends(require_publisher),
    db_path: Path = Depends(get_db_path),
) -> dict[str, str]:
    """Grants a book role (author, editor, translator) to a user (creating the user if needed)."""
    init_user_schema(db_path)
    name = body.display_name.strip() or body.email.split("@")[0].capitalize()
    user = create_or_get_user(db_path, email=body.email, display_name=name, system_role="reader")
    grant_book_permission(
        db_path=db_path,
        user_id=user.id,
        book_id=body.book_id.strip(),
        role=body.role,
        allowed_langs=body.allowed_langs.strip() or "*",
    )
    return {"status": "granted", "user_id": user.id, "book_id": body.book_id}

@router.post("/permissions/revoke")
def revoke_book_permission(
    body: RevokePermissionRequest,
    _admin: UserRecord = Depends(require_publisher),
    db_path: Path = Depends(get_db_path),
) -> dict[str, str]:
    """Removes a specific book permission from a user."""
    init_user_schema(db_path)
    with sqlite_transaction(db_path) as conn:
        conn.execute(
            "DELETE FROM book_permissions WHERE user_id = ? AND book_id = ? AND role = ?",
            (body.user_id, body.book_id, body.role),
        )
    return {"status": "revoked"}

@router.get("/jobs", response_model=list[OutboxJobOut])
def list_fulfillment_jobs(
    limit: int = Query(default=50, ge=1, le=200),
    _admin: UserRecord = Depends(require_publisher),
    settings: Settings = Depends(get_settings),
) -> list[OutboxJobOut]:
    """Lists recent digital delivery & Print-on-Demand jobs from workspace/orders.db."""
    orders_db = settings.workspace_root / "workspace" / "orders.db"
    if not orders_db.is_file():
        return []

    queue = SqliteJobQueue(orders_db)
    jobs = queue.list_jobs(limit=limit)
    return [
        OutboxJobOut(
            id=int(j["id"]),
            job_type=str(j["job_type"]),
            idempotency_key=str(j.get("dedupe_key") or j.get("idempotency_key") or ""),
            status=str(j["status"]),
            attempts=int(j.get("attempts", 0)),
            max_attempts=int(j.get("max_attempts", 5)),
            last_error=j.get("last_error"),
            created_at=str(j.get("created_at") or j.get("updated_at") or ""),
            updated_at=str(j.get("updated_at") or ""),
        )
        for j in jobs
    ]

@router.post("/jobs/{job_id}/retry")
def retry_fulfillment_job(
    job_id: int,
    _admin: UserRecord = Depends(require_publisher),
    settings: Settings = Depends(get_settings),
) -> dict[str, object]:
    """Re-queues a failed or dead-letter PoD/digital fulfillment job."""
    orders_db = settings.workspace_root / "workspace" / "orders.db"
    if not orders_db.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Keine Auftragsdatenbank vorhanden.")

    queue = SqliteJobQueue(orders_db)
    ok = queue.retry_job(job_id)
    if not ok:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Job #{job_id} konnte nicht neu gestartet werden (existiert nicht oder läuft bereits).",
        )
    return {"status": "requeued", "job_id": job_id}
