import json
import os
from pathlib import Path

from pydantic import BaseModel, ValidationError, field_validator

from kanjio.paths import config_path

API_KEY_ENV_VAR = "GOOGLE_API_KEY"


class ConfigError(Exception):
    """Raised when Kanjio's config file cannot be parsed or validated."""


class KanjioConfig(BaseModel):
    google_api_key: str | None = None
    primary_model: str | None = None
    fallback_model: str | None = None

    @field_validator("google_api_key", "primary_model", "fallback_model", mode="before")
    @classmethod
    def _strip_blank_to_none(cls, value: object) -> object:
        if isinstance(value, str):
            cleaned = value.strip()
            return cleaned or None
        return value


def load_config(path: Path | None = None) -> KanjioConfig:
    """Load KanjioConfig from disk, returning empty defaults if missing."""
    target = path or config_path()
    if not target.exists():
        return KanjioConfig()

    try:
        raw = json.loads(target.read_text(encoding="utf-8"))
        return KanjioConfig.model_validate(raw)
    except (json.JSONDecodeError, ValidationError) as e:
        raise ConfigError(f"Invalid config file at {target}: {e}") from e


def save_config(config: KanjioConfig, path: Path | None = None) -> Path:
    """Persist KanjioConfig as JSON with owner-only permissions on POSIX."""
    target = path or config_path()
    target.parent.mkdir(parents=True, exist_ok=True)

    payload = json.dumps(config.model_dump(exclude_none=True), indent=2) + "\n"
    target.write_text(payload, encoding="utf-8")

    if os.name != "nt":
        os.chmod(target, 0o600)

    return target


def resolve_api_key(config: KanjioConfig | None = None) -> tuple[str | None, str | None]:
    """Return (api_key, source) where source is 'env', 'config', or None."""
    env_key = os.environ.get(API_KEY_ENV_VAR, "").strip()
    if env_key:
        return env_key, "env"

    cfg = config if config is not None else load_config()
    if cfg.google_api_key:
        return cfg.google_api_key, "config"

    return None, None


def apply_api_key(config: KanjioConfig | None = None) -> str | None:
    """Ensure GOOGLE_API_KEY is exported to os.environ when available."""
    key, source = resolve_api_key(config=config)
    if key and source == "config":
        os.environ[API_KEY_ENV_VAR] = key
    return key


def set_api_key(api_key: str, path: Path | None = None) -> KanjioConfig:
    """Save or replace the stored Google API key without touching other settings."""
    cleaned = api_key.strip()
    if not cleaned:
        raise ValueError("API key cannot be empty.")

    cfg = load_config(path=path)
    updated = cfg.model_copy(update={"google_api_key": cleaned})
    save_config(updated, path=path)
    return updated


def clear_api_key(path: Path | None = None) -> KanjioConfig:
    """Remove the stored Google API key while preserving other settings."""
    cfg = load_config(path=path)
    updated = cfg.model_copy(update={"google_api_key": None})
    save_config(updated, path=path)
    return updated


def mask_api_key(api_key: str | None) -> str:
    """Return a display-safe masked version of an API key."""
    if not api_key:
        return "(not set)"
    cleaned = api_key.strip()
    if not cleaned:
        return "(not set)"
    if len(cleaned) <= 8:
        return "•" * len(cleaned)
    return f"{cleaned[:4]}••••••{cleaned[-4:]}"