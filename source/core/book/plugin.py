"""Vertical `FeaturePlugin` bundling the Book-Flow publishing domain."""

from __future__ import annotations

from pathlib import Path
import re
from typing import Any

from source.core.book.book_config import BookConfig
from source.core.book.container import BookContainer
from source.core.book.living_book import LivingBook
from source.core.book.policy import BookPermissionPolicy
from source.core.container import (
    ContainerRuntime,
    FeaturePlugin,
    PanelContribution,
)
from source.interfaces.gui.panels.author_panel import build_author_panel
from source.interfaces.gui.panels.review_panel import build_review_panel
from source.interfaces.gui.panels.translator_panel import build_translator_panel
from source.interfaces.ui_i18n import t
from source.services.author_session import AuthorSession
from source.services.review_session import ReviewSession
from source.services.translator_session import TranslatorSession


class BookContainerFactory:
    """Implements `ContainerFactoryProtocol` for `.book` archives."""

    archive_ext: str = ".book"

    def create(
        self,
        title: str,
        *,
        out_dir: Path,
        originator_name: str,
        originator_email: str,
        options: dict[str, Any] | None = None,
    ) -> Path:
        opts = options or {}
        slug = re.sub(r"[^a-z0-9]+", "_", title.lower()).strip("_") or "new_book"
        target_path = Path(out_dir) / f"{slug}{self.archive_ext}"
        source_lang = str(opts.get("source_lang", "de"))
        return BookContainer.create_new_book(
            title,
            out_path=target_path,
            originator_name=originator_name,
            originator_email=originator_email,
            source_lang=source_lang,
        )


def build_book_plugin(
    *,
    tm_db_path: Path,
    source_lang: str | None = None,
    target_lang: str | None = None,
) -> FeaturePlugin:
    """Builds the vertical Book-Flow plugin (Policy, Config Validator, Factory, and 3 Studio Panels)."""

    def _as_living_book(runtime: ContainerRuntime) -> LivingBook:
        if isinstance(runtime, LivingBook):
            return runtime
        raise TypeError(f"BookPlugin requires a LivingBook runtime, got {type(runtime).__name__}.")

    author_contrib = PanelContribution(
        panel_id="author",
        label=t("tab_author"),
        icon="edit_note",
        required_roles=("originator", "author"),
        session_factory=lambda rt: AuthorSession(_as_living_book(rt), lang=source_lang),
        ui_builder=build_author_panel,
    )

    translator_contrib = PanelContribution(
        panel_id="translator",
        label=t("tab_translator"),
        icon="translate",
        required_roles=("originator", "translator"),
        session_factory=lambda rt: TranslatorSession(
            _as_living_book(rt),
            tm_db_path,
            source_lang=source_lang,
            target_lang=target_lang,
        ),
        ui_builder=build_translator_panel,
    )

    review_contrib = PanelContribution(
        panel_id="lector",
        label=t("tab_lector"),
        icon="rate_review",
        required_roles=("originator", "author", "source_editor", "translator", "translation_editor"),
        session_factory=lambda rt: ReviewSession(
            _as_living_book(rt),
            source_lang=source_lang or "de",
            target_lang=target_lang or "en",
        ),
        ui_builder=build_review_panel,
    )

    return FeaturePlugin(
        plugin_id="bookflow.publishing",
        policy=BookPermissionPolicy(),
        config_validator=BookConfig.from_yaml_text,
        container_factory=BookContainerFactory(),
        panels=(author_contrib, translator_contrib, review_contrib),
    )

def create_book_plugin_entrypoint(**kwargs: Any) -> FeaturePlugin:
    archive_path = kwargs.get("archive_path")
    default_tm = (
        Path(archive_path).resolve().parent / f"{Path(archive_path).stem}.tm.sqlite"
        if archive_path
        else Path.home() / ".bookflow" / "tm.sqlite"
    )
    tm_db_path = Path(kwargs.get("tm_db_path", default_tm))
    tm_db_path.parent.mkdir(parents=True, exist_ok=True)
    return build_book_plugin(
        tm_db_path=tm_db_path,
        source_lang=kwargs.get("source_lang"),
        target_lang=kwargs.get("target_lang"),
    )
