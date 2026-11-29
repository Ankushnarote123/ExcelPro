"""Configuration loading and validation."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv


class ConfigurationError(ValueError):
    """Raised when configuration is missing or invalid."""


def load_config(path: str | Path) -> dict[str, Any]:
    load_dotenv()
    config_path = Path(path).expanduser().resolve()
    if not config_path.is_file():
        raise ConfigurationError(f"Configuration file not found: {config_path}")
    try:
        data = yaml.safe_load(config_path.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as exc:
        raise ConfigurationError(f"Invalid YAML in {config_path}: {exc}") from exc
    for section in ("database", "excel", "comparison", "report"):
        if not isinstance(data.get(section), dict):
            raise ConfigurationError(f"Configuration must contain a '{section}' mapping")
    db = data["database"]
    env_name = db.get("url_env", "DATABASE_URL")
    db["url"] = db.get("url") or os.getenv(env_name)
    if not db["url"]:
        raise ConfigurationError(f"Database URL missing. Set {env_name} or database.url")
    if not db.get("query", "").strip():
        raise ConfigurationError("database.query must contain a SELECT statement")
    if not data["comparison"].get("key_columns"):
        raise ConfigurationError("comparison.key_columns must contain at least one column")
    for section, key in (("excel", "file"), ("report", "output")):
        value = Path(data[section][key]).expanduser()
        if not value.is_absolute():
            data[section][key] = str((config_path.parent / value).resolve())
    log_file = data.get("logging", {}).get("file")
    if log_file:
        value = Path(log_file).expanduser()
        if not value.is_absolute():
            data["logging"]["file"] = str((config_path.parent / value).resolve())
    return data

