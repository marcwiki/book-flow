"""Shared CLI argument definitions, path helpers, and error handling for Book-Flow."""

from __future__ import annotations

import argparse
from collections.abc import Callable
from pathlib import Path
import sys

from source.core.publishing import TypstSubsetError


def create_base_parser(description: str, default_mode: str) -> argparse.ArgumentParser:
    """Creates an ArgumentParser pre-configured with standard 'mode' and 'config' arguments."""
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument(
        "mode",
        nargs="?",
        default=default_mode,
        choices=["extract", "build", "all", "migrate"],
        help=f"Pipeline mode to execute (default: {default_mode})",
    )
    parser.add_argument(
        "config",
        nargs="?",
        default="books/manual_/config.yaml",
        help="Path to the book config.yaml file (default: books/manual_/config.yaml)",
    )
    return parser


def resolve_config_path(raw_path: str | Path) -> Path:
    """Validates that a config.yaml exists and returns its resolved Path."""
    cfg = Path(raw_path).resolve()
    if not cfg.is_file():
        print(f"[ERROR] Configuration file not found: '{raw_path}'", file=sys.stderr)
        sys.exit(1)
    return cfg


def resolve_workspace_root(config_path: Path) -> Path:
    """Derives the project/workspace root from '<root>/books/<book_id>/config.yaml'."""
    return config_path.resolve().parent.parent.parent


def run_cli_safe(fn: Callable[[], None]) -> None:
    """Executes a CLI action and formats TypstSubsetError cleanly with exit code 2."""
    try:
        fn()
    except TypstSubsetError as err:
        print(f"\n[TYPST SUBSET SYNTAX ERROR] {err}", file=sys.stderr)
        sys.exit(2)
