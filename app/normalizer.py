"""
Turns one raw NPI Registry record (deeply nested, lots of fields we don't
need) into a clean, flat Provider. This is the "better packaging" part.

A trimmed raw record looks like:
{
  "number": "1234567893",
  "enumeration_type": "NPI-1",            # NPI-1 = person, NPI-2 = organization
  "basic": {"first_name": "JANE", "last_name": "DOE", "credential": "MD", ...},
  "addresses": [
      {"address_purpose": "MAILING", ...},
      {"address_purpose": "LOCATION", "address_1": "...", "city": "...", ...}
  ],
  "taxonomies": [{"desc": "Family Medicine", "primary": true}, ...]
}
"""
from app.models import Provider


def _build_name(raw):
    """People get "FIRST LAST CREDENTIAL"; organizations get their org name."""
    basic = raw.get("basic", {})
    if raw.get("enumeration_type") == "NPI-2":
        return basic.get("organization_name", "UNKNOWN ORGANIZATION")

    parts = [basic.get("first_name"), basic.get("last_name"), basic.get("credential")]
    # Keep only the parts that exist, then glue them with spaces.
    # e.g. ["JANE", "DOE", None] -> "JANE DOE"
    name = " ".join(part for part in parts if part)
    return name or "UNKNOWN PROVIDER"


def _pick_location_address(raw):
    """Prefer the practice (LOCATION) address over the MAILING address.
    Returns a dict, or None if the record has no addresses at all."""
    addresses = raw.get("addresses", [])
    for addr in addresses:
        if addr.get("address_purpose") == "LOCATION":
            return addr
    if addresses:
        return addresses[0]  # fall back to whatever is there
    return None


def _pick_primary_specialty(raw):
    """Use the taxonomy marked primary; otherwise the first one listed."""
    taxonomies = raw.get("taxonomies", [])
    for tax in taxonomies:
        if tax.get("primary"):
            return tax.get("desc")
    if taxonomies:
        return taxonomies[0].get("desc")
    return None


def normalize(raw):
    """Convert one raw registry dict into a Provider object."""
    addr = _pick_location_address(raw) or {}  # "or {}" -> use an empty dict if None

    postal = addr.get("postal_code")
    if postal:
        postal = postal[:5]  # registry gives ZIP+4 like "895021234"; keep "89502"

    street = addr.get("address_1")
    if street and addr.get("address_2"):
        street = street + ", " + addr["address_2"]  # e.g. "123 MAIN ST, SUITE 200"

    if raw.get("enumeration_type") == "NPI-2":
        provider_type = "organization"
    else:
        provider_type = "individual"

    return Provider(
        npi=str(raw.get("number", "")),  # the registry sends the NPI as a number
        name=_build_name(raw),
        provider_type=provider_type,
        specialty=_pick_primary_specialty(raw),
        address=street,
        city=addr.get("city"),
        state=addr.get("state"),
        postal_code=postal,
        phone=addr.get("telephone_number"),
    )
