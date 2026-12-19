"""Zero-dependency scrypt password hashing, HMAC-SHA256 JWT tokens, and FastAPI auth routes."""

from __future__ import annotations

import base64
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import json
import os
from pathlib import Path
import secrets

from fastapi import APIRouter, Cookie, Depends, Header, HTTPException, Response, status
from pydantic import BaseModel, Field

from source.services.user_repository import (
    UserRecord,
    check_book_access,
    create_or_get_user,
    get_user_by_email,
    get_user_by_id,
    init_user_schema,
)

# --- Konfiguration (in Produktion zwingend über Umgebungsvariable BOOKFLOW_SECRET_KEY setzen!) ---
_SECRET_KEY = os.environ.get("BOOKFLOW_SECRET_KEY", "dev-insecure-change-me-in-production").encode("utf-8")
_TOKEN_TTL_HOURS = int(os.environ.get("BOOKFLOW_TOKEN_TTL_HOURS", "168"))  # Standard: 7 Tage
_COOKIE_NAME = "bookflow_session"


# --- Passwort-Hashing (Python stdlib scrypt) ---

def hash_password(password: str) -> str:
    """Hasht ein Passwort sicher mit scrypt und zufälligem Salt."""
    salt = secrets.token_bytes(16)
    dk = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=16384, r=8, p=1, dklen=32)
    return f"scrypt${base64.b64encode(salt).decode()}${base64.b64encode(dk).decode()}"


def verify_password(password: str, stored_hash: str | None) -> bool:
    """Prüft ein Passwort in konstanter Zeit gegen den gespeicherten scrypt-Hash."""
    if not stored_hash or not stored_hash.startswith("scrypt$"):
        return False
    try:
        _, salt_b64, dk_b64 = stored_hash.split("$", 2)
        salt = base64.b64decode(salt_b64)
        expected_dk = base64.b64decode(dk_b64)
        actual_dk = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=16384, r=8, p=1, dklen=len(expected_dk))
        return hmac.compare_digest(actual_dk, expected_dk)
    except Exception:
        return False


# --- Kompaktes HS256 JWT (Python stdlib hmac + json) ---

def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + padding)


def create_access_token(user: UserRecord) -> str:
    """Erstellt ein signiertes HS256-JWT für Browser-Cookies und Tauri-Clients."""
    now = datetime.now(timezone.utc)
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "sub": user.id,
        "email": user.email,
        "role": user.system_role,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(hours=_TOKEN_TTL_HOURS)).timestamp()),
    }
    signing_input = (
        f"{_b64url_encode(json.dumps(header, separators=(',', ':')).encode())}."
        f"{_b64url_encode(json.dumps(payload, separators=(',', ':')).encode())}"
    )
    signature = hmac.new(_SECRET_KEY, signing_input.encode("ascii"), hashlib.sha256).digest()
    return f"{signing_input}.{_b64url_encode(signature)}"


def decode_access_token(token: str) -> dict | None:
    """Validiert Signatur und Ablaufzeit eines HS256-JWT."""
    try:
        parts = token.split(".")
        if len(parts) != 3:
            return None
        signing_input = f"{parts[0]}.{parts[1]}"
        expected_sig = hmac.new(_SECRET_KEY, signing_input.encode("ascii"), hashlib.sha256).digest()
        actual_sig = _b64url_decode(parts[2])
        if not hmac.compare_digest(expected_sig, actual_sig):
            return None

        payload = json.loads(_b64url_decode(parts[1]))
        if int(payload.get("exp", 0)) < int(datetime.now(timezone.utc).timestamp()):
            return None
        return payload
    except Exception:
        return None


# --- FastAPI Dependencies & Router ---

def get_db_path() -> Path:
    """LProvides the path to the central bookflow.db (regardless of the current working directory)."""
    raw = os.environ.get("BOOKFLOW_DB_PATH")
    if raw:
        return Path(raw).resolve()
    from source.core.config import get_settings
    return (get_settings().workspace_root / "data" / "bookflow.db").resolve()



def get_current_user(
    db_path: Path = Depends(get_db_path),
    authorization: str | None = Header(default=None),
    bookflow_session: str | None = Cookie(default=None, alias=_COOKIE_NAME),
) -> UserRecord:
    """
    Retrieves the logged-in user either from the Bearer header (Tauri / API)
    or from the HttpOnly session cookie (web browser / HTMX / SvelteKit).
    """
    token: str | None = None
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()
    elif bookflow_session:
        token = bookflow_session

    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Nicht angemeldet.")

    payload = decode_access_token(token)
    if not payload or "sub" not in payload:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Sitzung ungültig oder abgelaufen.")

    user = get_user_by_id(db_path, payload["sub"])
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Benutzerkonto deaktiviert.")

    return user


def require_system_role(*allowed_roles: str):
    """Dependency-Factory für globale Rollen wie 'publisher' oder 'admin'."""
    def _checker(user: UserRecord = Depends(get_current_user)) -> UserRecord:
        if user.system_role not in allowed_roles:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Keine Berechtigung.")
        return user
    return _checker


def require_book_role(*required_roles: str):
    """Dependency-Factory für buchspezifische Rollen ('author', 'translator', 'editor')."""
    def _checker(
        book_id: str,
        target_lang: str | None = None,
        user: UserRecord = Depends(get_current_user),
        db_path: Path = Depends(get_db_path),
    ) -> UserRecord:
        if not check_book_access(db_path, user, book_id, required_roles, target_lang=target_lang):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Kein Zugriff auf Buch '{book_id}' mit Rolle {required_roles}.",
            )
        return user
    return _checker


# --- Pydantic Schemas & Endpoints ---

class RegisterRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=255)
    password: str = Field(..., min_length=8, max_length=128)
    display_name: str = Field(default="", max_length=120)


class LoginRequest(BaseModel):
    email: str
    password: str


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: str
    email: str
    display_name: str
    system_role: str


router = APIRouter(prefix="/api/auth", tags=["auth"])


def _set_session_cookie(response: Response, token: str) -> None:
    is_secure = os.environ.get("BOOKFLOW_COOKIE_SECURE", "false").lower() == "true"
    response.set_cookie(
        key=_COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        secure=is_secure,
        max_age=_TOKEN_TTL_HOURS * 3600,
    )


@router.post("/register", response_model=AuthResponse)
def register(
    body: RegisterRequest,
    response: Response,
    db_path: Path = Depends(get_db_path),
) -> AuthResponse:
    init_user_schema(db_path)
    existing = get_user_by_email(db_path, body.email)
    if existing and existing.password_hash:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="E-Mail-Adresse ist bereits registriert.")

    # Übernimmt bei Gast-Käufern automatisch das bestehende Konto samt Bücherregal!
    user = create_or_get_user(
        db_path=db_path,
        email=body.email,
        display_name=body.display_name,
        password_hash=hash_password(body.password),
    )
    token = create_access_token(user)
    _set_session_cookie(response, token)
    return AuthResponse(
        access_token=token,
        user_id=user.id,
        email=user.email,
        display_name=user.display_name,
        system_role=user.system_role,
    )


@router.post("/login", response_model=AuthResponse)
def login(
    body: LoginRequest,
    response: Response,
    db_path: Path = Depends(get_db_path),
) -> AuthResponse:
    init_user_schema(db_path)
    user = get_user_by_email(db_path, body.email)
    if not user or not verify_password(body.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="E-Mail oder Passwort ungültig.")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Konto ist deaktiviert.")

    token = create_access_token(user)
    _set_session_cookie(response, token)
    return AuthResponse(
        access_token=token,
        user_id=user.id,
        email=user.email,
        display_name=user.display_name,
        system_role=user.system_role,
    )


@router.post("/logout")
def logout(response: Response) -> dict[str, str]:
    response.delete_cookie(key=_COOKIE_NAME)
    return {"status": "logged_out"}


@router.get("/me")
def me(user: UserRecord = Depends(get_current_user)) -> dict:
    return {
        "user_id": user.id,
        "email": user.email,
        "display_name": user.display_name,
        "system_role": user.system_role,
    }
