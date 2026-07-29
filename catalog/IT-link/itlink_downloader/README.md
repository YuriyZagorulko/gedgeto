# IT-Link Price List Downloader

A production-ready Python utility that automatically downloads the latest XML price list from [IT-Link](https://it-link.ua) using OAuth2 Authorization Code + PKCE flow via Playwright.

## Features

- **OAuth2 Authentication** — Uses Playwright to handle the full OAuth2 Authorization Code + PKCE flow automatically.
- **Atomic File Saving** — Downloads to a `.tmp` file first, verifies the content, then atomically renames to `catalog.xml`. Prevents corrupted files.
- **Comprehensive Error Handling** — Meaningful exceptions for configuration issues, authentication failures, network timeouts, invalid responses, and more.
- **Structured Logging** — Clear, timestamped log output for monitoring and troubleshooting.
- **Type Hints & Dataclasses** — Fully typed codebase following PEP8 standards.

## Project Structure

```
itlink_downloader/
├── __init__.py          # Package init with version
├── .env.example         # Example configuration file
├── requirements.txt     # Python dependencies
├── README.md            # This file
├── exceptions.py        # Custom exception classes
├── config.py            # Configuration loader (.env)
├── auth.py              # Playwright-based OAuth2 authentication
├── client.py            # HTTP client for downloading XML
├── main.py              # CLI entry point
└── downloads/           # Created automatically; contains catalog.xml
```

## Installation

### 1. Clone or copy the project

```bash
cd /path/to/your/projects
# Copy the itlink_downloader directory to your project
```

### 2. Create a virtual environment (recommended)

```bash
python3 -m venv venv
source venv/bin/activate   # Linux/macOS
# or
venv\Scripts\activate      # Windows
```

### 3. Install Python dependencies

```bash
pip install -r itlink_downloader/requirements.txt
```

### 4. Install Playwright browsers

```bash
playwright install chromium
```

This downloads the Chromium browser binary that Playwright uses for headless authentication.

## Configuration

### 1. Create your `.env` file

Copy the example file and fill in your credentials:

```bash
cp itlink_downloader/.env.example itlink_downloader/.env
```

### 2. Edit `.env`

```ini
# IT-Link credentials
ITLINK_USERNAME=your_username_here
ITLINK_PASSWORD=your_password_here

# Download directory (relative or absolute path)
DOWNLOAD_DIR=downloads

# Run Playwright in headless mode (true/false)
HEADLESS=true

# Price list API parameters
PRICE_ID=OTZhZTI0MTMtZmI3MS0xMWYwLTgxMWEtMDAwYzI5ZTU4ZDUx
CUSTOMER_ID=YmU0NDk0YjMtMjM4Ny0xMWYxLTgxMWMtMDAwYzI5ZTU4ZDUx
```

| Variable | Description | Required |
|---|---|---|
| `ITLINK_USERNAME` | Your IT-Link account username | Yes |
| `ITLINK_PASSWORD` | Your IT-Link account password | Yes |
| `DOWNLOAD_DIR` | Directory to save the downloaded XML | Yes |
| `HEADLESS` | Run Playwright in headless mode (`true`/`false`) | No (default: `true`) |
| `PRICE_ID` | Price list ID from the API URL | Yes |
| `CUSTOMER_ID` | Customer ID from the API URL | Yes |

## Usage

### Run the downloader

```bash
python -m itlink_downloader.main
```

### Expected output

```
2026-07-29 12:00:00  INFO     Starting authentication...
2026-07-29 12:00:05  INFO     Redirected to login page. Filling credentials...
2026-07-29 12:00:08  INFO     Authentication successful.
2026-07-29 12:00:08  INFO     Access token received.
2026-07-29 12:00:08  INFO     Downloading XML...
2026-07-29 12:00:12  INFO     Download completed.
2026-07-29 12:00:12  INFO     Saved: downloads/catalog.xml
2026-07-29 12:00:12  INFO     Price list successfully saved to: downloads/catalog.xml
```

### Output file

The downloaded XML is saved to:

```
downloads/catalog.xml
```

## Cron Example

To download the price list daily at 6:00 AM:

```bash
crontab -e
```

Add the following line (adjust paths to your system):

```cron
0 6 * * * cd /home/user/projects/gedgeto && /home/user/projects/gedgeto/venv/bin/python -m itlink_downloader.main >> /var/log/itlink_downloader.log 2>&1
```

Or using a shell wrapper script:

```bash
#!/bin/bash
# /usr/local/bin/download_itlink.sh
cd /home/user/projects/gedgeto
source venv/bin/activate
python -m itlink_downloader.main
```

Make it executable:

```bash
chmod +x /usr/local/bin/download_itlink.sh
```

Then in crontab:

```cron
0 6 * * * /usr/local/bin/download_itlink.sh >> /var/log/itlink_downloader.log 2>&1
```

## How It Works

1. **Authentication** (`auth.py`):
   - Launches Playwright (headless Chromium).
   - Navigates to `https://it-link.ua`.
   - If redirected to the login page, fills in credentials and submits.
   - Listens for the `POST /connect/token` response and extracts the `access_token`.
   - Closes the browser immediately after the token is obtained.

2. **Download** (`client.py`):
   - Uses `requests.Session()` with the access token in the `Authorization` header.
   - Downloads the XML price list from the IT-Link API.
   - Validates HTTP status (must be 200) and Content-Type (must contain `application/xml`).
   - Saves to a `.tmp` file first, verifies the content, then atomically renames to `catalog.xml`.

3. **Configuration** (`config.py`):
   - Loads all settings from `.env` using `python-dotenv`.
   - Validates that all required variables are present.

## Common Troubleshooting

### "Missing required configuration: ITLINK_USERNAME"

Create a `.env` file in the `itlink_downloader/` directory with all required variables. See `.env.example`.

### "Playwright executable not found"

Install Playwright browsers:

```bash
playwright install chromium
```

### "Authentication failed: Timeout"

- Check your internet connection.
- Verify your IT-Link credentials in `.env`.
- Try setting `HEADLESS=false` to see the browser window and debug login issues.

### "HTTP 401 Unauthorized"

The access token expired or is invalid. The tool fetches a fresh token on each run, so this should not happen. If it does, check your credentials.

### "HTTP 403 Forbidden"

Your account may not have permission to access the price list API. Contact IT-Link support.

### "Unexpected Content-Type"

The API may have changed its response format. Check if the price list URL is still valid.

### "Downloaded file is empty (0 bytes)"

The API returned an empty response. This could be a temporary server issue — try again later.

### "Downloaded file does not appear to be valid XML"

The response was not valid XML. Check the price list URL and parameters.

## Development

### Code style

The project follows PEP8. Key conventions:

- Type hints on all functions.
- `pathlib` for file paths.
- `f-strings` for string formatting.
- Constants in UPPER_CASE.
- Small, focused functions (single responsibility).

### Adding new features

1. Add any new configuration variables to `config.py` and `.env.example`.
2. Add custom exceptions to `exceptions.py` if needed.
3. Implement the feature in a new module or extend existing ones.
4. Wire it into the pipeline in `main.py`.

## License

MIT