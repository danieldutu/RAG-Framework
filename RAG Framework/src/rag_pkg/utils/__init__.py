"""Utilities for the RAG package."""

from rag_pkg.utils.logging_utils import configure_logging
from rag_pkg.utils.telemetry import configure_telemetry

# Add alias for backward compatibility
setup_logging = configure_logging

__all__ = ["configure_logging", "configure_telemetry", "setup_logging"] 