"""API package for the Food Delivery Comparison App."""

from .app import create_app
from .routes import router

__all__ = ["create_app", "router"]
