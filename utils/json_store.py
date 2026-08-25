"""
JSON file persistence helpers.

All application data lives in local JSON files. This module handles
safe load/save, automatic backups before writes, and recovery from
missing or corrupted files.
"""

from __future__ import annotations

import json
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any

# Project root (parent of utils/)
BASE_DIR = Path(__file__).resolve().parent.parent
BACKUP_DIR = BASE_DIR / "backups"


def _ensure_parent(path: Path) -> None:
    """Create parent directories for a file path if needed."""
    path.parent.mkdir(parents=True, exist_ok=True)


def backup_file(path: Path) -> Path | None:
    """
    Copy a JSON file into backups/ before mutation.

    Returns the backup path, or None if the source does not exist.
    """
    if not path.exists():
        return None

    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = BACKUP_DIR / f"{path.stem}_{stamp}{path.suffix}"
    try:
        shutil.copy2(path, backup_path)
        # Keep only the newest 30 backups per file stem to avoid clutter
        related = sorted(
            BACKUP_DIR.glob(f"{path.stem}_*{path.suffix}"),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        for old in related[30:]:
            try:
                old.unlink()
            except OSError:
                pass
        return backup_path
    except OSError as exc:
        # Backup failure should not block the main write; log via raise to caller if needed
        print(f"[json_store] Backup failed for {path}: {exc}")
        return None


def load_json(path: Path, default: Any) -> Any:
    """
    Load JSON from disk.

    - Missing file  -> returns a copy of `default` and writes it
    - Corrupt JSON  -> returns a copy of `default` (keeps broken file as .corrupt)
    """
    path = Path(path)
    if not path.exists():
        data = _copy_default(default)
        save_json(path, data, create_backup=False)
        return data

    try:
        with path.open("r", encoding="utf-8") as fh:
            return json.load(fh)
    except (json.JSONDecodeError, OSError, UnicodeDecodeError) as exc:
        print(f"[json_store] Corrupt or unreadable {path}: {exc}")
        # Preserve the broken file for investigation
        try:
            corrupt = path.with_suffix(path.suffix + ".corrupt")
            shutil.copy2(path, corrupt)
        except OSError:
            pass
        return _copy_default(default)


def save_json(path: Path, data: Any, create_backup: bool = True) -> None:
    """
    Atomically write JSON to disk (write temp then replace).

    Creates an automatic backup of the previous file when requested.
    """
    path = Path(path)
    _ensure_parent(path)

    if create_backup and path.exists():
        backup_file(path)

    temp_path = path.with_suffix(path.suffix + ".tmp")
    try:
        with temp_path.open("w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2, ensure_ascii=False)
            fh.write("\n")
        temp_path.replace(path)
    except OSError as exc:
        # Clean up temp file on failure
        if temp_path.exists():
            try:
                temp_path.unlink()
            except OSError:
                pass
        raise PermissionError(f"Unable to write {path}: {exc}") from exc


def _copy_default(default: Any) -> Any:
    """Return a deep-ish copy of the default so callers cannot mutate the template."""
    return json.loads(json.dumps(default))


# Convenience paths used across the app
EMPLOYEES_PATH = BASE_DIR / "employees.json"
ATTENDANCE_PATH = BASE_DIR / "attendance.json"
SETTINGS_PATH = BASE_DIR / "settings.json"


def load_employees() -> list[dict]:
    return load_json(EMPLOYEES_PATH, [])


def save_employees(data: list[dict]) -> None:
    save_json(EMPLOYEES_PATH, data)


def load_attendance() -> list[dict]:
    return load_json(ATTENDANCE_PATH, [])


def save_attendance(data: list[dict]) -> None:
    save_json(ATTENDANCE_PATH, data)


def load_settings() -> dict:
    defaults = {
        "restaurant_name": "Harbor & Hearth",
        "admin_username": "admin",
        "admin_password": "admin123",
        "late_threshold": "09:30:00",
        "work_start": "09:00:00",
        "theme": "light",
    }
    settings = load_json(SETTINGS_PATH, defaults)
    # Ensure required keys always exist
    for key, value in defaults.items():
        settings.setdefault(key, value)
    return settings


def save_settings(data: dict) -> None:
    save_json(SETTINGS_PATH, data)
