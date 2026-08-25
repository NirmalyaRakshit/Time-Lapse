"""
Photo storage helpers.

Saves webcam captures under photos/YYYY/MM/ with descriptive filenames.
Accepts base64 data URLs from the browser Webcam API.
"""

from __future__ import annotations

import base64
import re
from datetime import datetime
from pathlib import Path

from utils.json_store import BASE_DIR

PHOTOS_DIR = BASE_DIR / "photos"


def _slugify_employee(name: str) -> str:
    """Turn an employee name into a filesystem-safe slug."""
    slug = name.strip().lower()
    slug = re.sub(r"[^a-z0-9]+", "", slug.replace(" ", ""))
    return slug or "employee"


def save_photo(employee_name: str, action: str, data_url: str, when: datetime | None = None) -> str:
    """
    Decode a data URL (image/jpeg or image/png) and save it locally.

    Args:
        employee_name: Display name of the employee
        action: "clockin" or "clockout"
        data_url: Browser canvas.toDataURL() string
        when: Timestamp used for folder + filename (defaults to now)

    Returns:
        Relative path string suitable for storing in attendance.json
        e.g. "photos/2026/08/employee1_clockin_20260824_090012.jpg"

    Raises:
        ValueError: Invalid image payload
        PermissionError / OSError: Disk write failure
    """
    when = when or datetime.now()
    action = action.lower().replace(" ", "").replace("_", "")
    if action not in {"clockin", "clockout"}:
        raise ValueError("action must be 'clockin' or 'clockout'")

    if not data_url or "," not in data_url:
        raise ValueError("Photo data is missing or invalid.")

    header, encoded = data_url.split(",", 1)
    header_lower = header.lower()
    if "image/png" in header_lower:
        ext = "png"
    elif "image/jpeg" in header_lower or "image/jpg" in header_lower:
        ext = "jpg"
    else:
        # Default to jpg for generic/unknown image payloads
        ext = "jpg"

    try:
        raw = base64.b64decode(encoded, validate=False)
    except Exception as exc:  # noqa: BLE001 - surface as ValueError
        raise ValueError("Could not decode photo data.") from exc

    if not raw:
        raise ValueError("Photo data is empty.")

    year = when.strftime("%Y")
    month = when.strftime("%m")
    folder = PHOTOS_DIR / year / month
    folder.mkdir(parents=True, exist_ok=True)

    stamp = when.strftime("%Y%m%d_%H%M%S")
    slug = _slugify_employee(employee_name)
    filename = f"{slug}_{action}_{stamp}.{ext}"
    full_path = folder / filename

    try:
        full_path.write_bytes(raw)
    except OSError as exc:
        raise PermissionError(f"Failed to save photo: {exc}") from exc

    # Store relative path from project root for portability
    relative = full_path.relative_to(BASE_DIR).as_posix()
    return relative


def photo_exists(relative_path: str | None) -> bool:
    """Return True if a stored photo path points to an existing file."""
    if not relative_path:
        return False
    return (BASE_DIR / relative_path).is_file()
