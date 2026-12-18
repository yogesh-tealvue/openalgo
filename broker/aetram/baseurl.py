"""Aetram Trades broker base URLs, configured at runtime.

Unlike the other XTS plugins, the Aetram Trades server address is not fixed
here. It is read on every call, in this order:

1. The values saved for ``aetram`` in Broker Configuration (/broker/config),
   stored in the ``broker_keys`` row of the main database
   (database/broker_keys_db.py, columns ``xts_base_url`` and
   ``xts_marketdata_path``).
2. The ``.env`` fallbacks ``AETRAM_BASE_URL`` (or ``XTS_BASE_URL``) and
   ``AETRAM_MARKETDATA_PATH``.
3. For the market data path only, the default ``/apimarketdata``.

``BASE_URL``, ``MARKET_DATA_URL`` and ``INTERACTIVE_URL`` are lazy values, so
the plugin modules can keep importing them by name the way the other XTS
plugins do, while every use sees the current configuration without a restart.
"""

import os
import re
from urllib.parse import urlsplit

BROKER_ID = "aetram"

DEFAULT_MARKETDATA_PATH = "/apimarketdata"
MARKETDATA_PATHS = ("/apimarketdata", "/apibinarymarketdata")

#: .env fallbacks, most specific first.
BASE_URL_ENV_VARS = ("AETRAM_BASE_URL", "XTS_BASE_URL")
MARKETDATA_PATH_ENV_VARS = ("AETRAM_MARKETDATA_PATH",)

NOT_CONFIGURED_MESSAGE = (
    "The Aetram Trades XTS Base URL is not configured. Enter it in Broker "
    "Configuration (/broker/config) for Aetram Trades, or set AETRAM_BASE_URL "
    "in the .env file."
)

_URL = re.compile(r"^https?://[^\s/?#]+(/[^\s?#]*)?$", re.IGNORECASE)


class AetramNotConfiguredError(RuntimeError):
    """The XTS Base URL has not been set in the UI or in .env."""


def normalize_base_url(value):
    """A base URL without trailing slashes, or "" when empty.

    A pasted address that already ends in /interactive, /apimarketdata or
    /apibinarymarketdata is cut back to the server root, so the paths the
    plugin adds are never doubled.

    Raises:
        ValueError: The value is not a full http(s) address.
    """
    value = str(value or "").strip().rstrip("/")
    if not value:
        return ""
    for suffix in ("/interactive", *MARKETDATA_PATHS):
        if value.lower().endswith(suffix):
            value = value[: -len(suffix)].rstrip("/")
            break
    if not _URL.match(value):
        raise ValueError(
            "Enter the XTS Base URL as a full address, for example "
            "https://xts.yourbroker.com or https://xts.yourbroker.com:3000."
        )
    if not urlsplit(value).netloc:
        raise ValueError("Enter the XTS Base URL as a full http(s) address.")
    return value


def normalize_marketdata_path(value):
    """ "/apimarketdata" or "/apibinarymarketdata" (leading slash added), or "" when empty.

    Raises:
        ValueError: Any other path.
    """
    value = str(value or "").strip().strip("/")
    if not value:
        return ""
    path = "/" + value.lower()
    if path not in MARKETDATA_PATHS:
        raise ValueError("The Market Data Path must be /apimarketdata or /apibinarymarketdata.")
    return path


def _saved_settings():
    try:
        from database.broker_keys_db import get_xts_settings

        return get_xts_settings(BROKER_ID)
    except Exception:
        return "", ""


def _env_first(names):
    for name in names:
        value = (os.getenv(name) or "").strip()
        if value:
            return value
    return ""


def get_base_url(required=True):
    """The XTS server root in use, without a trailing slash.

    Raises:
        AetramNotConfiguredError: Nothing is configured and ``required``.
        ValueError: The configured value is not a valid address.
    """
    saved, _ = _saved_settings()
    value = (saved or "").strip() or _env_first(BASE_URL_ENV_VARS)
    base = normalize_base_url(value) if value else ""
    if not base and required:
        raise AetramNotConfiguredError(NOT_CONFIGURED_MESSAGE)
    return base


def get_marketdata_path():
    """The market data path in use: /apimarketdata (default) or /apibinarymarketdata."""
    _, saved = _saved_settings()
    value = (saved or "").strip() or _env_first(MARKETDATA_PATH_ENV_VARS) or DEFAULT_MARKETDATA_PATH
    try:
        return normalize_marketdata_path(value) or DEFAULT_MARKETDATA_PATH
    except ValueError:
        return DEFAULT_MARKETDATA_PATH


def get_market_data_url():
    """Base URL plus the configured market data path."""
    return f"{get_base_url()}{get_marketdata_path()}"


def get_interactive_url():
    """Base URL plus /interactive."""
    return f"{get_base_url()}/interactive"


def get_url(path="", service="interactive"):
    """A full URL for ``path`` under the interactive or market data service.

    Args:
        path: The endpoint, with or without a leading slash.
        service: "interactive", "marketdata", or "root" for the server root.
    """
    path = str(path or "")
    if path and not path.startswith("/"):
        path = "/" + path
    if service == "marketdata":
        return get_market_data_url() + path
    if service == "root":
        return get_base_url() + path
    return get_interactive_url() + path


class _LazyUrl:
    """A URL resolved on every use, so a saved change applies without a restart."""

    __slots__ = ("_resolve",)

    def __init__(self, resolve):
        self._resolve = resolve

    def __str__(self):
        return self._resolve()

    def __repr__(self):
        try:
            return repr(self._resolve())
        except AetramNotConfiguredError:
            return "<Aetram XTS URL: not configured>"

    def __format__(self, spec):
        return format(self._resolve(), spec)

    def __add__(self, other):
        return self._resolve() + other

    def __radd__(self, other):
        return other + self._resolve()

    def __eq__(self, other):
        if isinstance(other, _LazyUrl):
            other = str(other)
        return self._resolve() == other

    def __hash__(self):
        return hash(self._resolve())


BASE_URL = _LazyUrl(get_base_url)
MARKET_DATA_URL = _LazyUrl(get_market_data_url)
INTERACTIVE_URL = _LazyUrl(get_interactive_url)
