"""Módulo del bot de Telegram."""
from .handlers import setup_handlers
from .forwarder import Forwarder

__all__ = ["setup_handlers", "Forwarder"]