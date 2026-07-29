"""
Configuration loader for the IT-Link price list downloader.

Reads settings from .env file using python-dotenv.
"""

import os
from pathlib import Path

from dotenv import load_dotenv

from itlink_downloader.exceptions import ConfigurationError

# Load .env from multiple locations (all are loaded, later files override earlier ones)
load_dotenv()  # current working directory (root .env)
load_dotenv(Path(__file__).resolve().parents[3] / "catalog" / ".env")  # catalog/ from project root
load_dotenv(Path(__file__).parent / ".env")  # itlink_downloader/


def _get_required(key: str, alt_key: str | None = None) -> str:
    """Get a required environment variable or raise ConfigurationError."""
    value = os.getenv(key)
    if not value and alt_key:
        value = os.getenv(alt_key)
    if not value:
        keys = key + (f" or {alt_key}" if alt_key else "")
        raise ConfigurationError(
            f"Missing required configuration: {keys}. "
            f"Ensure it is set in the .env file."
        )
    return value


def _get_bool(key: str, default: bool = True) -> bool:
    """Parse a boolean environment variable."""
    raw = os.getenv(key, str(default)).strip().lower()
    return raw in ("true", "1", "yes")


class Settings:
    """Application settings loaded from environment variables."""

    def __init__(self) -> None:
        self.username: str = _get_required("ITLINK_USERNAME", alt_key="LOGIN")
        self.password: str = _get_required("ITLINK_PASSWORD", alt_key="PASSWORD")
        self.price_id: str = _get_required("PRICE_ID")
        self.customer_id: str = _get_required("CUSTOMER_ID")
        self.headless: bool = _get_bool("HEADLESS", default=True)

    @property
    def login_url(self) -> str:
        return "https://auth.it-link.com.ua/Account/Login"

    @property
    def token_url(self) -> str:
        return "https://auth.it-link.com.ua/connect/token"

    @property
    def base_url(self) -> str:
        return "https://it-link.ua"

    @property
    def price_url(self) -> str:
        return (
            f"https://it-link.ua/api/v1.0/price"
            f"?id={self.price_id}&cid={self.customer_id}"
        )

    @property
    def target_file_path(self) -> Path:
        """Path to save the downloaded XML — catalog/IT-link/itlink.yml"""
        # Absolute path relative to this config file's location
        return Path(__file__).resolve().parent.parent / "itlink.yml"


settings = Settings()
