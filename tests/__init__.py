import json
import os

# Absolute path to tests/fixtures, no matter which folder you run the tests from.
# __file__ is the path of THIS file; dirname strips the filename.
FIXTURES_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures")


def load_fixture(name):
    """Read tests/fixtures/<name>.json and return it as Python dicts/lists.
    These are saved sample registry responses, so tests never need the internet."""
    with open(os.path.join(FIXTURES_DIR, name + ".json")) as f:
        return json.load(f)
