"""Domain-agnostic presenter/session base class for ContainerRuntime."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Generic, TypeVar
from collections.abc import Callable
import yaml

from source.core.container.runtime import ContainerRuntime

StateT = TypeVar("StateT")

def _default_yaml_mapping_validator(content: str) -> None:
    parsed = yaml.safe_load(content)
    if parsed is not None and not isinstance(parsed, dict):
        raise ValueError("config.yaml must be a YAML mapping (key: value).")

class BaseContainerSession(ABC, Generic[StateT]):
    """
    Base presenter coordinating `ContainerRuntime` lifecycle (`open`, `commit_and_sync`, `refresh`).
    Designed to power pluggable UI panels across any domain.
    """

    state: StateT

    def __init__(self, runtime: ContainerRuntime) -> None:
        self.runtime = runtime

    def open(self, *, online: bool = True) -> StateT:
        """Hydrates the runtime if needed, ingests deltas, and invokes `_on_opened`."""
        applied = self.runtime.startup(online=online)
        self._on_opened(applied)
        return self.state

    def _on_opened(self, applied_deltas: list[str]) -> None:
        """Hook called right after `runtime.startup()` completes."""
        self.refresh()

    def commit_and_sync(self, message: str = "Update container") -> StateT:
        """Commits local changes into peer outboxes, pulls incoming deltas, and refreshes state."""
        delta = self.runtime.commit(message=message)
        applied = self.runtime.sync_now()
        self.refresh()
        status = (
            f"Committed ({'enqueued' if delta else 'no local changes'}), "
            f"synced {len(applied)} incoming delta(s)."
        )
        if hasattr(self.state, "status_message"):
            self.state.status_message = status
        return self.state

    @abstractmethod
    def refresh(self) -> StateT:
        """Recomputes presenter UI state from the underlying workspace."""
        ...

    def can_edit_config(self) -> bool:
        return self.runtime.can_actor_modify(self.runtime.actor_id, "config.yaml")

    def load_config_yaml(self) -> str:
        cfg_path = self.runtime.workspace_dir / "config.yaml"
        if not cfg_path.is_file():
            return ""
        return self.runtime.read_text("config.yaml")

    def save_config_yaml(
        self,
        content: str,
        *,
        validator: Callable[[str], Any] | None = None,
    ) -> StateT:
        if not self.can_edit_config():
            raise PermissionError(
                f"Actor '{self.runtime.actor_id}' is not permitted to modify 'config.yaml'."
            )
        effective_validator = validator or _default_yaml_mapping_validator
        effective_validator(content)
        self.runtime.write_text("config.yaml", content, actor_id=self.runtime.actor_id)
        self.runtime.save_local()
        if hasattr(self.state, "status_message"):
            self.state.status_message = "Saved config.yaml"
        return self.refresh()
