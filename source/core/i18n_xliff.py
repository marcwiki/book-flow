"""Zero-dependency XLIFF 1.2 reader/writer for OmegaT and external CAT tools."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import xml.etree.ElementTree as ET

_XLIFF_NS = "urn:oasis:names:tc:xliff:document:1.2"


@dataclass(frozen=True)
class XliffUnit:
    segment_key: str
    source_text: str
    target_text: str | None = None
    state: str = "new"  # 'new', 'needs-review-translation', 'translated', 'final'


def write_xliff_file(
    units: list[XliffUnit],
    xliff_path: Path,
    source_lang: str,
    target_lang: str,
    original_filename: str,
) -> None:
    """
    Schreibt eine OmegaT-kompatible XLIFF 1.2 Datei für ein Kapitel.
    Bereits vorhandene Übersetzungen werden mit <target state="translated"> eingetragen.
    """
    xliff_path.parent.mkdir(parents=True, exist_ok=True)

    xliff_el = ET.Element(
        "xliff",
        {"version": "1.2", "xmlns": _XLIFF_NS},
    )
    file_el = ET.SubElement(
        xliff_el,
        "file",
        {
            "original": original_filename,
            "source-language": source_lang,
            "target-language": target_lang,
            "datatype": "plaintext",
        },
    )
    body_el = ET.SubElement(file_el, "body")

    for unit in units:
        tu_attrs = {"id": unit.segment_key}
        if unit.state in ("translated", "final") and unit.target_text:
            tu_attrs["approved"] = "yes"

        tu_el = ET.SubElement(body_el, "trans-unit", tu_attrs)

        src_el = ET.SubElement(tu_el, "source", {"xml:lang": source_lang})
        src_el.text = unit.source_text

        if unit.target_text:
            tgt_el = ET.SubElement(
                tu_el,
                "target",
                {"xml:lang": target_lang, "state": unit.state},
            )
            tgt_el.text = unit.target_text

    tree = ET.ElementTree(xliff_el)
    ET.indent(tree, space="  ")
    tree.write(xliff_path, encoding="utf-8", xml_declaration=True)


def read_xliff_file(xliff_path: Path) -> list[XliffUnit]:
    """
    Liest eine übersetzte XLIFF 1.2 Datei (z. B. aus OmegaT target/) wieder ein.
    Unterstützt sowohl Namespaced- als auch Non-Namespaced-XLIFF-Dateien.
    """
    if not xliff_path.exists():
        return []

    tree = ET.parse(xliff_path)
    root = tree.getroot()

    results: list[XliffUnit] = []
    # Matcht <trans-unit> unabhängig vom XML-Namespace
    for tu_el in root.iter():
        if not tu_el.tag.endswith("trans-unit"):
            continue

        seg_key = tu_el.attrib.get("id", "").strip()
        if not seg_key:
            continue

        src_text = ""
        tgt_text: str | None = None
        state = "translated" if tu_el.attrib.get("approved") == "yes" else "new"

        for child in tu_el:
            if child.tag.endswith("source"):
                src_text = "".join(child.itertext()).strip()
            elif child.tag.endswith("target"):
                raw_tgt = "".join(child.itertext()).strip()
                if raw_tgt:
                    tgt_text = raw_tgt
                if "state" in child.attrib:
                    state = child.attrib["state"]

        if src_text:
            results.append(
                XliffUnit(
                    segment_key=seg_key,
                    source_text=src_text,
                    target_text=tgt_text,
                    state=state,
                )
            )

    return results
