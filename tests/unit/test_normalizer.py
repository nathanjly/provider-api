"""
Unit tests for normalizer.py. No mocking needed: normalize() is a pure
function, so we just feed it sample dicts and check the Provider it returns.
"""
import unittest

from app.models import Provider
from app.normalizer import normalize
from tests import load_fixture


class TestNormalizeIndividual(unittest.TestCase):
    def setUp(self):
        raw = load_fixture("individual")["results"][0]
        self.provider = normalize(raw)

    def test_returns_provider_object(self):
        self.assertIsInstance(self.provider, Provider)

    def test_npi_becomes_string(self):
        # The registry sends 1234567893 as a NUMBER; we always return a string.
        self.assertEqual(self.provider.npi, "1234567893")

    def test_name_includes_credential(self):
        self.assertEqual(self.provider.name, "JANE DOE MD")

    def test_type_is_individual(self):
        self.assertEqual(self.provider.provider_type, "individual")

    def test_uses_location_not_mailing_address(self):
        self.assertEqual(self.provider.address, "1155 MILL ST, SUITE 200")
        self.assertEqual(self.provider.phone, "775-555-0123")

    def test_zip_trimmed_to_five_digits(self):
        self.assertEqual(self.provider.postal_code, "89502")

    def test_primary_taxonomy_chosen(self):
        # "Family Medicine" is marked primary even though it's listed second.
        self.assertEqual(self.provider.specialty, "Family Medicine")


class TestNormalizeOrganization(unittest.TestCase):
    def test_organization_fields(self):
        raw = load_fixture("organization")["results"][0]
        provider = normalize(raw)
        self.assertEqual(provider.name, "SIERRA FAMILY CLINIC")
        self.assertEqual(provider.provider_type, "organization")
        self.assertEqual(provider.address, "75 PRINGLE WAY")  # no address_2


class TestNormalizeMessyData(unittest.TestCase):
    def test_missing_everything_does_not_crash(self):
        provider = normalize({"number": 1234567893})
        self.assertEqual(provider.name, "UNKNOWN PROVIDER")
        self.assertIsNone(provider.address)
        self.assertIsNone(provider.specialty)
        self.assertIsNone(provider.postal_code)

    def test_falls_back_to_first_address_and_taxonomy(self):
        raw = {
            "number": 1234567893,
            "enumeration_type": "NPI-1",
            "basic": {"first_name": "JOHN", "last_name": "SMITH"},
            "addresses": [{"address_purpose": "MAILING", "address_1": "PO BOX 5", "city": "SPARKS"}],
            "taxonomies": [{"desc": "Dentist", "primary": False}],
        }
        provider = normalize(raw)
        self.assertEqual(provider.name, "JOHN SMITH")   # no credential
        self.assertEqual(provider.address, "PO BOX 5")  # only address available
        self.assertEqual(provider.specialty, "Dentist") # nothing marked primary

    def test_organization_without_name(self):
        provider = normalize({"number": 1987654328, "enumeration_type": "NPI-2", "basic": {}})
        self.assertEqual(provider.name, "UNKNOWN ORGANIZATION")


if __name__ == "__main__":
    unittest.main()
