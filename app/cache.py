"""
A tiny "time to live" (TTL) cache.

If someone searches "Reno, NV" twice within 5 minutes, the second answer comes
from memory instead of the network. It is just a Python dictionary:

    {key: (value, time_it_was_stored)}

When we read a key, we check how old it is; if it's older than ttl_seconds we
treat it as missing.
"""
import time


class TTLCache:
    def __init__(self, ttl_seconds=300, clock=time.monotonic):
        # `clock` is a function that returns "now" in seconds.
        # time.monotonic only ever moves forward (unlike the wall clock, which
        # can jump when daylight saving changes). Tests pass in a FAKE clock so
        # they can "fast-forward time" instantly instead of sleeping 5 minutes.
        self.ttl_seconds = ttl_seconds
        self.clock = clock
        self._data = {}

    def get(self, key):
        """Return the cached value, or None if it's missing or expired."""
        if key not in self._data:
            return None

        value, stored_at = self._data[key]  # unpack the (value, time) tuple
        age = self.clock() - stored_at

        if age > self.ttl_seconds:
            del self._data[key]  # expired: throw it away
            return None
        return value

    def set(self, key, value):
        self._data[key] = (value, self.clock())

    def clear(self):
        self._data = {}


def make_key(*parts):
    """Build one string key from several values.
    make_key("search", "NV", "Reno", None, 10) -> "search|NV|Reno|None|10"
    The same inputs always give the same key, so repeated searches match."""
    return "|".join(str(part) for part in parts)
