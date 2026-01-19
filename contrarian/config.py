"""Configuration management for Contrarian Screener."""

from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

# Default paths - project-local data directory
DATA_DIR = Path(__file__).parent.parent / "data"
CACHE_DB = DATA_DIR / "cache.db"

# Cache TTL in seconds (4 hours)
CACHE_TTL = 4 * 60 * 60  # 14400 seconds
