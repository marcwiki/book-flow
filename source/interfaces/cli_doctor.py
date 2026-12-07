"""Environment diagnostic CLI to verify Python, PyYAML, Typst, and embedded assets."""

from __future__ import annotations

import platform
import shutil
import subprocess
import sys

from source.core.paths import DEFAULT_CSS_PATH, TYPST_LIB_DIR


def main() -> None:
    """Entry point for the 'bookflow-doctor' diagnostic command."""
    print(f"Book-Flow Environment Check ({platform.system()} {platform.release()})")
    print("-" * 55)
    all_ok = True

    # 1. Verify Python version
    py_ver = sys.version.split()[0]
    if sys.version_info >= (3, 11):
        print(f"[OK]     Python {py_ver}")
    else:
        print(f"[ERROR]  Python {py_ver} (Python 3.11 or newer is required)")
        all_ok = False

    # 2. Verify PyYAML dependency
    try:
        import yaml

        print(f"[OK]     PyYAML {yaml.__version__}")
    except ImportError:
        print("[ERROR]  PyYAML is not installed (pip install pyyaml)")
        all_ok = False

    # 3. Verify Typst CLI binary
    typst_path = shutil.which("typst")
    if typst_path:
        res = subprocess.run(["typst", "--version"], capture_output=True, text=True)
        ver = res.stdout.strip() if res.returncode == 0 else "unknown version"
        print(f"[OK]     {ver} ({typst_path})")
    else:
        print(
            "[ERROR]  'typst' not found on PATH "
            "(e.g. brew install typst / winget install Typst.Typst)"
        )
        all_ok = False

    # 4. Verify embedded package assets
    typ_files = list(TYPST_LIB_DIR.glob("*.typ")) if TYPST_LIB_DIR.is_dir() else []
    if typ_files and DEFAULT_CSS_PATH.is_file():
        print(
            f"[OK]     Package assets ({len(typ_files)} Typst libs + {DEFAULT_CSS_PATH.name})"
        )
    else:
        print(f"[ERROR]  Incomplete package assets under {TYPST_LIB_DIR.parent}")
        all_ok = False

    # 5. Check optional shop webhook server dependencies
    try:
        import fastapi
        import uvicorn  # noqa: F401

        print(f"[OK]     Server extra (FastAPI {fastapi.__version__}, Uvicorn)")
    except ImportError:
        print('[INFO]   Server extra not installed (optional: pip install ".[server]")')

    print("-" * 55)
    if all_ok:
        print("Status: Ready for bookflow-xlate and bookflow-publish.")
        sys.exit(0)
    else:
        print("Status: Please resolve the missing prerequisites above.")
        sys.exit(1)


if __name__ == "__main__":
    main()

