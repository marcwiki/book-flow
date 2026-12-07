"""Publisher CLI: Multi-book batch production, Social DRM watermarks, and delivery bundles."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

from source.core.build_bundle import create_delivery_bundle
from source.core.models import DeliveryOrder, TypstSubsetError, WatermarkInfo
from source.core.runner import run_pipeline


def main() -> None:
    """Entry point for the 'bookflow-publish' command-line tool."""
    parser = argparse.ArgumentParser(
        description="Book-Flow Publisher CLI: Batch production, Social DRM watermarking, and delivery ZIP bundles."
    )
    parser.add_argument(
        "mode",
        nargs="?",
        default="all",
        choices=["extract", "build", "all"],
        help="Pipeline mode to execute (default: all)",
    )
    parser.add_argument(
        "config",
        nargs="?",
        default="books/manual/config.yaml",
        help="Path to the book config.yaml file (default: books/manual/config.yaml)",
    )
    parser.add_argument(
        "--all-books",
        action="store_true",
        help="Execute the selected mode across all books/*/config.yaml in the workspace.",
    )
    parser.add_argument(
        "--watermark",
        default=None,
        help="Buyer Social DRM watermark in 'Jane Reader|ORD-1042' format.",
    )
    parser.add_argument(
        "--bundle",
        action="store_true",
        help="Package built outputs and a SHA-256 manifest.json into a delivery ZIP bundle.",
    )
    parser.add_argument(
        "--lang",
        default="en",
        help="Target language code to package into the delivery bundle (default: en)",
    )

    args = parser.parse_args()
    watermark = WatermarkInfo.from_raw(args.watermark)

    if args.all_books:
        configs = sorted(Path("books").glob("*/config.yaml"))
        if not configs:
            print("[ERROR] No books/*/config.yaml files found.", file=sys.stderr)
            sys.exit(1)
    else:
        configs = [Path(args.config)]

    try:
        for cfg in configs:
            if not cfg.is_file():
                print(f"[ERROR] Configuration file not found: '{cfg}'", file=sys.stderr)
                sys.exit(1)

            run_pipeline(cfg, mode=args.mode, watermark=watermark)

            if args.bundle:
                book_dir = cfg.parent
                order = DeliveryOrder(
                    order_id=watermark.order_id if watermark else "PUBLISHER-BUILD",
                    customer_name=watermark.buyer_name if watermark else "Publisher",
                    customer_email="",
                    book_id=book_dir.name,
                    target_language=args.lang,
                )
                bundle_path = create_delivery_bundle(
                    order=order,
                    artifacts_dir=Path("out") / book_dir.name,
                    bundle_output_dir=Path("workspace/bundles"),
                )
                print(f"[BUNDLE] Created delivery package: {bundle_path}")

    except TypstSubsetError as err:
        print(f"\n[TYPST SUBSET SYNTAX ERROR] {err}", file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    main()
