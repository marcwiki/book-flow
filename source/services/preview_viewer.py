"""Cross-platform live PDF preview helper (SumatraPDF on Windows, Skim/Preview on macOS, Zathura/Evince/Okular on Linux)."""

from __future__ import annotations

from pathlib import Path
import shutil
import subprocess
import sys


def find_sumatra_executable() -> Path | None:
    """Finds SumatraPDF.exe in PATH or standard Windows install locations."""
    in_path = shutil.which("SumatraPDF") or shutil.which("SumatraPDF.exe")
    if in_path:
        return Path(in_path)

    candidates = [
        Path.home() / "AppData" / "Local" / "SumatraPDF" / "SumatraPDF.exe",
        Path("C:/Program Files/SumatraPDF/SumatraPDF.exe"),
        Path("C:/Program Files (x86)/SumatraPDF/SumatraPDF.exe"),
    ]
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


def open_or_refresh_pdf(pdf_path: Path, reuse_instance: bool = True) -> bool:
    """
    Opens or reloads the PDF in an auto-refreshing viewer without blocking the TUI:
    - Windows: SumatraPDF (`-reuse-instance`)
    - macOS: Skim (`open -a Skim`) or default Preview (`open`)
    - Linux: zathura, okular, evince, or xdg-open
    """
    if not pdf_path.is_file():
        return False

    resolved = str(pdf_path.resolve())
    args: list[str] | None = None

    if sys.platform.startswith("win"):
        exe = find_sumatra_executable()
        if not exe:
            return False
        args = [str(exe)]
        if reuse_instance:
            args.append("-reuse-instance")
        args.append(resolved)
    elif sys.platform == "darwin":
        if Path("/Applications/Skim.app").exists() or (Path.home() / "Applications" / "Skim.app").exists():
            args = ["open", "-g", "-a", "Skim", resolved]
        elif shutil.which("open"):
            args = ["open", "-g", resolved]
    else:
        for viewer in ("zathura", "okular", "evince", "mupdf", "xdg-open"):
            found = shutil.which(viewer)
            if found:
                args = [found, resolved]
                break

    if not args:
        return False

    subprocess.Popen(
        args,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return True
