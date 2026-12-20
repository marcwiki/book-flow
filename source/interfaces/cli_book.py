"""CLI tool for packing, inspecting, syncing, and rendering self-contained `.book` archives."""

from __future__ import annotations

import argparse
from pathlib import Path
import socket
import sys

from source.core.config import get_settings
from source.core.fulfillment import WatermarkInfo
from source.core.living_book import (
    BookContainer,
    HttpPeerTransport,
    LivingBook,
    SharedFolderPeerTransport,
    TeamMember,
)


def _default_node_id() -> str:
    return f"node_{socket.gethostname().lower()}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="bookflow-book",
        description="Pack, inspect, synchronize, and render self-contained `.book` archives.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # --- 1. pack ---
    pack_p = sub.add_parser("pack", help="Pack a book directory into a portable `.book` archive")
    pack_p.add_argument("book_dir", help="Path to the source book directory (e.g. books/manual)")
    pack_p.add_argument("--out", default=None, help="Output `.book` file path (default: <book_id>.book)")
    pack_p.add_argument("--series", default="", help="Optional series_id shared across multiple volumes")
    pack_p.add_argument("--originator", default="originator@local", help="Actor email/ID of the book originator")

    # --- 2. status ---
    status_p = sub.add_parser("status", help="Inspect manifest, team roles, and pending queues of a `.book` file")
    status_p.add_argument("book_file", help="Path to the `.book` file")

    # --- 3. sync ---
    sync_p = sub.add_parser("sync", help="Consume inbox deltas and pull/dequeue from registered peer outboxes")
    sync_p.add_argument("book_file", help="Path to the local `.book` file")
    sync_p.add_argument("--node-id", default=_default_node_id(), help="Unique identifier for this replica node")
    sync_p.add_argument("--actor", default="originator@local", help="Actor email/ID performing the sync")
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

    # --- 4. render ---
    render_p = sub.add_parser("render", help="Render a deliverable (PDF / Typst) directly from a `.book` archive")
    render_p.add_argument("book_file", help="Path to the `.book` file")
    render_p.add_argument("--out-dir", default="out", help="Output directory (default: out)")
    render_p.add_argument("--lang", default="de", help="Target language code (default: de)")
    render_p.add_argument("--format", choices=["pdf", "typst"], default="pdf", help="Output format")
    render_p.add_argument("--watermark", default=None, help="Optional watermark 'Buyer Name|ORDER-ID'")

    args = parser.parse_args(argv)
    settings = get_settings()

    if args.command == "pack":
        book_dir = Path(args.book_dir).resolve()
        if not book_dir.is_dir():
            print(f"[ERROR] Book directory not found: '{args.book_dir}'", file=sys.stderr)
            return 1

        out_path = Path(args.out).resolve() if args.out else Path.cwd() / f"{book_dir.name}.book"
        typst_lib = settings.workspace_root / "source" / "assets" / "typst"
        team = [
            TeamMember(
                actor_id=args.originator,
                display_name=args.originator.split("@")[0].capitalize(),
                roles=["originator", "author", "translator", "editor", "publisher"],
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

    if args.command == "status":
        book_path = Path(args.book_file).resolve()
        if not book_path.is_file():
            print(f"[ERROR] .book file not found: '{args.book_file}'", file=sys.stderr)
            return 1

        with LivingBook(book_path, node_id=_default_node_id(), actor_id="inspector") as lb:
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
        with LivingBook(book_path, node_id=_default_node_id(), actor_id="renderer") as lb:
            lb.startup(online=False)
            artifact = lb.produce_deliverable(
                Path(args.out_dir),
                target_lang=args.lang,
                fmt=args.format,
                watermark=wm,
            )
            print(f"[RENDER] Produced deliverable: {artifact}")
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
