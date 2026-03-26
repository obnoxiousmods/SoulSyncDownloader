import os
import secrets
import yaml
from pathlib import Path
from typing import Any

CONFIG_PATH = Path(__file__).parent.parent / "config.yaml"

DEFAULT_CONFIG = {
    "app": {
        "secret_key": "",
        "host": "0.0.0.0",
        "port": 8000,
        "debug": False,
        "setup_complete": False,
    },
    "slskd": {
        "base_url": "http://localhost:5030",
        "api_key": "",
        "download_dir": "/music/downloads",
        "timeout": 30,
    },
    "database": {
        "host": "localhost",
        "port": 8529,
        "username": "root",
        "password": "",
        "database": "soulsync",
    },
    "search": {
        "default_results_limit": 50,
        "max_results_limit": 200,
        "search_timeout": 10,
    },
    "ui": {
        "theme": "dark",
        "items_per_page": 25,
    },
}


def load_config() -> dict:
    if not CONFIG_PATH.exists():
        save_config(DEFAULT_CONFIG)
        return DEFAULT_CONFIG.copy()
    with open(CONFIG_PATH, "r") as f:
        config = yaml.safe_load(f) or {}
    merged = deep_merge(DEFAULT_CONFIG.copy(), config)
    if not merged["app"]["secret_key"]:
        merged["app"]["secret_key"] = secrets.token_hex(32)
        save_config(merged)
    return merged


def save_config(config: dict) -> None:
    with open(CONFIG_PATH, "w") as f:
        yaml.dump(config, f, default_flow_style=False, allow_unicode=True)


def deep_merge(base: dict, override: dict) -> dict:
    result = base.copy()
    for key, value in override.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = deep_merge(result[key], value)
        else:
            result[key] = value
    return result


def update_config(updates: dict) -> dict:
    config = load_config()
    config = deep_merge(config, updates)
    save_config(config)
    return config


def get_config() -> dict:
    return load_config()
