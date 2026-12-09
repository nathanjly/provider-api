"""
The ONLY file that talks to the internet.

Keeping all network code here means tests can replace `requests.get` with a
fake (a "mock"), and nothing else in the app ever touches the real network.
"""
from urllib.parse import urlencode

import requests

BASE_URL = "https://npiregistry.cms.hhs.gov/api/"
MAX_LIMIT = 200  # the registry never returns more than 200 results per call


class NPIRegistryError(Exception):
    """Raised when the registry can't be reached or rejects our request.
    Making our own exception type lets main.py catch exactly this problem."""
    pass


class NPIClient:
    def __init__(self, base_url=BASE_URL, timeout=10):
        self.base_url = base_url
        self.timeout = timeout  # seconds to wait before giving up

    def build_url(self, **params):
        """
        Turn keyword arguments into a full URL, e.g.
            build_url(city="Reno", state="NV")
            -> https://npiregistry.cms.hhs.gov/api/?version=2.1&city=Reno&state=NV

        **params collects any keyword arguments into a dictionary.
        """
        # Dictionary comprehension: keep only the params that actually have a value.
        clean = {key: value for key, value in params.items() if value is not None}

        # The registry requires version=2.1 on every request. We build a new dict
        # with version first, then everything else ("**clean" unpacks the dict).
        query = {"version": "2.1", **clean}

        # urlencode handles escaping, e.g. "Las Vegas" -> "Las+Vegas".
        return self.base_url + "?" + urlencode(query)

    def _get_results(self, url):
        """Send the GET request and return the list of raw provider records.
        The leading underscore means "internal helper, not for outside use"."""
        try:
            response = requests.get(url, timeout=self.timeout)
        except requests.RequestException as exc:
            # RequestException covers timeouts, DNS failures, refused connections...
            # "raise ... from exc" keeps the original error attached for debugging.
            raise NPIRegistryError(f"Could not reach NPI Registry: {exc}") from exc

        if response.status_code != 200:
            raise NPIRegistryError(f"NPI Registry returned HTTP {response.status_code}")

        data = response.json()  # parse the JSON text into Python dicts/lists

        # GOTCHA: the registry reports bad searches with HTTP 200 and an
        # "Errors" key instead of a 4xx status, so we must check the body too.
        if "Errors" in data:
            descriptions = [error.get("description", "unknown error") for error in data["Errors"]]
            raise NPIRegistryError("; ".join(descriptions))

        # .get("results", []) returns [] if there is no "results" key at all.
        return data.get("results", [])

    def search(self, state=None, city=None, postal_code=None, limit=10):
        """Search by location. Returns a list of raw registry dicts."""
        limit = min(limit, MAX_LIMIT)  # never ask for more than the registry allows
        url = self.build_url(state=state, city=city, postal_code=postal_code, limit=limit)
        return self._get_results(url)

    def get_by_npi(self, npi):
        """Look up one provider. Returns a raw dict, or None if not found."""
        results = self._get_results(self.build_url(number=npi))
        if results:
            return results[0]
        return None
