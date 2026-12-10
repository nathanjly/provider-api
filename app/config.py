
import os

APP_VERSION = os.environ.get("APP_VERSION", "1.1.0")

# Where the SQLite database file lives
DB_PATH = os.environ.get("DB_PATH", "favorites.db")

# How long (in seconds) a cached registry answer stays fresh.
CACHE_TTL_SECONDS = int(os.environ.get("CACHE_TTL_SECONDS", "300"))
