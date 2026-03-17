"""App configuration loaded from a small JSON file."""

from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path


DEFAULT_APP_CONFIG = {
    "output_languages": [
        {"value": "English", "label": "English"},
        {"value": "Czech", "label": "Czech"},
    ],
    "default_output_language": "English",
}


def _config_path() -> Path:
    override = os.getenv("PRESALE_APP_CONFIG_PATH")
    if override:
        return Path(override)
    return Path(__file__).parent.parent / "config" / "app_config.json"


@lru_cache(maxsize=1)
def load_app_config() -> dict:
    """Load app config from disk, falling back to defaults when missing or invalid."""
    path = _config_path()
    if not path.exists():
        return dict(DEFAULT_APP_CONFIG)

    try:
        loaded = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return dict(DEFAULT_APP_CONFIG)

    if not isinstance(loaded, dict):
        return dict(DEFAULT_APP_CONFIG)

    config = dict(DEFAULT_APP_CONFIG)
    config.update(loaded)

    validated_options = []
    seen_values = set()

    for option in config.get("output_languages", []):
        if not isinstance(option, dict):
            continue
        value = str(option.get("value", "")).strip()
        label = str(option.get("label", value)).strip() or value
        if not value or value in seen_values:
            continue
        validated_options.append({"value": value, "label": label})
        seen_values.add(value)

    if not validated_options:
        validated_options = list(DEFAULT_APP_CONFIG["output_languages"])

    config["output_languages"] = validated_options
    default_language = str(config.get("default_output_language", "")).strip()
    valid_values = {option["value"] for option in validated_options}
    if default_language not in valid_values:
        default_language = validated_options[0]["value"]
    config["default_output_language"] = default_language
    return config


def get_output_language_options() -> list[dict]:
    """Return configured output language options for the UI."""
    return list(load_app_config()["output_languages"])


def get_default_output_language() -> str:
    """Return the configured default output language."""
    return str(load_app_config()["default_output_language"])
