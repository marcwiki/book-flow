"""Modular UI panels for the NiceGUI Book-Flow Studio."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass


@dataclass(frozen=True)
class StudioPanelHandle:
    """Uniform contract between the Studio shell and each workspace tab panel."""

    refresh: Callable[[], None]
    save: Callable[[bool], None] | None = None
