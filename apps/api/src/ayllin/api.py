"""ASGI entry point."""

from ayllin.presentation.http.app import app, create_app

__all__ = ["app", "create_app"]
