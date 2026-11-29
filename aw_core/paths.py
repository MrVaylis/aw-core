"""Общие настройки размещения файлов ActivityWatch (Python и Rust)."""

import os
import re
from functools import lru_cache
from pathlib import Path
from typing import Optional

import platformdirs
import tomlkit

_ENV = {
    "data": "AW_DATA_DIR",
    "config": "AW_CONFIG_DIR",
    "logs": "AW_LOG_DIR",
    "cache": "AW_CACHE_DIR",
}


def _absolute(value, name: str) -> Path:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name}: expected a non-empty absolute path")
    path = Path(value)
    if not path.is_absolute():
        raise ValueError(f"{name}: expected an absolute path")
    return path


def paths_file() -> Path:
    if "AW_PATHS_FILE" in os.environ:
        return _absolute(os.environ["AW_PATHS_FILE"], "AW_PATHS_FILE")
    return Path(platformdirs.user_config_dir("activitywatch", appauthor=False)) / "paths.toml"


@lru_cache(maxsize=8)
def _load_paths(path: Path, explicit: bool):
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        if explicit:
            raise
        return {}
    try:
        values = tomlkit.parse(text).get("paths", {})
        if not isinstance(values, dict):
            raise ValueError("[paths] must be a table")
        if set(values) - {"root", *_ENV}:
            raise ValueError("Unknown storage category")
        return {
            key: _absolute(value, f"[paths].{key}")
            for key, value in values.items()
        }
    except Exception:
        # Не выводим содержимое пользовательского файла при ошибке разбора.
        raise ValueError(f"Invalid storage configuration: {path}") from None


def configured_root(kind: str, appname: str) -> Optional[str]:
    """Каталог категории для уже разрешённого upstream appname.

    Приоритет: переменная категории, AW_HOME, категория из файла, root из
    файла. Без явной настройки возвращаем None, сохраняя штатные пути.
    """
    env_name = _ENV[kind]
    values = _load_paths(paths_file(), "AW_PATHS_FILE" in os.environ)
    if env_name in os.environ:
        root = _absolute(os.environ[env_name], env_name)
    elif "AW_HOME" in os.environ:
        root = _absolute(os.environ["AW_HOME"], "AW_HOME") / kind
    elif kind in values:
        root = values[kind]
    elif "root" in values:
        root = values["root"] / kind
    else:
        return None

    if appname != "activitywatch":
        prefix = "activitywatch-"
        profile = appname[len(prefix):]
        if not appname.startswith(prefix) or not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,31}", profile):
            raise ValueError("Invalid ActivityWatch profile")
        root = root / "profiles" / profile
    return str(root)
