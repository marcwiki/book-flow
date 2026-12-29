"""CLI tool for packing, inspecting, syncing, and rendering self-contained `.book` archives."""

from __future__ import annotations

import argparse
from pathlib import Path
import socket
import sys
import json
import zipfile
import shutil

from source.core.config import get_settings
from source.core.fulfillment import WatermarkInfo
from source.core.living_book import (
    BookContainer,
    HttpPeerTransport,
    LivingBook,
    SharedFolderPeerTransport,
    TeamMember,
)
from source.interfaces.tui.author_app import BookFlowAuthorTuiApp
from source.services.author_session import AuthorSession


def _default_node_id() -> str:
    return f"node_{socket.gethostname().lower()}"

import json
import os
import zipfile

def _resolve_actor_id(book_path: Path | None = None, explicit_actor: str | None = None) -> str:
    """
    Resolves the active `actor_id` in priority order:
    1. Explicit `--actor` CLI flag
    2. `BOOKFLOW_ACTOR` environment variable
    3. Copy-specific `default_actor_id` in `manifest.json` (set for invited copies)
    4. First `originator` in `governance/team.json` (for newly packed originator archives)
    5. Fallback `"originator@bookflow.local"`
    """
    if explicit_actor:
        return explicit_actor
    env_actor = os.environ.get("BOOKFLOW_ACTOR", "").strip()
    if env_actor:
        return env_actor
    if book_path and book_path.is_file():
        try:
            with zipfile.ZipFile(book_path, "r") as zf:
                names = set(zf.namelist())
                if "manifest.json" in names:
                    manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
                    if manifest.get("default_actor_id"):
                        return str(manifest["default_actor_id"])
                if "governance/team.json" in names:
                    data = json.loads(zf.read("governance/team.json").decode("utf-8"))
                    members = data.get("members", [])
                    for m in members:
                        if "originator" in m.get("roles", []) and m.get("actor_id"):
                            return str(m["actor_id"])
                    if members and members[0].get("actor_id"):
                        return str(members[0]["actor_id"])
        except Exception:
            pass
    return "originator@bookflow.local"




def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="bookflow-book",
        description="Pack, inspect, synchronize, and render self-contained `.book` archives.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # --- 1. pack ---
    pack_p = sub.add_parser("pack", help="Pack a book directory into a portable `.book` archive")
    pack_p.add_argument("book_dir", help="Path to the source book directory (e.g. books/manual_)")
    pack_p.add_argument("--out", default=None, help="Output `.book` file path (default: <book_id>.book)")
    pack_p.add_argument("--series", default="", help="Optional series_id shared across multiple volumes")
    pack_p.add_argument("--originator", default=_resolve_actor_id(), help="Actor email/ID of the book originator")

    # --- 2. unpack ---
    unp = sub.add_parser("unpack", help="Unpack a `.book` archive into a local project folder (originator/publisher only)")
    unp.add_argument("book_file", help="Path to the `.book` file")
    unp.add_argument("--out", required=True, help="Target project directory (e.g. books/manual_)")
    unp.add_argument("--actor", default=None, help="Actor ID (auto-detected if omitted)")

    # --- 3. status ---
    status_p = sub.add_parser("status", help="Inspect manifest, team roles, and pending queues of a `.book` file")
    status_p.add_argument("book_file", help="Path to the `.book` file")

    # --- 4. sync ---
    sync_p = sub.add_parser("sync", help="Consume inbox deltas and pull/dequeue from registered peer outboxes")
    sync_p.add_argument("book_file", help="Path to the local `.book` file")
    sync_p.add_argument("--node-id", default=_default_node_id(), help="Unique identifier for this replica node")
    sync_p.add_argument("--actor", default=None, help="Actor email/ID performing the sync")
    sync_p.add_argument(
        "--peer-dir",
        action="append",
        default=[],
        help="Directory containing fellow `<book_id>.book` and outbox queues (repeatable)",
    )
    sync_p.add_argument(
        "--peer-url",
        action="append",
        default=[],
        help="Base HTTP URL of a fellow Book-Flow node (e.g. http://192.168.1.50:8000, repeatable)",
    )
    sync_p.add_argument("--offline", action="store_true", help="Only consume local inbox without polling peers")

    # --- 5. render ---
    render_p = sub.add_parser("render", help="Render a deliverable (PDF / Typst) directly from a `.book` archive")
    render_p.add_argument("book_file", help="Path to the `.book` file")
    render_p.add_argument("--out-dir", default="out", help="Output directory (default: out)")
    render_p.add_argument("--lang", default="de", help="Target language code (default: de)")
    render_p.add_argument("--format", choices=["pdf", "pod", "typst"], default="pdf", help="Output format")
    render_p.add_argument("--watermark", default=None, help="Optional watermark 'Buyer Name|ORDER-ID'")
    render_p.add_argument("--actor", default=None, help="Actor ID rendering the deliverable (auto-detected if omitted)")

    # --- 6. translator ---
    studio_p = sub.add_parser(
        "translator",
        help="Launch keyboard-driven Textual TUI studio with SumatraPDF live preview",
    )
    studio_p.add_argument("book_file", help="Path to the local `.book` file")
    studio_p.add_argument(
        "--tm-db",
        default=None,
        help="Path to SQLite Translation Memory DB (default: <book_dir>/<book_id>.tm.sqlite3)",
    )
    studio_p.add_argument("--node-id", default=_default_node_id(), help="Unique identifier for this replica node")
    studio_p.add_argument("--actor", default=None, help="Actor email/ID editing in studio")
    studio_p.add_argument("--source-lang", default="en", help="Source language code (default: en)")
    studio_p.add_argument("--target-lang", default="de", help="Target language code (default: de)")
    studio_p.add_argument(
        "--peer-dir",
        action="append",
        default=[],
        help="Directory containing fellow `<book_id>.book` and outbox queues (repeatable)",
    )
    studio_p.add_argument(
        "--peer-url",
        action="append",
        default=[],
        help="Base HTTP URL of a fellow Book-Flow node (repeatable)",
    )
    studio_p.add_argument("--offline", action="store_true", help="Do not poll peers on startup")

    # --- 7. author ---
    author_p = sub.add_parser(
        "author",
        help="Launch dedicated Typst authoring TUI with live AST linting and SumatraPDF preview",
    )
    author_p.add_argument("book_file", help="Path to the local `.book` file")
    author_p.add_argument("--lang", default=None, help="Manuscript language code (auto-detected if omitted)")
    author_p.add_argument("--node-id", default=_default_node_id(), help="Unique identifier for this replica node")
    author_p.add_argument("--actor", default=None, help="Actor email/ID editing in studio")
    author_p.add_argument(
        "--peer-dir",
        action="append",
        default=[],
        help="Directory containing fellow `<book_id>.book` and outbox queues (repeatable)",
    )
    author_p.add_argument(
        "--peer-url",
        action="append",
        default=[],
        help="Base HTTP URL of a fellow Book-Flow node (repeatable)",
    )
    author_p.add_argument("--offline", action="store_true", help="Do not poll peers on startup")

    # --- 8. reviewer ---
    rev_p = sub.add_parser("review", help="Open the Textual Lector & Review TUI on a `.book` file")
    rev_p.add_argument("book_file", help="Path to the `.book` file")
    rev_p.add_argument("--actor", default=None, help="Actor ID (auto-detected if omitted)")
    rev_p.add_argument("--target-lang", default="en", help="Target language for translation review (default: en)")

    # --- 9. gui ---
    gui_p = sub.add_parser("gui", help="Launch NiceGUI visual Studio (Author + Translator)")
    gui_p.add_argument("book_file", help="Path to the local `.book` file")
    gui_p.add_argument("--tm-db", default=None, help="Path to SQLite TM DB")
    gui_p.add_argument("--node-id", default=_default_node_id())
    gui_p.add_argument("--actor", default=None)
    gui_p.add_argument("--source-lang", default=None)
    gui_p.add_argument("--target-lang", default=None)
    gui_p.add_argument("--browser", action="store_true", help="Open in browser instead of native window")

    # --- 10. governance ---
    gov_p = sub.add_parser("governance", help="Manage team roles & permissions on a `.book` archive")
    gov_p.add_argument("book_file", help="Path to the local `.book` file")
    gov_p.add_argument("--node-id", default=_default_node_id())
    gov_p.add_argument("--actor", default=None)
    gov_p.add_argument("--offline", action="store_true")

    # --- 11. new ---
    new_p = sub.add_parser("new", help="Create a brand-new `.book` archive from title and originator details")
    new_p.add_argument("title", help='Book title (e.g. "asdf")')
    new_p.add_argument("--author", required=True, help='Originator display name (e.g. "Marc")')
    new_p.add_argument("--email", required=True, help='Originator email / actor_id (e.g. "marc@verlag.ch")')
    new_p.add_argument("--lang", default="de", help="Primary manuscript language (default: de)")
    new_p.add_argument("--out", default=None, help="Output `.book` path (default: out/<slug>.book)")
    new_p.add_argument("--series", default="", help="Optional series_id")

    # --- 12. invite ---
    inv_p = sub.add_parser("invite", help="Invite a team member and export a ready-to-send `.book` copy")
    inv_p.add_argument("book_file", help="Path to your `.book` archive")
    inv_p.add_argument("--name", required=True, help='Invitee display name (e.g. "Publisher X")')
    inv_p.add_argument("--email", required=True, help='Invitee email / actor_id (e.g. "publisherx@uk.co")')
    inv_p.add_argument("--roles", default="translator", help="Comma-separated roles (e.g. publisher,translator)")
    inv_p.add_argument("--langs", default="en", help="Comma-separated allowed languages (e.g. en or *)")
    inv_p.add_argument("--delegate", action="store_true", help="Allow invitee to delegate further (can_delegate)")
    inv_p.add_argument("--my-endpoint", default="", help="Your sync folder path or HTTP URL for automatic delta sync")
    inv_p.add_argument("--actor", default=None, help="Your own actor_id (auto-detected if omitted)")

    # --- 13. revoke ---
    rev_p = sub.add_parser("revoke", help="Revoke/offboard a team member and cut off their sync queue")
    rev_p.add_argument("book_file", help="Path to your `.book` archive")
    rev_p.add_argument("--email", required=True, help="Email / actor_id of the member to revoke")
    rev_p.add_argument("--reason", default="", help="Optional audit reason for revocation")
    rev_p.add_argument("--actor", default=None, help="Your own actor_id (auto-detected if omitted)")

    # --- 14. xliff
    xlf_p = sub.add_parser("xliff", help="Export or import XLIFF 1.2 files for external CAT tools (e.g. OmegaT)")
    xlf_sub = xlf_p.add_subparsers(dest="xliff_action", required=True)

    xlf_exp = xlf_sub.add_parser("export", help="Export chapter XLIFF 1.2 files from a `.book` archive")
    xlf_exp.add_argument("book_file", help="Path to the `.book` file")
    xlf_exp.add_argument("--target-lang", required=True, help="Target language code (e.g. en, ru)")
    xlf_exp.add_argument("--out", required=True, help="Output directory for `.xlf` files")
    xlf_exp.add_argument("--actor", default=None, help="Actor ID (auto-detected if omitted)")

    xlf_imp = xlf_sub.add_parser("import", help="Import translated XLIFF 1.2 files back into a `.book` archive")
    xlf_imp.add_argument("book_file", help="Path to the `.book` file")
    xlf_imp.add_argument("xliff_dir", help="Directory containing translated `*_` + `<lang>.xlf` files")
    xlf_imp.add_argument("--target-lang", required=True, help="Target language code (e.g. en, ru)")
    xlf_imp.add_argument("--actor", default=None, help="Actor ID (auto-detected if omitted)")


    args = parser.parse_args(argv)
    settings = get_settings()

    if args.command == "pack":
        book_dir = Path(args.book_dir).resolve()
        if not book_dir.is_dir():
            print(f"[ERROR] Book directory not found: '{args.book_dir}'", file=sys.stderr)
            return 1

        out_path = Path(args.out).resolve() if args.out else Path.cwd() / f"{book_dir.name}.book"
        typst_lib = settings.workspace_root / "source" / "assets" / "typst"

        existing_team_file = book_dir / "governance" / "team.json"
        team = None
        if not existing_team_file.is_file():
            team = [
                TeamMember(
                    actor_id=args.originator,
                    display_name=args.originator.split("@")[0].capitalize(),
                    roles=[
                        "originator",
                        "author",
                        "source_editor",
                        "translator",
                        "translation_editor",
                        "publisher",
                    ],
                    allowed_langs=["*"],
                    can_delegate=True,
                )
            ]

        packed = BookContainer.pack_from_directory(
            book_dir,
            out_path,
            typst_lib_dir=typst_lib if typst_lib.is_dir() else None,
            series_id=args.series,
            team=team,
        )
        print(f"[PACK] Created self-contained book archive: {packed}")
        return 0

    if args.command == "unpack":
        book_path = Path(args.book_file).resolve()
        if not book_path.is_file():
            print(f"[ERROR] .book file not found: '{args.book_file}'", file=sys.stderr)
            return 1

        actor_id = _resolve_actor_id(book_path, args.actor)
        with LivingBook(book_path, node_id=actor_id, actor_id=actor_id) as lb:
            lb.startup(online=False)
            members = lb.get_team_members()
            me = next((m for m in members if m.actor_id == actor_id), None)
            roles = set(me.roles) if me else set()
            if not ({"originator", "publisher"} & roles):
                print(
                    f"[ERROR] Actor '{actor_id}' requires 'originator' or 'publisher' role to unpack.",
                    file=sys.stderr,
                )
                return 1

            out_dir = Path(args.out).resolve()
            out_dir.mkdir(parents=True, exist_ok=True)
            ws = lb.workspace_dir

            # 1. typst/src_<lang> -> <out>/src_<lang>, typst/lib -> <out>/lib, typst/images -> <out>/images
            typst_root = ws / "typst"
            if typst_root.is_dir():
                for sub_dir in sorted(typst_root.iterdir()):
                    if sub_dir.is_dir():
                        dst_sub = out_dir / sub_dir.name
                        if dst_sub.exists():
                            shutil.rmtree(dst_sub)
                        shutil.copytree(sub_dir, dst_sub)

            # 2. i18n/target_* -> <out>/i18n/target_*
            i18n_root = ws / "i18n"
            if i18n_root.is_dir():
                dst_i18n = out_dir / "i18n"
                if dst_i18n.exists():
                    shutil.rmtree(dst_i18n)
                shutil.copytree(i18n_root, dst_i18n)

            # 3. config.yaml -> <out>/config.yaml
            cfg_file = ws / "config.yaml"
            if cfg_file.is_file():
                shutil.copy2(cfg_file, out_dir / "config.yaml")

            # 4. Unpack `governance/` (`team.json`, `revoked.json`, etc.)
            gov_root = ws / "governance"
            if gov_root.is_dir():
                dst_gov = out_dir / "governance"
                if dst_gov.exists():
                    shutil.rmtree(dst_gov)
                shutil.copytree(gov_root, dst_gov)

            # 5. Unpack `review/` (`comments.json`)
            rev_root = ws / "review"
            if rev_root.is_dir():
                dst_rev = out_dir / "review"
                if dst_rev.exists():
                    shutil.rmtree(dst_rev)
                shutil.copytree(rev_root, dst_rev)

        print(f"[unpack] Unpacked '{book_path.name}' -> '{out_dir}' (by {actor_id}).")
        return 0


    if args.command == "status":
        book_path = Path(args.book_file).resolve()
        if not book_path.is_file():
            print(f"[ERROR] .book file not found: '{args.book_file}'", file=sys.stderr)
            return 1

        actor_id = _resolve_actor_id(book_path, args.actor)
        with LivingBook(book_path, node_id=_default_node_id(), actor_id=actor_id) as lb:
            lb.startup(online=False)
            print(f"Book ID:     {lb.book_id}")
            print(f"Series ID:   {lb.series_id}")
            print(f"Files:       {len(lb.records)}")
            print(f"Subscribers: {[s.get('subscriber_id') for s in lb.manifest.get('subscribers', [])]}")
            print("Team:")
            for m in lb.get_team_members():
                print(f"  - {m.display_name} <{m.actor_id}>: {', '.join(m.roles)} (langs={','.join(m.allowed_langs)})")
            inbox_count = len(list(lb.inbox_dir.glob("*.zip")))
            outbox_count = len(list(lb.outbox_dir.rglob("*.zip")))
            print(f"Queues:      inbox={inbox_count} packet(s), outbox={outbox_count} packet(s)")
        return 0

    if args.command == "sync":
        book_path = Path(args.book_file).resolve()
        if not book_path.is_file():
            print(f"[ERROR] .book file not found: '{args.book_file}'", file=sys.stderr)
            return 1

        with LivingBook(book_path, node_id=args.node_id, actor_id=args.actor) as lb:
            lb._load_zip_into_workspace()
            for pdir in args.peer_dir:
                transport = SharedFolderPeerTransport(Path(pdir).resolve())
                lb.attach_peer(lb.book_id, transport, auto_register=not args.offline)
            for purl in args.peer_url:
                transport = HttpPeerTransport(purl)
                lb.attach_peer(lb.book_id, transport, auto_register=not args.offline)

            if not args.offline:
                applied = lb.sync_now()
            else:
                applied = lb.consume_inbox()

            print(f"[SYNC] Applied {len(applied)} delta packet(s) to '{book_path.name}'.")
            if lb.conflicts:
                print(f"[WARNING] {len(lb.conflicts)} conflict file(s) preserved side-by-side:")
                for c in lb.conflicts:
                    print(f"  - {c}")
        return 0


    if args.command == "render":
        book_path = Path(args.book_file).resolve()
        if not book_path.is_file():
            print(f"[ERROR] .book file not found: '{args.book_file}'", file=sys.stderr)
            return 1

        wm = WatermarkInfo.from_raw(args.watermark)
        actor_id = _resolve_actor_id(book_path, getattr(args, "actor", None))
        with LivingBook(book_path, node_id=_default_node_id(), actor_id=actor_id) as lb:
            lb.startup(online=False)
            try:
                artifact = lb.produce_deliverable(
                    Path(args.out_dir),
                    target_lang=args.lang,
                    fmt=args.format,
                    watermark=wm,
                )
                print(f"[RENDER] Produced deliverable: {artifact}")
            except PermissionError as exc:
                print(f"[DENIED] {exc}", file=sys.stderr)
                return 1

        return 0

    if args.command == "translator":
        book_path = Path(args.book_file).resolve()
        if not book_path.is_file():
            print(f"[ERROR] .book file not found: '{args.book_file}'", file=sys.stderr)
            return 1

        from source.interfaces.tui.translator_app import BookFlowTranslatorTuiApp
        from source.services.translator_session import TranslatorSession

        tm_db_path = (
            Path(args.tm_db).resolve()
            if args.tm_db
            else book_path.parent / f"{book_path.stem}.tm.sqlite3"
        )

        with LivingBook(book_path, node_id=args.node_id, actor_id=args.actor) as lb:
            for pdir in args.peer_dir:
                lb.attach_peer(
                    lb.book_id,
                    SharedFolderPeerTransport(Path(pdir).resolve()),
                    auto_register=not args.offline,
                )
            for purl in args.peer_url:
                lb.attach_peer(
                    lb.book_id,
                    HttpPeerTransport(purl),
                    auto_register=not args.offline,
                )

            session = TranslatorSession(
                lb,
                tm_db_path,
                source_lang=args.source_lang,
                target_lang=args.target_lang,
            )
            BookFlowTranslatorTuiApp(session).run()
        return 0

    if args.command == "author":
        book_path = Path(args.book_file).resolve()
        if not book_path.is_file():
            print(f"[ERROR] .book file not found: '{args.book_file}'", file=sys.stderr)
            return 1

        with LivingBook(book_path, node_id=args.node_id, actor_id=args.actor) as lb:
            for pdir in args.peer_dir:
                lb.attach_peer(
                    lb.book_id,
                    SharedFolderPeerTransport(Path(pdir).resolve()),
                    auto_register=not args.offline,
                )
            for purl in args.peer_url:
                lb.attach_peer(
                    lb.book_id,
                    HttpPeerTransport(purl),
                    auto_register=not args.offline,
                )

            session = AuthorSession(lb, lang=args.lang)
            BookFlowAuthorTuiApp(session).run()
        return 0

    if args.command == "review":
        from source.interfaces.tui.review_app import BookFlowReviewTuiApp
        from source.services.review_session import ReviewSession

        book_path = Path(args.book_file).resolve()
        if not book_path.is_file():
            print(f"[ERROR] .book file not found: '{args.book_file}'", file=sys.stderr)
            return 1

        actor_id = _resolve_actor_id(book_path, args.actor)
        with LivingBook(book_path, node_id=actor_id, actor_id=actor_id) as lb:
            session = ReviewSession(lb, target_lang=args.target_lang)
            BookFlowReviewTuiApp(session).run()
        return 0

    if args.command == "gui":
        book_path = Path(args.book_file).resolve()
        if not book_path.is_file():
            print(f"[ERROR] .book file not found: '{args.book_file}'", file=sys.stderr)
            return 1

        from source.interfaces.gui.studio_app import launch_nicegui_studio

        tm_db_path = (
            Path(args.tm_db).resolve()
            if args.tm_db
            else book_path.parent / f"{book_path.stem}.tm.sqlite3"
        )
        actor_id = _resolve_actor_id(book_path, args.actor)
        launch_nicegui_studio(
            book_path=book_path,
            tm_db_path=tm_db_path,
            node_id=args.node_id,
            actor_id=actor_id,
            source_lang=args.source_lang,
            target_lang=args.target_lang,
            native=not args.browser,
        )
        return 0


    if args.command == "governance":
        book_path = Path(args.book_file).resolve()
        if not book_path.is_file():
            print(f"[ERROR] .book file not found: '{args.book_file}'", file=sys.stderr)
            return 1

        from source.interfaces.tui.governance_app import BookFlowGovernanceTuiApp
        from source.services.governance_session import GovernanceSession

        with LivingBook(book_path, node_id=args.node_id, actor_id=args.actor) as lb:
            session = GovernanceSession(lb)
            BookFlowGovernanceTuiApp(session).run()
        return 0

    if args.command == "new":
        import re

        slug = re.sub(r"[^a-z0-9]+", "_", args.title.lower()).strip("_") or "new_book"
        out_path = Path(args.out).resolve() if args.out else (Path.cwd() / "out" / f"{slug}.book").resolve()
        try:
            created = BookContainer.create_new_book(
                args.title,
                out_path=out_path,
                originator_name=args.author,
                originator_email=args.email,
                source_lang=args.lang,
                series_id=args.series,
            )
        except ValueError as exc:
            print(f"[ERROR] {exc}", file=sys.stderr)
            return 1

        print(f"[NEW] Created '{args.title}' -> {created}")
        print(f"      Originator: {args.author} <{args.email}> [originator, author, publisher] ({args.lang})")
        return 0

    if args.command == "invite":
        book_path = Path(args.book_file).resolve()
        if not book_path.is_file():
            print(f"[ERROR] .book file not found: '{args.book_file}'", file=sys.stderr)
            return 1

        from source.services.governance_session import GovernanceSession

        actor_id = _resolve_actor_id(book_path, args.actor)
        with LivingBook(book_path, node_id=actor_id, actor_id=actor_id) as lb:
            lb.startup(online=False)
            gov = GovernanceSession(lb)
            gov.open_book(online=False)
            exported = gov.invite_member_and_export(
                actor_id=args.email,
                display_name=args.name,
                roles=args.roles.split(","),
                allowed_langs=args.langs.split(","),
                can_delegate=args.delegate,
                inviter_endpoint=args.my_endpoint,
            )
            print(f"[INVITE] Added {args.name} <{args.email}> [{args.roles}] (langs={args.langs}, delegate={args.delegate})")
            print(f"[EXPORT] Ready to email -> {exported}")
        return 0

    if args.command == "revoke":
        book_path = Path(args.book_file).resolve()
        if not book_path.is_file():
            print(f"[ERROR] .book file not found: '{args.book_file}'", file=sys.stderr)
            return 1

        from source.services.governance_session import GovernanceSession

        actor_id = _resolve_actor_id(book_path, getattr(args, "actor", None))
        with LivingBook(book_path, node_id=actor_id, actor_id=actor_id) as lb:
            gov = GovernanceSession(lb)
            gov.open_book(online=True)
            gov.revoke_member(args.email, reason=args.reason, commit_and_sync=True)
            print(f"[REVOKE] Offboarded '{args.email}' (queue cut off, team updated).")
        return 0

    if args.command == "xliff":
        from source.services.translator_session import TranslatorSession

        book_path = Path(args.book_file).resolve()
        if not book_path.is_file():
            print(f"[ERROR] .book file not found: '{args.book_file}'", file=sys.stderr)
            return 1

        actor_id = _resolve_actor_id(book_path, args.actor)
        tm_db = book_path.parent / ".build" / "tm.sqlite3"
        with LivingBook(book_path, node_id=actor_id, actor_id=actor_id) as lb:
            ts = TranslatorSession(lb, tm_db, target_lang=args.target_lang)
            ts.open_book(online=False)

            if args.xliff_action == "export":
                out_dir = Path(args.out).resolve()
                out_dir.mkdir(parents=True, exist_ok=True)
                count = 0
                for stem in ts.state.chapter_stems:
                    ts.select_chapter(stem)
                    src_xlf = lb.workspace_dir / f"i18n/target_{args.target_lang}/{stem}_{args.target_lang}.xlf"
                    if not src_xlf.is_file():
                        from source.services.tm_repository import export_chapter_to_xliff
                        export_chapter_to_xliff(
                            db_path=tm_db,
                            book_id=lb.book_id,
                            file_stem=stem,
                            source_lang=ts.source_lang,
                            target_lang=args.target_lang,
                            ordered_segments=[(s.segment_key, s.source_text) for s in ts.state.segments],
                            out_xliff_path=src_xlf,
                        )
                    shutil.copy2(src_xlf, out_dir / src_xlf.name)
                    count += 1
                print(f"[xliff] Exported {count} XLIFF 1.2 file(s) to '{out_dir}'.")
                return 0

            if args.xliff_action == "import":
                in_dir = Path(args.xliff_dir).resolve()
                if not in_dir.is_dir():
                    print(f"[ERROR] XLIFF directory not found: '{args.xliff_dir}'", file=sys.stderr)
                    return 1
                imported_files = 0
                for xlf_file in sorted(in_dir.glob(f"*_{args.target_lang}.xlf")):
                    rel_path = f"i18n/target_{args.target_lang}/{xlf_file.name}"
                    lb.write_text(rel_path, xlf_file.read_text(encoding="utf-8"), actor_id=actor_id)
                    imported_files += 1
                lb.save_local()
                print(f"[xliff] Imported {imported_files} XLIFF 1.2 file(s) into '{book_path.name}'.")
                return 0


    return 1


if __name__ == "__main__":
    raise SystemExit(main())
