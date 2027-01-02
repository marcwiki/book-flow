"""Vertical feature plugin & composite permission policy contracts for `source.core.container`."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from importlib.metadata import entry_points
from pathlib import Path
from typing import Any, Protocol

from source.core.container.models import Actor
from source.core.container.policy import PermissionPolicy
from source.core.container.runtime import ContainerRuntime
from source.core.container.session import BaseContainerSession

from importlib.metadata import entry_points
from pathlib import Path
from typing import Any

PLUGIN_ENTRY_POINT_GROUP = "container_core.plugins"

def discover_installed_plugins(**runtime_kwargs: Any) -> list[FeaturePlugin]:
    """Discovers and instantiates all `FeaturePlugin` packages registered via Python entry points."""
    discovered: list[FeaturePlugin] = []
    eps = entry_points(group=PLUGIN_ENTRY_POINT_GROUP)
    for ep in eps:
        factory = ep.load()
        plugin = factory(**runtime_kwargs)
        if isinstance(plugin, FeaturePlugin):
            discovered.append(plugin)
    return discovered

class ContainerFactoryProtocol(Protocol):
    """Creates a brand-new domain container archive (e.g., `.book` or `.container`)."""

    @property
    def archive_ext(self) -> str:
        ...

    def create(
        self,
        title: str,
        *,
        out_dir: Path,
        originator_name: str,
        originator_email: str,
        options: dict[str, Any] | None = None,
    ) -> Path:
        ...

@dataclass(frozen=True)
class PanelContribution:
    """Declares a UI tab/panel contributed by a plugin, including session factory and role visibility."""

    panel_id: str
    label: str
    icon: str
    required_roles: tuple[str, ...]
    session_factory: Callable[[ContainerRuntime], BaseContainerSession[Any]]
    ui_builder: Callable[..., Any]

@dataclass(frozen=True)
class FeaturePlugin:
    """Self-contained vertical slice across Container Factory, Policy, Config Validation, Sessions, and UI Panels."""

    plugin_id: str
    policy: PermissionPolicy | None = None
    config_validator: Callable[[str], Any] | None = None
    container_factory: ContainerFactoryProtocol | None = None
    panels: tuple[PanelContribution, ...] = ()
    hooks: dict[str, Callable[..., Any]] = field(default_factory=dict)

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Protocol

from source.core.container import (
    Actor,
    BaseContainerSession,
    ContainerRuntime,
    PermissionPolicy,
)

class CompositePermissionPolicy:
    """Combines a base policy with any number of additive plugin policies."""

    def __init__(
        self,
        base_policy: PermissionPolicy,
        plugin_policies: list[PermissionPolicy] | None = None,
    ) -> None:
        self.base_policy = base_policy
        self.plugin_policies = list(plugin_policies or [])

    @property
    def valid_roles(self) -> tuple[str, ...]:
      roles = list(getattr(self.base_policy, "valid_roles", ()))
      for p in self.plugin_policies:
        for r in getattr(p, "valid_roles", ()):
          if r not in roles:
            roles.append(r)
      return tuple(roles)

    def can_modify(self, actors: list[Actor], actor_id: str, rel_path: str) -> bool:
        if self.base_policy.can_modify(actors, actor_id, rel_path):
            return True
        return any(p.can_modify(actors, actor_id, rel_path) for p in self.plugin_policies)

    def validate_revocation(self, actors: list[Actor], revoker_id: str, target_id: str) -> None:
        self.base_policy.validate_revocation(actors, revoker_id, target_id)

