"""Schools we support: popular US campuses for Korean students.

Adding a school is a data change: campus coordinates, the airports to search,
and the campus time zone. Coordinates come from OpenStreetMap (Nominatim) and
point at the middle of the main campus.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class School:
    key: str
    name: str
    address: str
    lat: float
    lng: float
    tz: str
    airports: tuple[str, ...]
    aliases: tuple[str, ...] = ()
    # Measured airport routes exist for some areas (see estimate_ride.ROUTES); others use a formula.
    ride_area: str | None = None
    # University logos are trademarks; set this only to an image you're allowed to use.
    # The web app shows an initials badge when it's None.
    logo_url: str | None = None

    @property
    def hotel_query(self) -> str:
        return f"hotels near {self.name}"


NY, LA, CHI = "America/New_York", "America/Los_Angeles", "America/Chicago"

SCHOOLS: dict[str, School] = {
    s.key: s
    for s in [
        School("NYU", "New York University", "70 Washington Square S, New York, NY 10012",
               40.7309, -73.9976, NY, ("JFK", "EWR"), ("뉴욕대", "new york university"), "manhattan"),
        School("COLUMBIA", "Columbia University", "116th St & Broadway, New York, NY 10027",
               40.8081, -73.9639, NY, ("JFK", "EWR"), ("컬럼비아", "columbia university"), "manhattan"),
        School("BU", "Boston University", "1 Silber Way, Boston, MA 02215",
               42.3505, -71.1072, NY, ("BOS",), ("보스턴대", "보스턴 유니버시티", "boston university")),
        School("HARVARD", "Harvard University", "Harvard Yard, Cambridge, MA 02138",
               42.3741, -71.1167, NY, ("BOS",), ("하버드", "harvard university")),
        School("MIT", "Massachusetts Institute of Technology", "77 Massachusetts Ave, Cambridge, MA 02139",
               42.3583, -71.0966, NY, ("BOS",), ("엠아이티", "massachusetts institute of technology")),
        School("UCLA", "University of California, Los Angeles", "405 Hilgard Ave, Los Angeles, CA 90095",
               34.0709, -118.4469, LA, ("LAX",), ("유씨엘에이", "ucla")),
        School("USC", "University of Southern California", "University Park, Los Angeles, CA 90089",
               34.0219, -118.2859, LA, ("LAX",), ("유에스씨", "university of southern california")),
        School("BERKELEY", "University of California, Berkeley", "Sather Tower, Berkeley, CA 94720",
               37.8721, -122.2578, LA, ("SFO", "OAK"), ("버클리", "uc berkeley", "cal")),
        School("UW", "University of Washington", "1410 NE Campus Pkwy, Seattle, WA 98195",
               47.6554, -122.3002, LA, ("SEA",), ("워싱턴대", "university of washington", "uw seattle")),
        School("UIUC", "University of Illinois Urbana-Champaign", "1401 W Green St, Urbana, IL 61801",
               40.1104, -88.2274, CHI, ("ORD",), ("일리노이", "uiuc", "university of illinois")),
        # Campus is on Eastern time even though O'Hare (Chicago) is on Central time.
        School("PURDUE", "Purdue University", "610 Purdue Mall, West Lafayette, IN 47907",
               40.4300, -86.9264, "America/Indiana/Indianapolis", ("IND", "ORD"), ("퍼듀", "purdue university")),
    ]
}


def get_school(name: str) -> School:
    """Find a school by key, full name or a common alias (Korean or English)."""
    key = name.strip().lower()
    for s in SCHOOLS.values():
        if key in (s.key.lower(), s.name.lower(), *s.aliases):
            return s
    raise ValueError(f"unsupported school: {name}. Supported: {', '.join(SCHOOLS)}")
