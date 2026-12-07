from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from pathlib import Path


# =========================================================
# 1. EXCEPTIONS
# =========================================================
class TypstSubsetError(Exception):
  """Wird geworfen, wenn ein Typst-Konstrukt außerhalb des unterstützten Subsets liegt."""


# =========================================================
# 2. AST-BLÖCKE (Parser-Ausgabe)
# =========================================================
@dataclass(frozen=True)
class Block:
  raw: str


@dataclass(frozen=True)
class RawBlock(Block):
  """Unveränderter Typst-Block (z. B. Imports, Setup, Kommentare)."""


@dataclass(frozen=True)
class LabeledBlock(Block):
  """Basisklasse für alle Blöcke, die ein <label> besitzen und übersetzbar sind."""
  label: str

  @property
  def css_classes(self) -> list[str]:
    """Extrahiert optionale ':cl-...' Marker aus dem Label (z. B. ['numbered', 'comment'])."""
    parts = self.label.split(":")
    return [p.removeprefix("cl-") for p in parts[1:] if p.startswith("cl-")]


@dataclass(frozen=True)
class HeadingBlock(LabeledBlock):
  level: int  # 1, 2, 3, ... (bereits vom Parser aus '=' gezählt)
  text: str


@dataclass(frozen=True)
class ParagraphBlock(LabeledBlock):
  text: str


@dataclass(frozen=True)
class CallBlock(LabeledBlock):
  func: str
  params: dict[str, str] = field(default_factory=dict)
  body: str | None = None


# =========================================================
# 3. STRUKTUR- & RENDER-MODELLE
# =========================================================
@dataclass
class TocEntry:
  file_stem: str  # z. B. "01_00_part_one"
  label: str      # z. B. "h2-id-1:cl-numbered"
  level: int      # 1, 2, 3, ...
  title: str      # Übersetzter Überschriftentext
  teaser: str = ""
  number: str = ""


OUTLINE_FUNCS = frozenset({
    "layout-main-toc",
    "layout-commentary-toc",
    "section-outline",
    "layout-sub-toc",
})

@dataclass
class DocNode:
  """Hierarchischer Knoten für den Obsidian-Dokumentenbaum (0 = Root, 1..5 = H1..H5)."""
  level: int
  title: str
  label: str
  source_filename: str = ""
  stem: str = ""
  own_blocks: list[Block] = field(default_factory=list)
  children: list[DocNode] = field(default_factory=list)

  @property
  def is_moc(self) -> bool:
    """True, wenn der Knoten Unterkapitel hat, ein Inhaltsverzeichnis rendert oder ':moc' trägt."""
    if self.children or ":moc" in self.label:
      return True
    return any(
        isinstance(b, CallBlock) and b.func in OUTLINE_FUNCS
        for b in self.own_blocks
    )



@dataclass(frozen=True)
class WatermarkInfo:
  """Optionale Personalisierung für den späteren Online-Shop-Export."""
  buyer_name: str
  order_id: str
  fingerprint: str

  @classmethod
  def from_raw(cls, raw: str | None) -> "WatermarkInfo | None":
    """Erwartet 'Käufername|Bestellnummer' und erzeugt daraus WatermarkInfo."""
    if not raw:
      return None
    buyer, _, order_id = raw.partition("|")
    buyer = buyer.strip() or "Unbekannt"
    order_id = order_id.strip() or "LOCAL-TEST"
    fp = hashlib.sha256(f"{order_id}:{buyer}".encode("utf-8")).hexdigest()[:12].upper()
    return cls(buyer_name=buyer, order_id=order_id, fingerprint=fp)

@dataclass
class DeliveryOrder:
    order_id: str
    customer_name: str
    customer_email: str
    book_id: str
    target_language: str

    def to_watermark(self) -> WatermarkInfo:
        wm = WatermarkInfo.from_raw(f"{self.customer_name}|{self.order_id}")
        assert wm is not None
        return wm

@dataclass
class RenderContext:
  lang: str
  translations: dict[str, str] = field(default_factory=dict)
  meta: dict[str, str] = field(default_factory=dict)
  toc_entries: list[TocEntry] = field(default_factory=list)
  label_to_target: dict[str, str] | None = None
  css_class: str = "book-pdf-look"
  stylesheet: str = "styles.css"
  watermark: WatermarkInfo | None = None
  html_ext: str = ".html"
  toc_tag: str = "nav" # "nav" only for HTML5,  "div" für EPUB

  def text_for(self, label: str, fallback: str) -> str:
    """Gibt die Übersetzung für ein Label zurück oder fällt auf den Originaltext zurück."""
    return self.translations.get(label, fallback)

  def heading_number_for(self, label: str) -> str | None:
    """Sucht die Kapitelnummer für ein Überschriften-Label aus toc_entries."""
    for entry in self.toc_entries:
      if entry.label == label and entry.number:
        return entry.number
    return None

  def resolve_call_params(self, block: CallBlock) -> dict[str, str]:
    """Löst alle übersetzbaren Parameter eines CallBlocks auf (ignoriert '_' Präfixe)."""
    return {
        k: (v if k.startswith("_") else self.text_for(f"{block.label}.{k}", v))
        for k, v in block.params.items()
    }
