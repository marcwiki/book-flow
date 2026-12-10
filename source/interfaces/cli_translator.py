"""Translator CLI: Typst subset linting, string extraction, and local multi-format builds."""

from __future__ import annotations

from source.core.runner import run_pipeline
from .cli_common import create_base_parser, resolve_config_path, run_cli_safe

def main() -> None:
    """Entry point for the 'bookflow-xlate' command-line tool."""
    parser = create_base_parser(
        description="Book-Flow Translator CLI: Typst subset linting, .properties extraction, and local build.",
        default_mode="build",
    )
    args = parser.parse_args()
    cfg = resolve_config_path(args.config)
    run_cli_safe(lambda: run_pipeline(cfg, mode=args.mode, watermark=None))

if __name__ == "__main__":
    main()
