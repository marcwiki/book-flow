"""Dedicated CLI & web server entrypoint for the decoupled BookShop domain."""

from __future__ import annotations

import argparse
from pathlib import Path

from source.interfaces.gui.shop_app import launch_nicegui_shop


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="bookflow-shop",
        description="Run the decoupled Book-Flow BookShop storefront & customer library.",
    )
    parser.add_argument(
        "--books-dir",
        default="out",
        help="Directory containing published `.book` archives (default: out)",
    )
    parser.add_argument(
        "--shop-db",
        default="out/bookshop.sqlite3",
        help="SQLite database for orders and customer library",
    )
    parser.add_argument(
        "--deliverables-dir",
        default="out/deliverables",
        help="Directory for generated watermarked deliverables",
    )
    parser.add_argument("--port", type=int, default=8081, help="HTTP port (default: 8081)")

    args = parser.parse_args(argv)
    launch_nicegui_shop(
        books_dir=Path(args.books_dir).resolve(),
        shop_db_path=Path(args.shop_db).resolve(),
        deliverables_dir=Path(args.deliverables_dir).resolve(),
        port=args.port,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
