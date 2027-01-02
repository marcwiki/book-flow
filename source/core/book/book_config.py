from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any
from pydantic import BaseModel, ConfigDict, Field, model_validator
import yaml

if TYPE_CHECKING:
  from source.core.book.living_book import LivingBook
  from source.core.segmentation import SegmentationRule as CoreSegmentationRule


class ProjectSection(BaseModel):
  model_config = ConfigDict(extra="allow")

  book_prefix: str = "book"
  source_lang: str | None = None
  source_dir: str | None = None
  i18n_source_dir: str = "i18n/source"
  tm_db: str | None = None
  master_css: str | None = None

  @model_validator(mode="after")
  def _resolve_source_defaults(self) -> ProjectSection:
    if not self.source_lang and self.source_dir:
      if self.source_dir.startswith("src_"):
        self.source_lang = self.source_dir.removeprefix("src_")
    if not self.source_lang:
      raise ValueError(
          "lacking required field 'project.source_lang' (or"
          " 'project.source_dir: src_<lang>') in config.yaml."
      )
    if not self.source_dir:
      self.source_dir = f"src_{self.source_lang}"
    return self



class SegmentationRuleConfig(BaseModel):
  before: str
  after: str
  break_: bool = Field(alias="break")

  model_config = ConfigDict(populate_by_name=True)


class PodConfig(BaseModel):
  trim_width_mm: float = 148.0
  trim_height_mm: float = 210.0
  bleed_mm: float = 3.0
  paper_thickness_mm: float = 0.11
  cover_board_mm: float = 0.6


class TargetConfig(BaseModel):
  model_config = ConfigDict(extra="allow")

  lang: str
  i18n_target_dir: str | None = None
  bilingual_breakpoint: int | None = None
  pod: PodConfig | None = None
  outputs: dict[str, str] = Field(default_factory=dict)

class BookConfig(BaseModel):
  """Zentrales, validiertes Modell für die öffentliche Buch-Konfiguration (config.yaml)."""

  model_config = ConfigDict(extra="allow")

  book_id: str | None = None
  title: str | None = None
  subtitle: str = ""
  author: str | None = None
  description: str | None = None
  price_cents: int = 2900
  currency: str | None = None

  project: ProjectSection
  segmentation: dict[str, list[SegmentationRuleConfig]] = Field(
      default_factory=dict
  )
  pod: PodConfig = Field(default_factory=PodConfig)
  targets: list[TargetConfig] = Field(default_factory=list)
  outputs: dict[str, str] | None = None

  base_dir: Path | None = Field(default=None, exclude=True)

  def to_yaml_text(self) -> str:
    dumped = self.model_dump(by_alias=True, exclude_none=True)
    return yaml.safe_dump(dumped, sort_keys=False, allow_unicode=True)



  @property
  def source_lang(self) -> str:
    return self.project.source_lang  # type: ignore[return-value]

  @property
  def translation_targets(self) -> list[TargetConfig]:
    """Nur Targets, die echte Übersetzungen sind (nicht die Quellsprache)."""
    return [t for t in self.targets if t.lang != self.source_lang]

  @property
  def target_langs(self) -> list[str]:
    """Alle Zielsprachen für Übersetzungs-Sessions."""
    return [t.lang for t in self.translation_targets]

  def get_target(self, lang: str | None = None) -> TargetConfig:
    candidates = self.translation_targets
    if not candidates:
      raise ValueError(
          f"Keine Übersetzungs-Targets neben '{self.source_lang}' konfiguriert."
      )
    if lang is None:
      if len(candidates) == 1:
        return candidates[0]
      raise ValueError(
          f"Mehrere Übersetzungs-Targets ({self.target_langs}), bitte 'lang'"
          " explizit angeben."
      )
    for t in candidates:
      if t.lang == lang:
        return t
    raise KeyError(
        f"Target '{lang}' nicht gefunden (verfügbar: {self.target_langs})."
    )

  def rules_for(self, lang: str | None = None) -> list[SegmentationRuleConfig]:
    return self.segmentation.get(lang or self.source_lang, [])

  def core_segmentation_rules(
      self, lang: str | None = None
  ) -> list[CoreSegmentationRule] | None:
    """Konvertiert die Regeln in `source.core.segmentation.SegmentationRule`-Instanzen."""
    from source.core.segmentation import SegmentationRule

    raw_rules = self.rules_for(lang)
    if not raw_rules:
      return None
    return [
        SegmentationRule.from_dict(
            {"before": r.before, "after": r.after, "break": r.break_}
        )
        for r in raw_rules
    ]

  @classmethod
  def from_yaml_text(
      cls, text: str, *, base_dir: Path | None = None
  ) -> BookConfig:
    raw: dict[str, Any] = yaml.safe_load(text) or {}
    return cls.model_validate({**raw, "base_dir": base_dir})

  @classmethod
  def from_file(cls, path: Path) -> BookConfig:
    return cls.from_yaml_text(
        path.read_text(encoding="utf-8"), base_dir=path.parent
    )

  @classmethod
  def from_book(cls, book: LivingBook) -> BookConfig | None:
    """Lädt BookConfig aus dem LivingBook-Workspace (gibt None zurück, falls keine config.yaml existiert)."""
    cfg_path = book.workspace_dir / "config.yaml"
    if not cfg_path.is_file():
      return None
    return cls.from_yaml_text(
        book.read_text("config.yaml"), base_dir=book.workspace_dir
    )
