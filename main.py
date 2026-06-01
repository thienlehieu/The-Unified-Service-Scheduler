# ruff: noqa: E402
"""Unified Service Scheduler — application entry point."""

from src.app import create_app

app = create_app()
