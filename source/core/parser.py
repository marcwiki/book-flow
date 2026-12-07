from pathlib import Path
import re

from .models import (
    Block,
    CallBlock,
    HeadingBlock,
    LabeledBlock,
    ParagraphBlock,
    RawBlock,
    TypstSubsetError,
)

IGNORED_FUNCS = {
    "v",
    "h",
    "show",
    "set",
    "pagebreak",
    "colbreak",
    "import",
    "include",
}

OUTLINE_FUNCS = {
    "layout-main-toc",
    "layout-commentary-toc",
    "section-outline",
    "layout-sub-toc",
}

_LABEL_PATTERN = re.compile(r"<([a-zA-Z0-9_.:-]+)>")
_TRAILING_LABEL_PATTERN = re.compile(r"\s*<([a-zA-Z0-9_.:-]+)>\s*$")
_FUNC_PATTERN = re.compile(r"^#([a-zA-Z_][a-zA-Z0-9_-]*)")
_HEADING_PATTERN = re.compile(r"^(=+)\s+(.+)$")
_ARG_PATTERN = re.compile(r'([a-zA-Z_][a-zA-Z0-9_-]*)\s*:\s*"((?:\\.|[^"\\])*)"')


def parse_args(arg_str: str) -> dict[str, str]:
  """Extrahiert benannte String-Parameter (key: "value") aus einer Typst-Argumentliste."""
  return {m.group(1): m.group(2) for m in _ARG_PATTERN.finditer(arg_str)}


def find_balanced(
    text: str, start: int, open_ch: str, close_ch: str
) -> tuple[str, int]:
  """Findet den Inhalt zwischen balancierten Klammern (ignoriert Klammern in Strings)."""
  if start >= len(text) or text[start] != open_ch:
    raise TypstSubsetError(f"Erwartete '{open_ch}' an Position {start}")

  depth = 0
  in_string = False
  for i in range(start, len(text)):
    ch = text[i]
    if ch == '"' and (i == 0 or text[i - 1] != "\\"):
      in_string = not in_string
    elif not in_string:
      if ch == open_ch:
        depth += 1
      elif ch == close_ch:
        depth -= 1
        if depth == 0:
          return text[start + 1 : i], i + 1

  raise TypstSubsetError(
      f"Unbalancierte Klammer '{open_ch}' ab Position {start}"
  )


def _split_into_chunks(source: str) -> list[str]:
  """Zerlegt Typst-Quelltext an Leerzeilen oder nach abschließenden <labels> (außerhalb von [...] Blöcken) in Chunks."""
  chunks: list[str] = []
  current: list[str] = []
  bracket_depth = 0

  for line in source.splitlines():
    stripped = line.strip()
    if stripped.startswith("//") and bracket_depth == 0:
      if current:
        chunks.append("\n".join(current))
        current = []
      chunks.append(line)
      continue

    bracket_depth += line.count("[") - line.count("]")
    if not stripped and bracket_depth == 0:
      if current:
        chunks.append("\n".join(current))
        current = []
    else:
      current.append(line)
      # Wenn der Block geschlossen ist und die Zeile mit einem <label> endet, Chunk direkt abschliessen
      if bracket_depth == 0 and _TRAILING_LABEL_PATTERN.search(stripped):
        chunks.append("\n".join(current))
        current = []

  if current:
    chunks.append("\n".join(current))
  return chunks

def _validate_single_top_label(stripped: str, filename: str) -> None:
  """Stellt sicher, dass ein Block höchstens ein Top-Level-Label besitzt."""
  top_labels: list[str] = []
  paren_depth = 0
  in_str = False
  in_code = False
  i = 0

  while i < len(stripped):
    ch = stripped[i]
    if ch == "`" and not in_str:
      in_code = not in_code
    elif not in_code:
      if ch == '"' and (i == 0 or stripped[i - 1] != "\\"):
        in_str = not in_str
      elif not in_str:
        if ch == "(":
          paren_depth += 1
        elif ch == ")":
          paren_depth = max(0, paren_depth - 1)
        elif ch == "<" and paren_depth == 0:
          m = _LABEL_PATTERN.match(stripped[i:])
          if m:
            top_labels.append(m.group(1))
            i += m.end()
            continue
    i += 1

  if len(top_labels) > 1:
    raise TypstSubsetError(
        f"[{filename}] Multiple Labels ({', '.join(top_labels)}) in one"
        f" Block:\n{stripped}"
    )


def _extract_func_parts(
    text: str, func_end: int, label: str, filename: str
) -> tuple[dict[str, str], str | None]:
  """Extrahiert Argumente (...) und optionalen Content-Body [...] eines Funktionsaufrufs."""
  pos = func_end
  args_raw = ""
  if pos < len(text) and text[pos] == "(":
    args_raw, pos = find_balanced(text, pos, "(", ")")

  content_body: str | None = None
  rest = text[pos:].lstrip()

  if rest.startswith("["):
    content_body, end_pos = find_balanced(rest, 0, "[", "]")
    if rest[end_pos:].strip():
      raise TypstSubsetError(
          f"[{filename}] Unerwarteter Text nach Content-Block in <{label}>"
      )
  elif rest:
    raise TypstSubsetError(
        f"[{filename}] Unerlaubte Syntax in Funktionsaufruf <{label}>: {rest}"
    )

  return parse_args(args_raw), content_body


def parse_document(source: str, filename: str = "") -> list[Block]:
  """Parst einen einzelnen Typst-Text in eine Liste von AST-Blöcken."""
  blocks: list[Block] = []

  for chunk in _split_into_chunks(source):
    stripped = chunk.strip()

    # 1. Leer- und Kommentarblöcke
    if not stripped or all(
        line.strip().startswith("//") for line in stripped.splitlines()
    ):
      blocks.append(RawBlock(raw=chunk))
      continue

    _validate_single_top_label(stripped, filename)

    func_match = _FUNC_PATTERN.match(stripped)
    if func_match and func_match.group(1) in IGNORED_FUNCS:
      blocks.append(RawBlock(raw=chunk))
      continue

    label_match = _TRAILING_LABEL_PATTERN.search(stripped)

    # 2. Funktionsaufrufe ohne Label (Outline-Makros oder rein technische Calls mit _-Parametern)
    if not label_match and func_match:
      func_name = func_match.group(1)
      params, body = _extract_func_parts(
          stripped, func_match.end(), func_name, filename
      )

      if func_name in OUTLINE_FUNCS:
        blocks.append(
            CallBlock(
                raw=chunk,
                func=func_name,
                label=f"_outline_{filename}_{len(blocks)}",
                params=params,
                body=body,
            )
        )
        continue

      if body is None and not any(not k.startswith("_") for k in params):
        blocks.append(RawBlock(raw=chunk))
        continue

    if not label_match:
      raise TypstSubsetError(
          f"[{filename}] Missing Mandatory Label in Block:\n{stripped}"
      )

    label = label_match.group(1)
    body_without_label = stripped[: label_match.start()].rstrip()

    # 3. Überschriften (=, ==, ...)
    heading_match = _HEADING_PATTERN.match(body_without_label)
    if heading_match:
      blocks.append(
          HeadingBlock(
              raw=chunk,
              level=len(heading_match.group(1)),
              label=label,
              text=heading_match.group(2).strip(),
          )
      )
      continue

    # 4. Funktionsaufrufe mit Label (#func(...) [...] <label>)
    if func_match:
      func_name = func_match.group(1)
      params, content_body = _extract_func_parts(
          body_without_label, func_match.end(), label, filename
      )
      blocks.append(
          CallBlock(
              raw=chunk,
              func=func_name,
              label=label,
              params=params,
              body=content_body,
          )
      )
      continue

    # 5. Regulärer Absatz
    blocks.append(
        ParagraphBlock(raw=chunk, label=label, text=body_without_label)
    )

  return blocks


def parse_folder(folder: Path) -> dict[str, list[Block]]:
  """Parst alle .typ-Dateien eines Ordners und prüft globale Label-Eindeutigkeit."""
  all_files = sorted(folder.glob("*.typ"))
  typst_files = sorted(all_files, key=lambda p: (p.name != "main.typ", p.name))

  parsed_files: dict[str, list[Block]] = {}
  seen_labels: dict[str, str] = {}

  for file_path in typst_files:
    blocks = parse_document(
        file_path.read_text(encoding="utf-8"), filename=file_path.name
    )
    for b in blocks:
      if isinstance(b, LabeledBlock):
        if b.label in seen_labels:
          raise TypstSubsetError(
              f"Doppeltes Label <{b.label}> in '{file_path.name}' "
              f"(bereits in '{seen_labels[b.label]}')"
          )
        seen_labels[b.label] = file_path.name
    parsed_files[file_path.name] = blocks

  return parsed_files

