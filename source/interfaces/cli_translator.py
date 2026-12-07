import argparse
import sys
from pathlib import Path

from source.core.models import TypstSubsetError
from source.core.runner import run_pipeline


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Übersetzer-CLI: Typst-Linting, Text-Extraktion & lokaler Build."
    )
    parser.add_argument(
        "mode",
        nargs="?",
        default="build",
        choices=["extract", "build", "all"],
        help="Ausführungsmodus (Standard: build)",
    )
    parser.add_argument(
        "config",
        nargs="?",
        default="books/buch_1/config.yaml",
        help="Pfad zur Buch-config.yaml (Standard: books/buch_1/config.yaml)",
    )

    args = parser.parse_args()
    cfg = Path(args.config)

    if not cfg.is_file():
        print(f"[FEHLER] Konfigurationsdatei nicht gefunden: '{cfg}'", file=sys.stderr)
        sys.exit(1)

    try:
        run_pipeline(cfg, mode=args.mode, watermark=None)
    except TypstSubsetError as err:
        print(f"\n[TYPST-Book-Flow-SUBSET SYNTAX ERROR] {err}", file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    main()
