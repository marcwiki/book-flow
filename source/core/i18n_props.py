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


def escape_prop_key(key: str) -> str:
  """Escaped Sonderzeichen (\\, :, =) in .properties-Schlüsseln."""
  return key.replace("\\", "\\\\").replace(":", "\\:").replace("=", "\\=")


def unescape_prop_key(key: str) -> str:
  """Macht das Escaping von .properties-Schlüsseln rückgängig."""
  return key.replace("\\:", ":").replace("\\=", "=").replace("\\\\", "\\")


def write_properties(entries: list[tuple[str, str]], prop_path: Path) -> None:
  """Schreibt Key-Value-Paare als UTF-8-BOM .properties-Datei für Übersetzer."""
  lines: list[str] = []
  for key, text in entries:
    safe_key = escape_prop_key(key)
    # Zeilenumbrüche als \n erhalten, mehrfache Leerzeichen pro Zeile bereinigen
    cleaned_lines = [" ".join(line.split()) for line in text.splitlines()]
    normalized = "\\n".join(cleaned_lines).replace("\\", "\\\\")
    # Korrektur: das soeben erzeugte \\n wieder zu \n machen
    normalized = normalized.replace("\\\\n", "\\n")
    lines.append(f"{safe_key}={normalized}")

  content = ("\n".join(lines) + "\n") if lines else ""
  prop_path.write_text(content, encoding="utf-8-sig")


def read_properties(prop_path: Path) -> dict[str, str]:
  """Liest eine .properties-Datei (inkl. mehrzeiliger \\-Fortsetzungen) ein."""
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
    val = (
        line[idx + 1 :]
        .lstrip()
        .replace("\\n", "\n")
        .replace("\\t", "\t")
        .replace("\\:", ":")
        .replace("\\=", "=")
        .replace("\\\\", "\\")
    )
    if val.strip():
      translations[key] = val

  return translations


def _collect_file_entries(blocks: list[Block]) -> list[tuple[str, str]]:
  """Sammelt alle übersetzbaren Texte einer Datei in stabiler Reihenfolge."""
  entries: list[tuple[str, str]] = []
  for b in blocks:
    if not isinstance(b, LabeledBlock) or b.label.startswith("_"):
      continue

    if isinstance(b, (HeadingBlock, ParagraphBlock)):
      entries.append((b.label, b.text))
    elif isinstance(b, CallBlock):
      for p_name, p_val in b.params.items():
        if not p_name.startswith("_"):
          entries.append((f"{b.label}.{p_name}", p_val))
      if b.body is not None:
        entries.append((b.label, b.body.strip()))

  return entries


def export_all_properties(
    parsed_files: dict[str, list[Block]], i18n_source_dir: Path
) -> None:
  """Exportiert alle extrahierten Texte als .properties-Dateien."""
  i18n_source_dir.mkdir(parents=True, exist_ok=True)
  total, count = 0, 0

  for filename, blocks in parsed_files.items():
    entries = _collect_file_entries(blocks)
    prop_file = i18n_source_dir / f"{Path(filename).stem}.properties"

    if entries:
      write_properties(entries, prop_file)
      total += len(entries)
      count += 1
    elif prop_file.exists():
      prop_file.unlink()

  print(
      f"[i18n] {total} Einträge in {count} .properties-Dateien nach"
      f" '{i18n_source_dir}' geschrieben."
  )


def load_target_translations(
    i18n_target_dir: Path, stem: str, target_lang: str
) -> dict[str, str]:
  """Lädt die Übersetzungsdatei für einen Dateistamm (unterstützt stem_de*.properties oder stem.properties)."""
  matches = sorted(i18n_target_dir.glob(f"{stem}_{target_lang}*.properties"))
  prop_file = (
      matches[0] if matches else (i18n_target_dir / f"{stem}.properties")
  )
  return read_properties(prop_file)
