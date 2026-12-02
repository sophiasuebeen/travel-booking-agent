"""Airports we fly into, with coordinates (OurAirports, public domain) and time zones."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Airport:
    code: str
    name: str
    lat: float
    lng: float
    tz: str
    # Airport pickup fee added to ride estimates. Rough assumption, verify before relying on it.
    pickup_fee_usd: float = 4.0


AIRPORTS: dict[str, Airport] = {
    a.code: a
    for a in [
        Airport("ICN", "Incheon International", 37.4691, 126.4510, "Asia/Seoul", 0.0),
        Airport("JFK", "John F. Kennedy International", 40.6394, -73.7793, "America/New_York", 2.50),
        Airport("EWR", "Newark Liberty International", 40.6894, -74.1705, "America/New_York", 0.0),
        Airport("BOS", "Boston Logan International", 42.3620, -71.0079, "America/New_York"),
        Airport("LAX", "Los Angeles International", 33.9425, -118.4080, "America/Los_Angeles"),
        Airport("SFO", "San Francisco International", 37.6198, -122.3748, "America/Los_Angeles"),
        Airport("OAK", "Oakland San Francisco Bay", 37.7201, -122.2212, "America/Los_Angeles"),
        Airport("SEA", "Seattle-Tacoma International", 47.4479, -122.3103, "America/Los_Angeles"),
        Airport("ORD", "Chicago O'Hare International", 41.9786, -87.9048, "America/Chicago"),
        Airport("IND", "Indianapolis International", 39.7173, -86.2944, "America/Indiana/Indianapolis"),
        Airport("PHL", "Philadelphia International", 39.8719, -75.2411, "America/New_York"),
        Airport("PIT", "Pittsburgh International", 40.4915, -80.2329, "America/New_York"),
        Airport("BWI", "Baltimore/Washington International", 39.1754, -76.6683, "America/New_York"),
        Airport("IAD", "Washington Dulles International", 38.9445, -77.4558, "America/New_York"),
        Airport("RDU", "Raleigh-Durham International", 35.8787, -78.7873, "America/New_York"),
        Airport("ATL", "Hartsfield-Jackson Atlanta International", 33.6367, -84.4281, "America/New_York"),
        Airport("DTW", "Detroit Metropolitan Wayne County", 42.2138, -83.3538, "America/Detroit"),
        Airport("CMH", "John Glenn Columbus International", 39.9980, -82.8919, "America/New_York"),
        Airport("MSP", "Minneapolis-Saint Paul International", 44.8801, -93.2217, "America/Chicago"),
        Airport("STL", "St. Louis Lambert International", 38.7487, -90.3700, "America/Chicago"),
        Airport("BNA", "Nashville International", 36.1245, -86.6782, "America/Chicago"),
        Airport("AUS", "Austin-Bergstrom International", 30.1975, -97.6620, "America/Chicago"),
        Airport("PHX", "Phoenix Sky Harbor International", 33.4353, -112.0059, "America/Phoenix"),
        Airport("SAN", "San Diego International", 32.7336, -117.1900, "America/Los_Angeles"),
    ]
}

AIRPORT_TZ = {code: a.tz for code, a in AIRPORTS.items()}
