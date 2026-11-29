from pathlib import Path

import pytest

from aw_core import dirs, paths


@pytest.fixture(autouse=True)
def isolated_settings(tmp_path, monkeypatch):
    for key in ("AW_HOME", "AW_PATHS_FILE", "AW_PROFILE", "AW_ALLOW_EMPTY_DATA", *paths._ENV.values()):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setattr(paths.platformdirs, "user_config_dir", lambda *a, **k: str(tmp_path / "bootstrap"))
    paths._load_paths.cache_clear()
    yield
    paths._load_paths.cache_clear()


def write_settings(tmp_path, monkeypatch, content):
    file = tmp_path / "paths.toml"
    file.write_text(content, encoding="utf-8")
    monkeypatch.setenv("AW_PATHS_FILE", str(file))
    return file


def test_default_uses_upstream_dirs(tmp_path, monkeypatch):
    monkeypatch.setattr(dirs.platformdirs, "user_data_dir", lambda *a, **k: str(tmp_path / "legacy"))
    assert paths.configured_root("data", "activitywatch") is None
    assert Path(dirs.get_data_dir("aw-server")) == tmp_path / "legacy" / "aw-server"


def test_unified_and_overrides(tmp_path, monkeypatch):
    root = tmp_path / "root"
    logs = tmp_path / "logs"
    write_settings(tmp_path, monkeypatch, f"[paths]\nroot = '{root.as_posix()}'\nlogs = '{logs.as_posix()}'\n")
    assert Path(dirs.get_data_dir("aw-server")) == root / "data" / "aw-server"
    assert Path(dirs.get_config_dir("aw-qt")) == root / "config" / "aw-qt"
    assert Path(dirs.get_log_dir("aw-qt")) == logs / "aw-qt"
    assert Path(dirs.get_cache_dir()) == root / "cache"
    monkeypatch.setenv("AW_HOME", str(tmp_path / "session"))
    monkeypatch.setenv("AW_DATA_DIR", str(tmp_path / "custom"))
    assert Path(dirs.get_data_dir()) == tmp_path / "custom"
    assert Path(dirs.get_log_dir()) == tmp_path / "session" / "logs"


def test_profile_isolation(tmp_path, monkeypatch):
    monkeypatch.setenv("AW_HOME", str(tmp_path))
    monkeypatch.setenv("AW_PROFILE", "default")
    assert Path(dirs.get_data_dir()) == tmp_path / "data"
    monkeypatch.setenv("AW_PROFILE", "testing")
    assert Path(dirs.get_data_dir()) == tmp_path / "data" / "profiles" / "testing"
    assert dirs.legacy_testing_suffix(True) == ""
    monkeypatch.setenv("AW_PROFILE", "research")
    assert Path(dirs.get_config_dir()) == tmp_path / "config" / "profiles" / "research"


@pytest.mark.parametrize("content", ["[paths]\ndata = 'relative'", "[paths]\nunknown = '/tmp'", "paths = 1"])
def test_reject_invalid_file(tmp_path, monkeypatch, content):
    write_settings(tmp_path, monkeypatch, content)
    with pytest.raises(ValueError, match="Invalid storage configuration"):
        paths.configured_root("data", "activitywatch")


def test_explicit_missing_file(tmp_path, monkeypatch):
    monkeypatch.setenv("AW_PATHS_FILE", str(tmp_path / "missing.toml"))
    with pytest.raises(FileNotFoundError):
        paths.configured_root("data", "activitywatch")


def test_database_guard(tmp_path, monkeypatch):
    old = tmp_path / "old" / "aw-server"
    old.mkdir(parents=True)
    name = "peewee-sqlite.v2.db"
    (old / name).touch()
    monkeypatch.setattr(dirs.platformdirs, "user_data_dir", lambda *a, **k: str(old.parent))
    monkeypatch.setenv("AW_DATA_DIR", str(tmp_path / "new"))
    target = Path(dirs.get_data_dir("aw-server")) / name
    with pytest.raises(RuntimeError, match="existing database"):
        dirs.require_existing_database_copy("aw-server", name, str(target))
    assert not target.exists()
    monkeypatch.setenv("AW_ALLOW_EMPTY_DATA", "1")
    dirs.require_existing_database_copy("aw-server", name, str(target))
