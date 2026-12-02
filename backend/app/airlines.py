"""Airline name matching, so "대한항공", "KE" and "Korean Air" all mean the same airline."""
from app.models import FlightOption

# canonical name -> IATA code and the names students actually type
AIRLINES: dict[str, tuple[str, tuple[str, ...]]] = {
    "Korean Air": ("KE", ("korean air", "korean", "대한항공", "대한")),
    "Air Premia": ("YP", ("air premia", "premia", "에어프레미아", "에어 프레미아")),
    "Asiana": ("OZ", ("asiana", "asiana airlines", "아시아나", "아시아나항공")),
    "United": ("UA", ("united", "united airlines", "유나이티드")),
    "Delta": ("DL", ("delta", "delta air lines", "델타")),
    "American": ("AA", ("american", "american airlines", "아메리칸")),
}


def canonical(name: str) -> str | None:
    """Map whatever the user said to our canonical airline name, or None if unknown."""
    key = name.strip().lower()
    for canon, (code, aliases) in AIRLINES.items():
        if key == canon.lower() or key == code.lower() or key in aliases:
            return canon
    return None


def operated_by(flight: FlightOption, preferred: list[str]) -> bool:
    """True if the flight's first leg is on one of the preferred airlines."""
    first_code = flight.flight_number.split()[0].upper()
    for canon in preferred:
        code, _ = AIRLINES[canon]
        if flight.airline.lower() == canon.lower() or first_code == code:
            return True
    return False
