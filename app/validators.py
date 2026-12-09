"""
Input checks. These are "pure functions": they only look at their arguments
and return an answer. No network, no database. That makes them the easiest
code in the project to unit test.
"""


def is_valid_npi(npi):
    """
    Return True if `npi` is a real-looking NPI.

    An NPI is 10 digits. The last digit is a "check digit" calculated from the
    first 9 using the Luhn algorithm (the same math credit cards use). Typos
    almost always break the check digit, so we can reject bad NPIs without
    asking the registry.

    CMS's rule: put the prefix "80840" in front of the first 9 digits, then
    run normal Luhn on that.
    """
    # isinstance guards against someone passing a number or None.
    # .isdigit() is True only if every character is 0-9.
    if not isinstance(npi, str) or len(npi) != 10 or not npi.isdigit():
        return False

    first_nine = npi[:9]          # slicing: characters 0..8
    check_digit = int(npi[9])     # the 10th character, as an int

    digits = "80840" + first_nine  # 14 digits total

    # Luhn: walk the digits from RIGHT to LEFT. Double every other digit,
    # starting with the rightmost one (because the check digit, which would
    # normally be "position 0", has been removed).
    total = 0
    for position, char in enumerate(reversed(digits)):
        d = int(char)
        if position % 2 == 0:     # positions 0, 2, 4... get doubled
            d = d * 2
            if d > 9:             # e.g. 7*2 = 14 -> 1 + 4 = 5, same as 14 - 9
                d = d - 9
        total += d

    # The check digit is whatever brings the total up to the next multiple of 10.
    expected = (10 - (total % 10)) % 10
    return expected == check_digit


def validate_search_params(state=None, city=None, postal_code=None):
    """
    Raise ValueError if the search can't be sent to the registry.
    Returns nothing if everything is fine.

    The NPI Registry rejects a search with no criteria, and it also rejects
    a search using ONLY a state, so we catch both here before wasting a
    network call.
    """
    if not state and not city and not postal_code:
        raise ValueError("Provide at least one of: state, city, postal_code")

    if state and not city and not postal_code:
        raise ValueError("State cannot be the only search criterion; add a city or postal_code")

    if state and (len(state) != 2 or not state.isalpha()):
        raise ValueError("State must be a 2-letter abbreviation like NV")

    if postal_code and (not postal_code.isdigit() or len(postal_code) not in (5, 9)):
        raise ValueError("Postal code must be 5 or 9 digits")
