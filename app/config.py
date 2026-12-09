"""
Settings for the app, in one place.

os.environ.get("NAME", default) reads an environment variable. Environment
variables are key=value settings that live outside the code, so the same code
can behave differently on your laptop, in GitHub Actions, and on Render
without editing any files. If the variable isn't set, we use the default.
"""
import os

# Change this number before a push to prove on camera that the live app updated.
APP_VERSION = os.environ.get("APP_VERSION", "1.0.0")

# Where the SQLite database file lives. SQLite is just a single file on disk.
DB_PATH = os.environ.get("DB_PATH", "favorites.db")

# How long (in seconds) a cached registry answer stays fresh.
CACHE_TTL_SECONDS = int(os.environ.get("CACHE_TTL_SECONDS", "300"))
