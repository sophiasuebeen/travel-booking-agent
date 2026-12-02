"""Schools we support. v1: NYU only."""
from dataclasses import dataclass


@dataclass(frozen=True)
class School:
    key: str
    name: str
    address: str
    lat: float
    lng: float
    hotel_query: str  # Google Hotels search text
    tz: str = "America/New_York"


SCHOOLS: dict[str, School] = {
    "NYU": School(
        key="NYU",
        name="New York University",
        address="70 Washington Square S, New York, NY 10012",
        lat=40.7308,  # Washington Square Park
        lng=-73.9973,
        hotel_query="hotels near Washington Square Park, New York",
    ),
}


def get_school(key: str) -> School:
    school = SCHOOLS.get(key.upper())
    if school is None:
        raise ValueError(f"unsupported school: {key}. Supported: {', '.join(SCHOOLS)}")
    return school
