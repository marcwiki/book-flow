"""Lightweight UI localization for NiceGUI and Textual (English default, German included)."""

from __future__ import annotations

import os

TRANSLATIONS: dict[str, dict[str, str]] = {
    "en": {
        "new_book": "New Book",
        "create_book_title": "Create New Book (.book)",
        "book_title": "Book Title",
        "book_title_ph": "e.g. Alpine Guide",
        "your_name": "Your Name",
        "your_email": "Your Email (Originator)",
        "source_lang": "Source Language",
        "cancel": "Cancel",
        "create_and_open": "Create & Open",
        "book_created": "Created book: {name}",
        "active_actor": "Active actor: {actor}",
        "preview_pdf": "Preview PDF",
        "commit_sync": "Commit & Sync",
        "tab_author": "Author Studio (Typst)",
        "tab_translator": "Translator Studio (CAT)",
        "tab_governance": "Governance & Sync",
        # Author Panel
        "new_file_title": "Create New File in `.book` Archive",
        "file_type": "File Type",
        "cat_chapter": "Chapter (typst/src_{lang}/*.typ)",
        "cat_lib": "Typst Layout Module (typst/lib/*.typ)",
        "cat_css": "CSS Stylesheet (typst/lib/*.css)",
        "file_name": "File Name",
        "file_name_ph": "e.g. 07_appendix.typ or custom.css",
        "initial_heading": "Initial Heading (Chapters only)",
        "initial_heading_default": "New Chapter",
        "create": "Create",
        "files_layout": "Files & Layout",
        "new_file": "+ New",
        "section_outline": "Section Outline",
        "bundled_images": "Bundled Images",
        "save_lint": "Save & Lint (Ctrl+S)",
        # Translator Panel
        "segments_header": "Segments ({src} -> {tgt})",
        "source_segment": "Source Segment",
        "target_translation": "Target Translation",
        "enter_translation_ph": "Enter translation...",
        "save_segment": "Save Segment (Ctrl+S)",
        "save_and_next": "Save & Next",
        "tm_header": "Translation Memory (Fuzzy Matches)",
        "no_fuzzy_matches": "No fuzzy matches found.",
        "insert": "Insert",
        # Governance Panel
        "team_permissions": "Team Permissions (governance/team.json)",
        "invite_edit_member": "Invite / Edit Member",
        "actor_id_email": "Actor ID (Email)",
        "display_name": "Display Name",
        "roles": "Roles",
        "allowed_langs": "Allowed Languages (comma-separated or *)",
        "can_delegate": "Allow role delegation (can_delegate)",
        "your_sync_endpoint": "Your Sync Endpoint for Recipient (optional)",
        "sync_endpoint_ph": r"e.g. \\NAS\bookflow or https://example.com",
        "save_role_only": "Save Role Only",
        "invite_and_export": "Invite & Export .book",
        "exported_file": "Exported: {name}",
        "connected_peers": "Connected `.book` Copies (Outbox Lanes & Delta Sources)",
        "connect_peer": "Connect Peer Copy",
        "peer_node_id": "Peer Node ID (Email)",
        "endpoint_label": "Endpoint (Folder path or HTTP URL)",
        "save_peer": "Save Peer",
        "no_peers_yet": "No `.book` peers connected yet.",
        "local_outbox_only": "(local outbox lane only)",
        "roles_summary": "Roles: {roles} | Languages: {langs} | Delegate: {delegate}",
        "yes": "Yes",
        "no": "No",
        "revoke_member": "Revoke / Offboard",
        # First-Run Dialog
        "first_run_title": "Welcome! Configure Sync Connection",
        "first_run_desc": "You are opening this `.book` copy as {actor}. Invited by: {inviter}.",
        "setup_later": "Set Up Later",
        "connect_sync": "Connect & Sync",
    },
    "de": {
        "new_book": "Neues Buch",
        "create_book_title": "Neues Buch gründen (.book)",
        "book_title": "Buchtitel",
        "book_title_ph": "z. B. Alpen-Handbuch",
        "your_name": "Dein Name",
        "your_email": "Deine E-Mail (Originator)",
        "source_lang": "Ausgangssprache",
        "cancel": "Abbrechen",
        "create_and_open": "Buch erstellen & öffnen",
        "book_created": "Buch erstellt: {name}",
        "active_actor": "Aktiver Actor: {actor}",
        "preview_pdf": "PDF-Vorschau",
        "commit_sync": "Commit & Sync",
        "tab_author": "Author Studio (Typst)",
        "tab_translator": "Translator Studio (CAT)",
        "tab_governance": "Berechtigungen",
        # Author Panel
        "new_file_title": "Neue Datei im `.book`-Archiv anlegen",
        "file_type": "Dateityp",
        "cat_chapter": "Kapitel (typst/src_{lang}/*.typ)",
        "cat_lib": "Typst Layout-Modul (typst/lib/*.typ)",
        "cat_css": "CSS Stylesheet (typst/lib/*.css)",
        "file_name": "Dateiname",
        "file_name_ph": "z. B. 07_anhang.typ oder custom.css",
        "initial_heading": "Start-Überschrift (nur Kapitel)",
        "initial_heading_default": "Neues Kapitel",
        "create": "Anlegen",
        "files_layout": "Dateien & Layout",
        "new_file": "+ Neu",
        "section_outline": "Kapitelstruktur",
        "bundled_images": "Enthaltene Bilder",
        "save_lint": "Speichern & Prüfen (Ctrl+S)",
        # Translator Panel
        "segments_header": "Segmente ({src} -> {tgt})",
        "source_segment": "Quellsegment",
        "target_translation": "Zielübersetzung",
        "enter_translation_ph": "Übersetzung eingeben...",
        "save_segment": "Segment speichern (Ctrl+S)",
        "save_and_next": "Speichern & Weiter",
        "tm_header": "Translation Memory (Fuzzy Matches)",
        "no_fuzzy_matches": "Keine passenden TM-Treffer gefunden.",
        "insert": "Übernehmen",
        # Governance Panel
        "team_permissions": "Team-Berechtigungen (governance/team.json)",
        "invite_edit_member": "Mitglied einladen / bearbeiten",
        "actor_id_email": "Actor-ID (E-Mail)",
        "display_name": "Anzeigename",
        "roles": "Rollen",
        "allowed_langs": "Sprachen (kommagetrennt oder *)",
        "can_delegate": "Darf Rechte delegieren (can_delegate)",
        "your_sync_endpoint": "Dein Sync-Endpoint für den Empfänger (optional)",
        "sync_endpoint_ph": r"z. B. \\NAS\bookflow oder https://example.com",
        "save_role_only": "Nur Rolle speichern",
        "invite_and_export": "Einladen & .book exportieren",
        "exported_file": "Exportiert: {name}",
        "connected_peers": "Verbundene `.book`-Kopien (Outbox & Delta-Quellen)",
        "connect_peer": "Peer-Kopie verbinden",
        "peer_node_id": "Peer Node-ID (E-Mail)",
        "endpoint_label": "Endpoint (Ordnerpfad oder HTTP-URL)",
        "save_peer": "Peer speichern",
        "no_peers_yet": "Noch keine `.book`-Peers verbunden.",
        "local_outbox_only": "(nur lokale Outbox-Spur)",
        "roles_summary": "Rollen: {roles} | Sprachen: {langs} | Delegieren: {delegate}",
        "yes": "Ja",
        "no": "Nein",
        "revoke_member": "Entfernen / Sperren",
        # First-Run Dialog
        "first_run_title": "Willkommen! Sync-Verbindung einrichten",
        "first_run_desc": "Du öffnest diese `.book`-Kopie als {actor}. Eingeladen von: {inviter}.",
        "setup_later": "Später einrichten",
        "connect_sync": "Verbinden & Synchronisieren",
    },
}

_CURRENT_LANG = os.environ.get("BOOKFLOW_UI_LANG", "en").lower()
if _CURRENT_LANG not in TRANSLATIONS:
    _CURRENT_LANG = "en"


def set_ui_lang(lang: str) -> None:
    global _CURRENT_LANG
    _CURRENT_LANG = lang.lower() if lang.lower() in TRANSLATIONS else "en"


def get_ui_lang() -> str:
    return _CURRENT_LANG


def t(key: str, **kwargs: object) -> str:
    """Returns the localized UI string (defaults to English, falls back to key)."""
    table = TRANSLATIONS.get(_CURRENT_LANG, TRANSLATIONS["en"])
    text = table.get(key) or TRANSLATIONS["en"].get(key) or key
    return text.format(**kwargs) if kwargs else text
