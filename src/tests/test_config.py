import os
import stat

import pytest

from kanjio.config import (
    API_KEY_ENV_VAR,
    ConfigError,
    KanjioConfig,
    apply_api_key,
    clear_api_key,
    load_config,
    mask_api_key,
    resolve_api_key,
    save_config,
    set_api_key,
)
from kanjio.paths import config_path


@pytest.fixture(autouse=True)
def clean_api_key_env(monkeypatch):
    monkeypatch.delenv(API_KEY_ENV_VAR, raising=False)


# --- Load & save ---


def test_load_config_returns_defaults_when_file_missing():
    assert not config_path().exists()

    cfg = load_config()

    assert cfg == KanjioConfig()
    assert cfg.google_api_key is None
    assert cfg.primary_model is None
    assert cfg.fallback_model is None


def test_save_and_load_config_round_trip():
    original = KanjioConfig(
        google_api_key="  AIzaTestKey123456  ",
        primary_model="gemma-4-26b-a4b-it",
        fallback_model="   ",
    )

    written = save_config(original)
    loaded = load_config()

    assert written == config_path()
    assert loaded.google_api_key == "AIzaTestKey123456"
    assert loaded.primary_model == "gemma-4-26b-a4b-it"
    assert loaded.fallback_model is None


@pytest.mark.skipif(os.name == "nt", reason="POSIX file permissions do not apply on Windows")
def test_save_config_sets_owner_only_permissions():
    written = save_config(KanjioConfig(google_api_key="secret-key-12345"))
    mode = stat.S_IMODE(written.stat().st_mode)

    assert mode == 0o600


@pytest.mark.parametrize("raw_content", ["{bad json", "[]", '{"google_api_key": 123}'])
def test_load_config_raises_config_error_on_corrupt_file(raw_content):
    config_path().write_text(raw_content, encoding="utf-8")

    with pytest.raises(ConfigError):
        load_config()


# --- API key resolution & application ---


def test_resolve_api_key_prefers_env_over_config(monkeypatch):
    save_config(KanjioConfig(google_api_key="config-key-1234"))
    monkeypatch.setenv(API_KEY_ENV_VAR, "  env-key-9999  ")

    key, source = resolve_api_key()

    assert key == "env-key-9999"
    assert source == "env"


def test_resolve_api_key_falls_back_to_config_when_env_missing_or_blank(monkeypatch):
    save_config(KanjioConfig(google_api_key="config-key-1234"))
    monkeypatch.setenv(API_KEY_ENV_VAR, "   ")

    key, source = resolve_api_key()

    assert key == "config-key-1234"
    assert source == "config"


def test_resolve_api_key_returns_none_when_unset():
    assert resolve_api_key() == (None, None)


def test_apply_api_key_exports_config_key_into_environ():
    save_config(KanjioConfig(google_api_key="config-key-1234"))

    result = apply_api_key()

    assert result == "config-key-1234"
    assert os.environ.get(API_KEY_ENV_VAR) == "config-key-1234"


def test_apply_api_key_does_not_overwrite_env_key(monkeypatch):
    save_config(KanjioConfig(google_api_key="config-key-1234"))
    monkeypatch.setenv(API_KEY_ENV_VAR, "env-key-9999")

    result = apply_api_key()

    assert result == "env-key-9999"
    assert os.environ.get(API_KEY_ENV_VAR) == "env-key-9999"


def test_apply_api_key_returns_none_without_setting_env():
    assert apply_api_key() is None
    assert API_KEY_ENV_VAR not in os.environ


# --- Mutators & masking ---


def test_set_and_clear_api_key_preserve_other_settings():
    save_config(KanjioConfig(primary_model="custom-model"))

    after_set = set_api_key("  AIzaFreshKey9876  ")
    assert after_set.google_api_key == "AIzaFreshKey9876"
    assert after_set.primary_model == "custom-model"
    assert load_config().google_api_key == "AIzaFreshKey9876"

    after_clear = clear_api_key()
    assert after_clear.google_api_key is None
    assert after_clear.primary_model == "custom-model"
    assert load_config().google_api_key is None
    assert load_config().primary_model == "custom-model"


@pytest.mark.parametrize("bad_key", ["", "   "])
def test_set_api_key_rejects_empty_input(bad_key):
    with pytest.raises(ValueError):
        set_api_key(bad_key)


@pytest.mark.parametrize(
    "raw, expected",
    [
        (None, "(not set)"),
        ("", "(not set)"),
        ("   ", "(not set)"),
        ("short", "•••••"),
        ("12345678", "••••••••"),
        ("AIzaSyD1234567890abcd", "AIza••••••abcd"),
    ],
)
def test_mask_api_key(raw, expected):
    assert mask_api_key(raw) == expected