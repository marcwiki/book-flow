"""Publisher CLI: Multi-book batch production, Social DRM watermarks, and delivery bundles."""

from __future__ import annotations

from pathlib import Path
import sys

from source.core.build_bundle import create_delivery_bundle
from source.core.publishing import WatermarkInfo
from source.core.fulfillment import DeliveryOrder
from source.core.runner import run_pipeline
from .cli_common import (
    create_base_parser,
    resolve_config_path,
    resolve_workspace_root,
    run_cli_safe,
)


def main() -> None:
    """Entry point for the 'bookflow-publish' command-line tool."""
    parser = create_base_parser(
        description="Book-Flow Publisher CLI: Batch production, Social DRM watermarking, and delivery ZIP bundles.",
        default_mode="all",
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
        resolved_configs = [c.resolve() for c in configs]
    else:
        resolved_configs = [resolve_config_path(args.config)]

    def _run_batch() -> None:
        for cfg in resolved_configs:
            run_pipeline(cfg, mode=args.mode, watermark=watermark)

            if args.bundle:
                book_dir = cfg.parent
                workspace_root = resolve_workspace_root(cfg)
                order = DeliveryOrder(
                    order_id=watermark.order_id if watermark else "PUBLISHER-BUILD",
                    customer_name=watermark.buyer_name if watermark else "Publisher",
                    customer_email="",
                    book_id=book_dir.name,
                    target_language=args.lang,
                )
                bundle_path = create_delivery_bundle(
                    order=order,
                    artifacts_dir=workspace_root / "out" / book_dir.name,
                    bundle_output_dir=workspace_root / "workspace" / "bundles",
                )
                print(f"[BUNDLE] Created delivery package: {bundle_path}")

    run_cli_safe(_run_batch)


if __name__ == "__main__":
    main()
