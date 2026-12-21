"""Windows SumatraPDF live preview helper."""

from __future__ import annotations

from pathlib import Path
import shutil
import subprocess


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
    Opens the PDF in SumatraPDF (or reloads an already-open window without stealing focus).
    Returns True if SumatraPDF was found and invoked, False otherwise.
    """
    exe = find_sumatra_executable()
    if not exe or not pdf_path.is_file():
        return False

    args = [str(exe)]
    if reuse_instance:
        args.append("-reuse-instance")
    args.append(str(pdf_path.resolve()))

    subprocess.Popen(
        args,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return True
