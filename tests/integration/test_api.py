"""
Integration tests: the WHOLE app runs together.

Difference from the unit tests:
- Unit tests check one module alone, with its neighbors faked.
- Here, a real HTTP request goes through FastAPI routing -> validation ->
  cache -> NPIClient (real code, building real URLs) -> normalizer ->
  a real SQLite database file -> JSON response.

The ONLY thing faked is the outside world: requests.get, so we never hit the
real NPI Registry. Everything we wrote runs for real.

TestClient sends requests straight into the FastAPI app in memory, with no
server or port needed, and gives back real HTTP responses.
"""
import os
import tempfile
import unittest
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from app.cache import TTLCache
from app.favorites_repo import FavoritesRepo
from app.main import app, get_cache, get_client, get_repo
from app.npi_client import NPIClient
from tests import load_fixture

INDIVIDUAL_NPI = "1234567893"
ORG_NPI = "1987654328"
UNKNOWN_NPI = "1555555550"  # valid check digit, but the fake registry doesn't know it


def fake_registry(url, timeout=None):
    """Stands in for requests.get. Looks at the URL and returns the sample
    response a real registry would give."""
    response = MagicMock()
    response.status_code = 200
    if f"number={INDIVIDUAL_NPI}" in url:
        response.json.return_value = load_fixture("individual")
    elif f"number={ORG_NPI}" in url:
        response.json.return_value = load_fixture("organization")
    elif "number=" in url:
        response.json.return_value = load_fixture("empty")
    else:
        # A location search: return both sample providers.
        both = load_fixture("individual")["results"] + load_fixture("organization")["results"]
        response.json.return_value = {"result_count": 2, "results": both}
    return response


class APIIntegrationTest(unittest.TestCase):
    def setUp(self):
        # 1. A real SQLite FILE in a temporary folder (deleted after the test).
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmpdir.name, "test.db")
        self.repo = FavoritesRepo(self.db_path)
        self.cache = TTLCache(ttl_seconds=300)

        # 2. Tell FastAPI: "whenever a route asks for get_repo / get_cache /
        #    get_client, use THESE objects instead." The lambda is a tiny
        #    function that just returns our object.
        app.dependency_overrides[get_repo] = lambda: self.repo
        app.dependency_overrides[get_cache] = lambda: self.cache
        app.dependency_overrides[get_client] = lambda: NPIClient()

        # 3. Fake the internet for the duration of each test. patcher.start()
        #    is the non-decorator form of @patch; stop() restores the real one.
        self.patcher = patch("app.npi_client.requests.get", side_effect=fake_registry)
        self.mock_get = self.patcher.start()

        self.http = TestClient(app)

    def tearDown(self):
        self.patcher.stop()
        app.dependency_overrides.clear()
        self.repo.conn.close()
        self.tmpdir.cleanup()

    # ---- the integration tests -------------------------------------------

    def test_health_reports_version(self):
        response = self.http.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "ok")
        self.assertIn("version", response.json())

    def test_search_returns_normalized_providers(self):
        response = self.http.get("/providers/search", params={"city": "Reno", "state": "NV"})
        self.assertEqual(response.status_code, 200)

        body = response.json()
        self.assertEqual(len(body), 2)
        # Clean, flat fields, not the registry's nested JSON:
        self.assertEqual(body[0]["name"], "JANE DOE MD")
        self.assertEqual(body[0]["postal_code"], "89502")
        self.assertEqual(body[1]["provider_type"], "organization")
        self.assertNotIn("basic", body[0])  # raw registry keys are gone

    def test_add_favorite_is_written_to_database(self):
        response = self.http.post(f"/users/nathan/favorites/{INDIVIDUAL_NPI}")
        self.assertEqual(response.status_code, 201)

        # Prove it's really in the database FILE by opening a second,
        # completely separate connection to the same file.
        second_connection = FavoritesRepo(self.db_path)
        saved = second_connection.list("nathan")
        second_connection.conn.close()
        self.assertEqual(len(saved), 1)
        self.assertEqual(saved[0].npi, INDIVIDUAL_NPI)

        # And the API returns it too.
        listed = self.http.get("/users/nathan/favorites").json()
        self.assertEqual(listed[0]["name"], "JANE DOE MD")

    def test_delete_favorite(self):
        self.http.post(f"/users/nathan/favorites/{INDIVIDUAL_NPI}")

        response = self.http.delete(f"/users/nathan/favorites/{INDIVIDUAL_NPI}")
        self.assertEqual(response.status_code, 204)
        self.assertEqual(self.http.get("/users/nathan/favorites").json(), [])

        # Deleting again -> 404, because it's no longer there.
        again = self.http.delete(f"/users/nathan/favorites/{INDIVIDUAL_NPI}")
        self.assertEqual(again.status_code, 404)

    def test_duplicate_favorite_rejected(self):
        first = self.http.post(f"/users/nathan/favorites/{INDIVIDUAL_NPI}")
        second = self.http.post(f"/users/nathan/favorites/{INDIVIDUAL_NPI}")
        self.assertEqual(first.status_code, 201)
        self.assertEqual(second.status_code, 409)
        self.assertEqual(self.repo.count("nathan", INDIVIDUAL_NPI), 1)  # still only one row

    def test_users_do_not_affect_each_other(self):
        self.http.post(f"/users/alice/favorites/{INDIVIDUAL_NPI}")
        self.http.post(f"/users/bob/favorites/{ORG_NPI}")

        alice = self.http.get("/users/alice/favorites").json()
        bob = self.http.get("/users/bob/favorites").json()
        self.assertEqual([p["npi"] for p in alice], [INDIVIDUAL_NPI])
        self.assertEqual([p["npi"] for p in bob], [ORG_NPI])

        # Bob deleting Alice's provider must not touch Alice's list.
        self.http.delete(f"/users/bob/favorites/{INDIVIDUAL_NPI}")
        self.assertEqual(len(self.http.get("/users/alice/favorites").json()), 1)

    def test_repeated_lookup_uses_cache(self):
        first = self.http.get(f"/providers/{INDIVIDUAL_NPI}")
        second = self.http.get(f"/providers/{INDIVIDUAL_NPI}")
        self.assertEqual(first.json(), second.json())
        # Two API requests, but only ONE call to the registry.
        self.assertEqual(self.mock_get.call_count, 1)

    def test_repeated_search_uses_cache(self):
        self.http.get("/providers/search", params={"postal_code": "89502"})
        self.http.get("/providers/search", params={"postal_code": "89502"})
        self.assertEqual(self.mock_get.call_count, 1)

    def test_invalid_npi_rejected_before_registry_call(self):
        response = self.http.get("/providers/1234567890")  # bad check digit
        self.assertEqual(response.status_code, 422)
        self.mock_get.assert_not_called()  # never touched the network

    def test_invalid_search_rejected(self):
        response = self.http.get("/providers/search", params={"state": "NV"})
        self.assertEqual(response.status_code, 422)
        self.mock_get.assert_not_called()

    def test_unknown_npi_returns_404(self):
        self.assertEqual(self.http.get(f"/providers/{UNKNOWN_NPI}").status_code, 404)
        self.assertEqual(self.http.post(f"/users/nathan/favorites/{UNKNOWN_NPI}").status_code, 404)

    def test_registry_outage_returns_502(self):
        # Make the fake registry return HTTP 500 for this one test.
        broken = MagicMock(status_code=500)
        self.mock_get.side_effect = None
        self.mock_get.return_value = broken

        self.assertEqual(self.http.get(f"/providers/{INDIVIDUAL_NPI}").status_code, 502)
        self.assertEqual(
            self.http.get("/providers/search", params={"postal_code": "89502"}).status_code, 502
        )


if __name__ == "__main__":
    unittest.main()
