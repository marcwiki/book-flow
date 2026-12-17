"""Print-on-Demand (PoD) interior bleed and dynamic spine cover generator."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import subprocess

from pypdf import PdfReader


@dataclass(frozen=True)
class PodDimensions:
    """Physical trim and paper specifications for a PoD book edition."""

    trim_width_mm: float = 148.0      # A5 width
    trim_height_mm: float = 210.0     # A5 height
    bleed_mm: float = 3.0             # Standard 3mm bleed for Gelato & Lulu
    paper_thickness_mm: float = 0.11  # ~100gsm uncoated paper (~0.10-0.11mm/sheet)
    cover_board_mm: float = 0.6       # Softcover card + crease allowance


def count_pdf_pages(pdf_path: Path) -> int:
    """Returns the exact page count of a compiled PDF file."""
    reader = PdfReader(str(pdf_path))
    return len(reader.pages)


def calculate_spine_width_mm(page_count: int, dims: PodDimensions) -> float:
    """Calculates spine width in mm from page count (2 pages per physical sheet)."""
    if page_count < 2:
        raise ValueError(f"PoD interior must have at least 2 pages, got {page_count}.")
    sheets = (page_count + 1) // 2
    spine = (sheets * dims.paper_thickness_mm) + dims.cover_board_mm
    return round(spine, 2)


def build_pod_cover(
    cover_typ_template: Path,
    interior_pdf: Path,
    output_cover_pdf: Path,
    *,
    title: str,
    subtitle: str = "",
    author: str = "",
    blurb: str = "",
    isbn: str = "",
    dims: PodDimensions = PodDimensions(),
    typst_root: Path | None = None,
) -> tuple[int, float]:
    """Compiles a print-ready full-wrap cover PDF with dynamic spine width."""
    page_count = count_pdf_pages(interior_pdf)
    spine_mm = calculate_spine_width_mm(page_count, dims)

    output_cover_pdf.parent.mkdir(parents=True, exist_ok=True)

    cmd = [
        "typst",
        "compile",
        str(cover_typ_template),
        str(output_cover_pdf),
        "--input", f"trim_w={dims.trim_width_mm}",
        "--input", f"trim_h={dims.trim_height_mm}",
        "--input", f"bleed={dims.bleed_mm}",
        "--input", f"spine={spine_mm}",
        "--input", f"title={title}",
        "--input", f"subtitle={subtitle}",
        "--input", f"author={author}",
        "--input", f"blurb={blurb}",
        "--input", f"isbn={isbn}",
    ]
    if typst_root is not None:
        cmd.extend(["--root", str(typst_root)])

    result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", timeout=60)
    if result.returncode != 0:
        raise RuntimeError(
            f"Typst cover compilation failed:\n{result.stderr}"
        )
    return page_count, spine_mm


