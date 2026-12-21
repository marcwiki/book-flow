"""Centralized application settings loaded from environment variables or .env."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- Server & Workspace Paths ---
    bookflow_host: str = "0.0.0.0"
    bookflow_port: int = 8000
    bookflow_public_url: str = "http://localhost:8000"
    bookflow_workspace: Path = Path(".")
    shop_catalog_path: Path | None = None

    # --- Security Secrets ---
    bookflow_secret_key: SecretStr = Field(default=SecretStr("change_me_in_production"))
    pod_file_secret: SecretStr = Field(default=SecretStr(""))
    shop_webhook_secret: SecretStr = Field(default=SecretStr("change_me_in_production"))

    # --- Stripe Checkout ---
    stripe_secret_key: SecretStr = Field(default=SecretStr(""))
    stripe_webhook_secret: SecretStr = Field(default=SecretStr(""))

    # --- Gelato Print API ---
    gelato_api_key: SecretStr = Field(default=SecretStr(""))

    # --- Lulu Print API ---
    lulu_client_key: str = ""
    lulu_client_secret: SecretStr = Field(default=SecretStr(""))
    lulu_contact_email: str = ""
    lulu_sandbox: bool = True

    # --- SMTP E-Mail Delivery ---
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_pass: SecretStr = Field(default=SecretStr(""))
    smtp_from: str = ""
    smtp_starttls: bool = True

    @model_validator(mode="after")
    def _apply_fallbacks(self) -> Settings:
        # Preserve legacy fallback: POD_FILE_SECRET -> SHOP_WEBHOOK_SECRET
        if not self.pod_file_secret.get_secret_value():
            self.pod_file_secret = self.shop_webhook_secret
        return self

    @property
    def workspace_root(self) -> Path:
        return self.bookflow_workspace.resolve()

    @property
    def resolved_catalog_path(self) -> Path:
        if self.shop_catalog_path is not None:
            return self.shop_catalog_path.resolve()
        return (self.workspace_root / "workspace" / "shop_catalog.yaml").resolve()

    @property
    def pod_staging_dir(self) -> Path:
        return (self.workspace_root / "workspace" / "pod_staging").resolve()

    @property
    def public_base_url(self) -> str:
        return self.bookflow_public_url.rstrip("/")


@lru_cache
def get_settings() -> Settings:
    """Returns a cached Settings instance (lazy-loaded on first call, not on import)."""
    return Settings()

