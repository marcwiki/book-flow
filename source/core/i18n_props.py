"""Reader and writer for Java-style UTF-8-BOM .properties translation files."""

from __future__ import annotations

from pathlib import Path
import re

from .models import (
    Block,
    CallBlock,
    HeadingBlock,
    LabeledBlock,
    ParagraphBlock,
)

_KEY_VAL_SPLIT = re.compile(r"(?<!\\)[=:]")
_PROP_UNESCAPE_RE = re.compile(r"\\(.)")
_PROP_ESCAPE_MAP = {"n": "\n", "t": "\t", "r": "\r"}


def escape_prop_key(key: str) -> str:
    """Escapes special delimiter characters (\\, :, =) inside .properties keys."""
    return key.replace("\\", "\\\\").replace(":", "\\:").replace("=", "\\=")


def unescape_prop_key(key: str) -> str:
    """Reverses .properties key escaping in a single pass."""
    return _PROP_UNESCAPE_RE.sub(r"\1", key)


def _unescape_prop_value(raw_val: str) -> str:
    """Unescapes Java .properties value sequences in a single pass."""
    return _PROP_UNESCAPE_RE.sub(
        lambda m: _PROP_ESCAPE_MAP.get(m.group(1), m.group(1)),
        raw_val.lstrip(),
    )

def write_properties(entries: list[tuple[str, str]], prop_path: Path) -> None:
    """Writes key-value pairs as a UTF-8-BOM .properties file for CAT tools."""
    lines: list[str] = []
    for key, text in entries:
        safe_key = escape_prop_key(key)
        # Preserve line breaks as \n while collapsing repeated spaces per line
        cleaned_lines = [" ".join(line.split()) for line in text.splitlines()]
        normalized = "\\n".join(cleaned_lines).replace("\\", "\\\\")
        normalized = normalized.replace("\\\\n", "\\n")
        lines.append(f"{safe_key}={normalized}")

    content = ("\n".join(lines) + "\n") if lines else ""
    prop_path.write_text(content, encoding="utf-8-sig")


def read_properties(prop_path: Path) -> dict[str, str]:
    """Reads a .properties file, supporting multi-line backslash continuations."""
    if not prop_path.exists():
        return {}

    raw_lines = prop_path.read_text(encoding="utf-8-sig").splitlines()
    logical_lines: list[str] = []
    buf = ""

    for line in raw_lines:
        stripped = line.lstrip()
        if not buf and (not stripped or stripped.startswith(("#", "!"))):
            continue
        if line.endswith("\\") and not line.endswith("\\\\"):
            buf += line[:-1]
        else:
            buf += line
            logical_lines.append(buf)
            buf = ""

    translations: dict[str, str] = {}
    for line in logical_lines:
        match = _KEY_VAL_SPLIT.search(line)
        if not match:
            continue
        idx = match.start()
        key = unescape_prop_key(line[:idx].strip())
        val = _unescape_prop_value(line[idx + 1 :])
        if val.strip():
            translations[key] = val

    return translations


def _collect_file_entries(blocks: list[Block]) -> list[tuple[str, str]]:
    """Collects all translatable segments from a parsed file in document order."""
    entries: list[tuple[str, str]] = []
    for block in blocks:
        if not isinstance(block, LabeledBlock) or block.label.startswith("_"):
            continue

        if isinstance(block, (HeadingBlock, ParagraphBlock)):
            entries.append((block.label, block.text))
        elif isinstance(block, CallBlock):
            for param_name, param_val in block.params.items():
                if not param_name.startswith("_"):
                    entries.append((f"{block.label}.{param_name}", param_val))
            if block.body is not None:
                entries.append((block.label, block.body.strip()))

    return entries


def export_all_properties(
    parsed_files: dict[str, list[Block]], i18n_source_dir: Path
) -> None:
    """Exports all extracted source segments as .properties files."""
    i18n_source_dir.mkdir(parents=True, exist_ok=True)
    total_entries, file_count = 0, 0

    for filename, blocks in parsed_files.items():
        entries = _collect_file_entries(blocks)
        prop_file = i18n_source_dir / f"{Path(filename).stem}.properties"

        if entries:
            write_properties(entries, prop_file)
            total_entries += len(entries)
            file_count += 1
        elif prop_file.exists():
            prop_file.unlink()

    print(
        f"[i18n] Wrote {total_entries} segments across {file_count} .properties files "
        f"into '{i18n_source_dir}'."
    )

def load_target_translations(
    i18n_target_dir: Path, stem: str, target_lang: str
) -> dict[str, str]:
    """Loads target translations for a file stem (supports stem_<lang>*.properties or stem.properties)."""
    matches = sorted(i18n_target_dir.glob(f"{stem}_{target_lang}*.properties"))
    prop_file = (
        matches[0] if matches else (i18n_target_dir / f"{stem}.properties")
    )
    raw_props = read_properties(prop_file)
    return {k: v.strip("\r\n").rstrip() for k, v in raw_props.items()}

