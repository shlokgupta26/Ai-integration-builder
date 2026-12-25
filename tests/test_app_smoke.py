"""Smoke tests for the 6-screen Streamlit UI (app.py)."""

from __future__ import annotations

from pathlib import Path

from streamlit.testing.v1 import AppTest

APP_PATH = Path(__file__).resolve().parent.parent / "app.py"


def test_app_starts_cleanly_and_renders_dashboard_title() -> None:
    at = AppTest.from_file(APP_PATH, default_timeout=15)
    at.run()

    assert not at.exception
    titles = [t.value for t in at.title]
    assert "AI Integration Builder" in titles
