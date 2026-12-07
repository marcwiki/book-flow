import argparse
import sys
from pathlib import Path

from source.core.build_bundle import create_delivery_bundle
from source.core.models import TypstSubsetError, WatermarkInfo, DeliveryOrder
from source.core.runner import run_pipeline


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Verleger-CLI: Batch-Produktion, Wasserzeichen & Auslieferungs-Bundles."
    )
    parser.add_argument(
        "mode",
        nargs="?",
        default="all",
        choices=["extract", "build", "all"],
        help="Ausführungsmodus (Standard: all)",
    )
    parser.add_argument(
        "config",
        nargs="?",
        default="books/buch_1/config.yaml",
        help="Pfad zur Buch-config.yaml (Standard: books/buch_1/config.yaml)",
    )
    parser.add_argument(
        "--all-books",
        action="store_true",
        help="Führt den Modus für alle books/*/config.yaml im Projekt aus.",
    )
    parser.add_argument(
        "--watermark",
        default=None,
        help="Käufer-Wasserzeichen im Format 'Max Mustermann|ORD-1042'",
    )
    parser.add_argument(
        "--bundle",
        action="store_true",
        help="Erstellt zusätzlich ein auslieferungsfertiges ZIP-Bundle inkl. manifest.json.",
    )
    parser.add_argument(
        "--lang",
        default="de",
        help="Zielsprache für das Bundle-Manifest (Standard: de)",
    )

    args = parser.parse_args()
    watermark = WatermarkInfo.from_raw(args.watermark)

    if args.all_books:
        configs = sorted(Path("books").glob("*/config.yaml"))
        if not configs:
            print("[FEHLER] Keine books/*/config.yaml gefunden.", file=sys.stderr)
            sys.exit(1)
    else:
        configs = [Path(args.config)]

    try:
        for cfg in configs:
            if not cfg.is_file():
                print(f"[FEHLER] Konfigurationsdatei nicht gefunden: '{cfg}'", file=sys.stderr)
                sys.exit(1)

            run_pipeline(cfg, mode=args.mode, watermark=watermark)

            if args.bundle:
                book_dir = cfg.parent
                order = DeliveryOrder(
                    order_id=watermark.order_id if watermark else "PUBLISHER-BUILD",
                    customer_name=watermark.buyer_name if watermark else "Verlag",
                    customer_email="",
                    book_id=book_dir.name,
                    target_language=args.lang,
                )
                bundle_path = create_delivery_bundle(
                    order=order,
                    artifacts_dir=Path("out") / book_dir.name,
                    bundle_output_dir=Path("workspace/bundles"),
                )
                print(f"[BUNDLE] Auslieferungspaket erstellt: {bundle_path}")


    except TypstSubsetError as err:
        print(f"\n[TYPST-Book-Flow-SUBSET SYNTAX ERROR] {err}", file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    main()
