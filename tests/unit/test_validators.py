"""
Unit tests for validators.py.

How unittest works:
- Make a class that inherits from unittest.TestCase.
- Every method whose name starts with "test_" is run as a separate test.
- self.assertTrue / assertEqual / assertRaises check results; if a check
  fails, that test fails and the rest keep running.
"""
import unittest

from app.validators import is_valid_npi, validate_search_params


class TestIsValidNpi(unittest.TestCase):
    def test_known_valid_npi(self):
        # 1234567893 is CMS's own example of a valid NPI.
        self.assertTrue(is_valid_npi("1234567893"))

    def test_another_valid_npi(self):
        self.assertTrue(is_valid_npi("1987654328"))

    def test_wrong_check_digit(self):
        # Same first 9 digits, wrong last digit -> Luhn check fails.
        self.assertFalse(is_valid_npi("1234567890"))

    def test_too_short(self):
        self.assertFalse(is_valid_npi("123456789"))

    def test_too_long(self):
        self.assertFalse(is_valid_npi("12345678934"))

    def test_contains_letters(self):
        self.assertFalse(is_valid_npi("12345A7893"))

    def test_not_a_string(self):
        self.assertFalse(is_valid_npi(1234567893))
        self.assertFalse(is_valid_npi(None))


class TestValidateSearchParams(unittest.TestCase):
    def test_city_and_state_ok(self):
        # No exception means the input is valid; the function returns None.
        self.assertIsNone(validate_search_params(state="NV", city="Reno"))

    def test_postal_code_alone_ok(self):
        self.assertIsNone(validate_search_params(postal_code="89502"))

    def test_nine_digit_postal_code_ok(self):
        self.assertIsNone(validate_search_params(postal_code="895021576"))

    def test_no_criteria_rejected(self):
        # assertRaises as a "with" block: the test passes only if the code
        # inside raises ValueError.
        with self.assertRaises(ValueError):
            validate_search_params()

    def test_state_alone_rejected(self):
        with self.assertRaises(ValueError):
            validate_search_params(state="NV")

    def test_bad_state_format_rejected(self):
        with self.assertRaises(ValueError):
            validate_search_params(state="Nevada", city="Reno")

    def test_bad_postal_code_rejected(self):
        with self.assertRaises(ValueError):
            validate_search_params(postal_code="8950")
        with self.assertRaises(ValueError):
            validate_search_params(postal_code="ABCDE")


# Lets you run this one file directly: python -m tests.unit.test_validators
if __name__ == "__main__":
    unittest.main()
