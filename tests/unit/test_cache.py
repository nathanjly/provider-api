"""
Unit tests for cache.py.

Instead of waiting 5 real minutes to test expiry, we give the cache a FAKE
clock: a tiny class whose time we can set by hand.
"""
import unittest

from app.cache import TTLCache, make_key


class FakeClock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        # __call__ lets an object be used like a function: clock() returns self.now
        return self.now


class TestTTLCache(unittest.TestCase):
    def setUp(self):
        self.clock = FakeClock()
        self.cache = TTLCache(ttl_seconds=60, clock=self.clock)

    def test_miss_returns_none(self):
        self.assertIsNone(self.cache.get("nothing-here"))

    def test_hit_returns_value(self):
        self.cache.set("k", [1, 2, 3])
        self.assertEqual(self.cache.get("k"), [1, 2, 3])

    def test_still_fresh_just_before_ttl(self):
        self.cache.set("k", "v")
        self.clock.now += 60          # exactly at the limit -> still fresh
        self.assertEqual(self.cache.get("k"), "v")

    def test_expires_after_ttl(self):
        self.cache.set("k", "v")
        self.clock.now += 61          # "fast-forward" 61 seconds
        self.assertIsNone(self.cache.get("k"))

    def test_clear(self):
        self.cache.set("k", "v")
        self.cache.clear()
        self.assertIsNone(self.cache.get("k"))


class TestMakeKey(unittest.TestCase):
    def test_same_inputs_same_key(self):
        self.assertEqual(make_key("search", "NV", "Reno"), make_key("search", "NV", "Reno"))

    def test_different_inputs_different_key(self):
        self.assertNotEqual(make_key("search", "NV", "Reno"), make_key("search", "NV", "Sparks"))


if __name__ == "__main__":
    unittest.main()
