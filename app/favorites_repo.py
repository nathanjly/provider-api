"""
Saves each user's favorite providers in SQLite.

SQLite is a full SQL database stored in ONE file (or entirely in memory if the
path is ":memory:", which is what the tests use). Python ships with it built
in, as the `sqlite3` module, so there is no server to install.

A "repository" class is a common pattern: it hides the SQL so the rest of the
app just calls repo.add(), repo.remove(), repo.list().
"""
import json
import sqlite3
from datetime import datetime, timezone

from app.models import Provider


class DuplicateFavoriteError(Exception):
    """Raised when a user tries to save the same provider twice."""
    pass


class FavoritesRepo:
    def __init__(self, db_path):
        # check_same_thread=False: FastAPI may handle requests on different
        # threads, and by default sqlite3 refuses to share a connection
        # across threads. Fine for a small single-process app like this.
        self.conn = sqlite3.connect(db_path, check_same_thread=False)
        self._create_table()

    def _create_table(self):
        # PRIMARY KEY (user_id, npi) means the PAIR must be unique.
        # The database itself will refuse a second row for the same user and
        # NPI. That is how duplicates are blocked: no extra Python code needed.
        # It also keeps users separate: every query below filters by user_id.
        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS favorites (
                user_id       TEXT NOT NULL,
                npi           TEXT NOT NULL,
                provider_json TEXT NOT NULL,
                created_at    TEXT NOT NULL,
                PRIMARY KEY (user_id, npi)
            )
            """
        )
        self.conn.commit()  # commit = actually save the change to disk

    def add(self, user_id, provider):
        # Store the whole Provider as a JSON string so we can return it later
        # without calling the registry again.
        provider_json = provider.model_dump_json()
        created_at = datetime.now(timezone.utc).isoformat()

        try:
            # The "?" placeholders are filled in by sqlite3 safely. NEVER build
            # SQL with f-strings: that allows SQL injection attacks.
            self.conn.execute(
                "INSERT INTO favorites (user_id, npi, provider_json, created_at) VALUES (?, ?, ?, ?)",
                (user_id, provider.npi, provider_json, created_at),
            )
            self.conn.commit()
        except sqlite3.IntegrityError:
            # IntegrityError = the PRIMARY KEY rule was broken (duplicate).
            # We translate it into our own error so main.py doesn't need to
            # know anything about sqlite3.
            raise DuplicateFavoriteError(f"{provider.npi} is already a favorite for {user_id}")

    def remove(self, user_id, npi):
        """Delete one favorite. Returns True if a row was deleted, False if it wasn't there."""
        cursor = self.conn.execute(
            "DELETE FROM favorites WHERE user_id = ? AND npi = ?",
            (user_id, npi),
        )
        self.conn.commit()
        # rowcount = how many rows the DELETE affected (0 or 1 here).
        return cursor.rowcount > 0

    def list(self, user_id):
        """Return this user's favorites as Provider objects, oldest first."""
        rows = self.conn.execute(
            "SELECT provider_json FROM favorites WHERE user_id = ? ORDER BY created_at",
            (user_id,),  # the trailing comma makes this a 1-item tuple
        ).fetchall()
        # Each row is a tuple like ('{"npi": ...}',), so row[0] is the JSON text.
        # model_validate_json turns the JSON string back into a Provider.
        return [Provider.model_validate_json(row[0]) for row in rows]

    def count(self, user_id, npi):
        """How many rows exist for this user+NPI (used by tests to prove no duplicates)."""
        row = self.conn.execute(
            "SELECT COUNT(*) FROM favorites WHERE user_id = ? AND npi = ?",
            (user_id, npi),
        ).fetchone()
        return row[0]
