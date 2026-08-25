"""
Simple session-based admin authentication helpers.
"""

from __future__ import annotations

from functools import wraps
from typing import Callable

from flask import flash, redirect, session, url_for

from utils.json_store import load_settings


def verify_credentials(username: str, password: str) -> bool:
    settings = load_settings()
    return (
        username == settings.get("admin_username")
        and password == settings.get("admin_password")
    )


def login_admin(username: str) -> None:
    session.clear()
    session["admin_logged_in"] = True
    session["admin_username"] = username


def logout_admin() -> None:
    session.clear()


def is_admin_logged_in() -> bool:
    return bool(session.get("admin_logged_in"))


def admin_required(view: Callable) -> Callable:
    """Decorator that redirects anonymous users to the admin login page."""

    @wraps(view)
    def wrapped(*args, **kwargs):
        if not is_admin_logged_in():
            flash("Please log in to access the admin area.", "error")
            return redirect(url_for("admin_login"))
        return view(*args, **kwargs)

    return wrapped
