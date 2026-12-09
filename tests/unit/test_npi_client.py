"""
Unit tests for npi_client.py.

MOCKING: we never want unit tests to hit the real internet (slow, flaky, and
the data can change). @patch("app.npi_client.requests.get") temporarily
replaces requests.get INSIDE npi_client with a MagicMock, a fake object that
records how it was called and returns whatever we tell it to. After the test
ends, the real requests.get is put back automatically.

Note the patch target is "app.npi_client.requests.get": you patch the name
where it is USED, not where it was originally defined.
"""
import unittest
from unittest.mock import MagicMock, patch

import requests

from app.npi_client import MAX_LIMIT, NPIClient, NPIRegistryError
from tests import load_fixture


def fake_response(json_data, status_code=200):
    """Build a fake requests.Response with a .status_code and a .json() method."""
    response = MagicMock()
    response.status_code = status_code
    response.json.return_value = json_data  # calling response.json() returns json_data
    return response


class TestBuildUrl(unittest.TestCase):
    def setUp(self):
        # setUp runs before EVERY test method, giving each test a fresh client.
        self.client = NPIClient()

    def test_always_includes_version(self):
        url = self.client.build_url()
        self.assertEqual(url, "https://npiregistry.cms.hhs.gov/api/?version=2.1")

    def test_includes_given_params(self):
        url = self.client.build_url(city="Reno", state="NV")
        self.assertIn("city=Reno", url)
        self.assertIn("state=NV", url)

    def test_drops_none_params(self):
        url = self.client.build_url(city="Reno", state=None)
        self.assertNotIn("state", url)

    def test_encodes_spaces(self):
        url = self.client.build_url(city="Las Vegas")
        self.assertIn("city=Las+Vegas", url)


class TestSearch(unittest.TestCase):
    @patch("app.npi_client.requests.get")
    def test_returns_results_list(self, mock_get):
        # The mock is passed in as an extra argument (mock_get).
        mock_get.return_value = fake_response(load_fixture("individual"))

        results = NPIClient().search(city="Reno", state="NV")

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["number"], 1234567893)
        mock_get.assert_called_once()  # exactly one network call was made

    @patch("app.npi_client.requests.get")
    def test_limit_is_capped_at_200(self, mock_get):
        mock_get.return_value = fake_response(load_fixture("empty"))

        NPIClient().search(postal_code="89502", limit=5000)

        # call_args[0][0] = the first positional argument of the call (the URL).
        called_url = mock_get.call_args[0][0]
        self.assertIn(f"limit={MAX_LIMIT}", called_url)

    @patch("app.npi_client.requests.get")
    def test_errors_in_body_raise(self, mock_get):
        # The registry's sneaky behavior: HTTP 200 but an "Errors" body.
        mock_get.return_value = fake_response(load_fixture("error"), status_code=200)

        with self.assertRaises(NPIRegistryError) as ctx:
            NPIClient().search(state="NV", city="Reno")
        self.assertIn("requires additional search criteria", str(ctx.exception))

    @patch("app.npi_client.requests.get")
    def test_http_error_status_raises(self, mock_get):
        mock_get.return_value = fake_response({}, status_code=500)
        with self.assertRaises(NPIRegistryError):
            NPIClient().search(postal_code="89502")

    @patch("app.npi_client.requests.get")
    def test_network_failure_raises(self, mock_get):
        # side_effect makes the mock RAISE this exception instead of returning.
        mock_get.side_effect = requests.Timeout("timed out")
        with self.assertRaises(NPIRegistryError):
            NPIClient().search(postal_code="89502")


class TestGetByNpi(unittest.TestCase):
    @patch("app.npi_client.requests.get")
    def test_found(self, mock_get):
        mock_get.return_value = fake_response(load_fixture("individual"))
        raw = NPIClient().get_by_npi("1234567893")
        self.assertEqual(raw["basic"]["last_name"], "DOE")
        self.assertIn("number=1234567893", mock_get.call_args[0][0])

    @patch("app.npi_client.requests.get")
    def test_not_found_returns_none(self, mock_get):
        mock_get.return_value = fake_response(load_fixture("empty"))
        self.assertIsNone(NPIClient().get_by_npi("1234567893"))


if __name__ == "__main__":
    unittest.main()
