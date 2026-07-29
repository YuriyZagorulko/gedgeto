"""
CLI entry point for the IT-Link price list downloader.

Usage:
    python -m itlink_downloader.main
"""

import logging
import sys

from itlink_downloader.config import settings
from itlink_downloader.auth import get_access_token
from itlink_downloader.client import download_price_list
from itlink_downloader.exceptions import (
    AuthenticationError,
    ConfigurationError,
    DownloadError,
)

logger = logging.getLogger(__name__)


def _setup_logging() -> None:
    """Configure logging to stdout with a consistent format."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s  %(levelname)-8s  %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        stream=sys.stdout,
    )


def main() -> None:
    """Run the full download pipeline: authenticate, download, save."""
    _setup_logging()

    try:
        # Step 1: Authenticate and get access token
        access_token = get_access_token()

        # Step 2: Download the price list
        saved_path = download_price_list(access_token)

        logger.info("Price list successfully saved to: %s", saved_path)

    except ConfigurationError as exc:
        logger.error("Configuration error: %s", exc)
        sys.exit(1)
    except AuthenticationError as exc:
        logger.error("Authentication failed: %s", exc)
        sys.exit(1)
    except DownloadError as exc:
        logger.error("Download failed: %s", exc)
        sys.exit(1)
    except Exception as exc:
        logger.error("Unexpected error: %s", exc)
        sys.exit(1)


if __name__ == "__main__":
    main()