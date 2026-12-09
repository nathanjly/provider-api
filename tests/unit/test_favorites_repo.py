"""
Unit tests for favorites_repo.py.

":memory:" makes SQLite build the database in RAM. Each test gets a brand-new,
empty database in setUp, so tests can't affect each other, and no file is
left behind on disk.
"""
import unittest

from app.favorites_repo import DuplicateFavoriteError, FavoritesRepo
from app.models import Provider


def make_provider(npi="1234567893", name="JANE DOE MD"):
    return Provider(npi=npi, name=name, provider_type="individual")


class TestFavoritesRepo(unittest.TestCase):
    def setUp(self):
        self.repo = FavoritesRepo(":memory:")

    def tearDown(self):
        # tearDown runs after EVERY test: close the connection to clean up.
        self.repo.conn.close()

    def test_starts_empty(self):
        self.assertEqual(self.repo.list("nathan"), [])

    def test_add_then_list(self):
        self.repo.add("nathan", make_provider())
        favorites = self.repo.list("nathan")
        self.assertEqual(len(favorites), 1)
        self.assertEqual(favorites[0].name, "JANE DOE MD")

    def test_duplicate_raises(self):
        self.repo.add("nathan", make_provider())
        with self.assertRaises(DuplicateFavoriteError):
            self.repo.add("nathan", make_provider())

    def test_remove_existing_returns_true(self):
        self.repo.add("nathan", make_provider())
        self.assertTrue(self.repo.remove("nathan", "1234567893"))
        self.assertEqual(self.repo.list("nathan"), [])

    def test_remove_missing_returns_false(self):
        self.assertFalse(self.repo.remove("nathan", "1234567893"))

    def test_users_are_separate(self):
        self.repo.add("nathan", make_provider())
        self.assertEqual(self.repo.list("someone_else"), [])

    def test_count(self):
        self.repo.add("nathan", make_provider())
        self.assertEqual(self.repo.count("nathan", "1234567893"), 1)
        self.assertEqual(self.repo.count("nathan", "1987654328"), 0)


if __name__ == "__main__":
    unittest.main()
