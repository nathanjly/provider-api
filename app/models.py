"""
The shape of the data our API returns.

Pydantic's BaseModel turns a plain class into a "data contract":
- When you create Provider(...), Pydantic checks every field has the right type.
- FastAPI uses these classes to convert Python objects to JSON automatically,
  and to draw the schemas on the /docs page.
"""
from typing import Optional

from pydantic import BaseModel


class Provider(BaseModel):
    npi: str                          # 10-digit National Provider Identifier
    name: str                         # "JANE DOE MD" or "RENOWN REGIONAL MEDICAL CENTER"
    provider_type: str                # "individual" or "organization"
    specialty: Optional[str] = None   # Optional[str] means "a string OR None"
    address: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    postal_code: Optional[str] = None
    phone: Optional[str] = None
