"""Translator CLI: Typst subset linting, string extraction, and local multi-format builds."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

from source.core.models import TypstSubsetError
from source.core.runner import run_pipeline


def main() -> None:
    """Entry point for the 'bookflow-xlate' command-line tool."""
    parser = argparse.ArgumentParser(
        description="Book-Flow Translator CLI: Typst subset linting, .properties extraction, and local build."
    )
    parser.add_argument(
        "mode",
        nargs="?",
        default="build",
        choices=["extract", "build", "all"],
        help="Pipeline mode to execute (default: build)",
    )
    parser.add_argument(
        "config",
        nargs="?",
        default="books/manual/config.yaml",
        help="Path to the book config.yaml file (default: books/manual/config.yaml)",
    )

    args = parser.parse_args()
    cfg = Path(args.config)

    if not cfg.is_file():
        print(f"[ERROR] Configuration file not found: '{cfg}'", file=sys.stderr)
        sys.exit(1)

    try:
        run_pipeline(cfg, mode=args.mode, watermark=None)
    except TypstSubsetError as err:
        print(f"\n[TYPST SUBSET SYNTAX ERROR] {err}", file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    main()
