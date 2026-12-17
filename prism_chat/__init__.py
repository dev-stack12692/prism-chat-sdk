"""prism_chat - a small Python client for CoreSight Prism."""

from .client import (
    DEFAULT_BASE_URL,
    DEFAULT_MODEL,
    Chat,
    PrismAPIError,
    PrismClient,
    PrismError,
    __version__,
)

__all__ = [
    "PrismClient",
    "Chat",
    "PrismError",
    "PrismAPIError",
    "DEFAULT_BASE_URL",
    "DEFAULT_MODEL",
    "__version__",
]
