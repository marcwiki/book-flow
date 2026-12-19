"""CLI helper to create or update a Book-Flow user account."""

from __future__ import annotations

import sys
from source.core.config import get_settings
from source.interfaces.api.auth import hash_password, verify_password
from source.services.db import sqlite_transaction
from source.services.user_repository import (
    create_or_get_user,
    get_user_by_email,
    init_user_schema,
)

def main() -> None:
    if len(sys.argv) < 3:
        print("Verwendung: python -m source.scripts.create_user <email> <passwort> [rolle]")
        sys.exit(1)

    email = sys.argv[1]
    password = sys.argv[2]
    role = sys.argv[3] if len(sys.argv) > 3 else "publisher"

    db_path = (get_settings().workspace_root / "data" / "bookflow.db").resolve()
    init_user_schema(db_path)

    user = create_or_get_user(db_path, email=email, display_name=email.split("@")[0].capitalize(), system_role=role)
    with sqlite_transaction(db_path) as conn:
        conn.execute(
            "UPDATE users SET password_hash = ?, system_role = ? WHERE id = ?",
            (hash_password(password), role, user.id),
        )

    check = get_user_by_email(db_path, email)
    ok = check is not None and verify_password(password, check.password_hash)
    print(f"Datenbank: {db_path}")
    print(f"Benutzer:  {email} (Rolle: {role}) -> Passwort-Check: {ok}")

if __name__ == "__main__":
    main()
