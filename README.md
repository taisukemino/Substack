# Substack Backup

Backup all Substack posts using infinite scroll automation with duplicate prevention.

## Configuration

Edit `scripts/config.py` and change the URL:

```python
SUBSTACK_URL = "https://your-substack-url.substack.com"
```

## Usage

```bash
source venv/bin/activate
python scripts/substack_scraper.py
```

## Setup

```bash
python3 -m venv venv
source venv/bin/activate
pip3 install -r scripts/requirements.txt
playwright install
```

## Features

- **Infinite scroll automation** - Uses Playwright to automatically discover all posts from archive page
- **Duplicate prevention** - Filters out comment pages and ensures unique posts only
- **Full content extraction** - Scrapes complete post content with metadata
- **Markdown export** - Saves posts as clean markdown files
- **Progress tracking** - Shows real-time progress during backup
