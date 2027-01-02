"""Book-domain RBAC & path permission policy."""

from __future__ import annotations

from source.core.container.models import Actor

class BookPermissionPolicy:
    """Enforces `.book` path ACLs (`typst/`, `i18n/`, `governance/`, `config.yaml`) and revocation rules."""

    valid_roles: tuple[str, ...] = (
        "originator",
        "author",
        "source_editor",
        "translator",
        "translation_editor",
        "publisher",
    )

    def can_modify(self, actors: list[Actor], actor_id: str, rel_path: str) -> bool:
        member = next((m for m in actors if m.actor_id == actor_id), None)
        if not member:
            return False
        if rel_path == "review/comments.json" or "originator" in member.roles:
            return True
        if any(r in member.roles for r in ("translator", "translation_editor")):
            if any(lang == "*" or rel_path.startswith(f"i18n/target_{lang}/") for lang in member.allowed_langs):
                return True
        if rel_path.startswith("governance/"):
            return member.can_delegate
        if rel_path.startswith("typst/"):
            return "author" in member.roles
        if rel_path.startswith("i18n/"):
            if not any(r in member.roles for r in ("translator", "translation_editor")):
                return False
            if "*" in member.allowed_langs:
                return True
            parts = rel_path.split("/")
            return len(parts) >= 2 and parts[1].removeprefix("target_") in member.allowed_langs
        if rel_path == "config.yaml":
            return any(r in member.roles for r in ("originator", "publisher"))
        return False

    def validate_revocation(self, actors: list[Actor], revoker_id: str, target_id: str) -> None:
        by_id = {m.actor_id: m for m in actors}
        revoker = by_id.get(revoker_id)
        if not revoker:
            raise PermissionError(f"Actor '{revoker_id}' is not a team member.")
        target = by_id.get(target_id)
        if not target:
            raise ValueError(f"Member '{target_id}' is not in the team.")
        if "originator" in target.roles:
            raise PermissionError("An 'originator' cannot be revoked from their own book.")
        if "originator" in revoker.roles:
            return
        if not revoker.can_delegate:
            raise PermissionError(f"Actor '{revoker_id}' lacks delegation/revocation rights (`can_delegate`).")
        protected = {"originator", "author", "publisher"}
        if any(r in protected for r in target.roles):
            raise PermissionError(f"Only an 'originator' can revoke members with roles {sorted(protected)}.")
        if "*" not in revoker.allowed_langs:
            forbidden = [lang for lang in target.allowed_langs if lang not in revoker.allowed_langs]
            if forbidden:
                raise PermissionError(f"You can only revoke contributors within your allowed languages {revoker.allowed_langs}.")

_DEFAULT_POLICY = BookPermissionPolicy()

def check_actor_permission(members: list[Actor], actor_id: str, rel_path: str) -> bool:
    return _DEFAULT_POLICY.can_modify(members, actor_id, rel_path)

def can_actor_revoke(members: list[Actor], revoker_id: str, target_id: str) -> None:
    _DEFAULT_POLICY.validate_revocation(members, revoker_id, target_id)
