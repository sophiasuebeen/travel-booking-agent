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
    # Local school identification icons; provenance is in web/public/images/schools/sources.json.
    # The web app falls back to an initials badge when an icon is unavailable.
    logo_url: str | None = None

    @property
    def hotel_query(self) -> str:
        return f"hotels near {self.name}"


NY, LA, CHI = "America/New_York", "America/Los_Angeles", "America/Chicago"

SCHOOLS: dict[str, School] = {
    s.key: s
    for s in [
        School("NYU", "New York University", "70 Washington Square S, New York, NY 10012",
               40.7309, -73.9976, NY, ("JFK", "EWR"), ("뉴욕대", "new york university"), "manhattan",
               logo_url="/images/schools/nyu.png"),
        School("COLUMBIA", "Columbia University", "116th St & Broadway, New York, NY 10027",
               40.8081, -73.9639, NY, ("JFK", "EWR"), ("컬럼비아", "columbia university"), "manhattan",
               logo_url="/images/schools/columbia.png"),
        School("BU", "Boston University", "1 Silber Way, Boston, MA 02215",
               42.3505, -71.1072, NY, ("BOS",), ("보스턴대", "보스턴 유니버시티", "boston university"),
               logo_url="/images/schools/bu.png"),
        School("HARVARD", "Harvard University", "Harvard Yard, Cambridge, MA 02138",
               42.3741, -71.1167, NY, ("BOS",), ("하버드", "harvard university"),
               logo_url="/images/schools/harvard.png"),
        School("MIT", "Massachusetts Institute of Technology", "77 Massachusetts Ave, Cambridge, MA 02139",
               42.3583, -71.0966, NY, ("BOS",), ("엠아이티", "massachusetts institute of technology"),
               logo_url="/images/schools/mit.png"),
        School("UCLA", "University of California, Los Angeles", "405 Hilgard Ave, Los Angeles, CA 90095",
               34.0709, -118.4469, LA, ("LAX",), ("유씨엘에이", "ucla"),
               logo_url="/images/schools/ucla.png"),
        School("USC", "University of Southern California", "University Park, Los Angeles, CA 90089",
               34.0219, -118.2859, LA, ("LAX",), ("유에스씨", "university of southern california"),
               logo_url="/images/schools/usc.png"),
        School("BERKELEY", "University of California, Berkeley", "Sather Tower, Berkeley, CA 94720",
               37.8721, -122.2578, LA, ("SFO", "OAK"), ("버클리", "uc berkeley", "cal"),
               logo_url="/images/schools/berkeley.png"),
        School("UW", "University of Washington", "1410 NE Campus Pkwy, Seattle, WA 98195",
               47.6554, -122.3002, LA, ("SEA",), ("워싱턴대", "university of washington", "uw seattle"),
               logo_url="/images/schools/uw.png"),
        School("UIUC", "University of Illinois Urbana-Champaign", "1401 W Green St, Urbana, IL 61801",
               40.1104, -88.2274, CHI, ("ORD",), ("일리노이", "uiuc", "university of illinois"),
               logo_url="/images/schools/uiuc.png"),
        # Campus is on Eastern time even though O'Hare (Chicago) is on Central time.
        School("PURDUE", "Purdue University", "610 Purdue Mall, West Lafayette, IN 47907",
               40.4300, -86.9264, "America/Indiana/Indianapolis", ("IND", "ORD"), ("퍼듀", "purdue university"),
               logo_url="/images/schools/purdue.png"),
        # Added 2026-12-03. Coordinates from OpenStreetMap (Nominatim), checked against a
        # central campus landmark where the search hit an outlying building.
        School("TUFTS", "Tufts University", "Tufts University, Medford, MA 02144",
               42.4064, -71.1181, NY, ("BOS",), ("터프츠", "tufts", "tufts university"),
               logo_url="/images/schools/tufts.png"),
        School("NORTHEASTERN", "Northeastern University", "360 Huntington Ave, Boston, MA 02115",
               42.3390, -71.0894, NY, ("BOS",), ("노스이스턴", "northeastern", "northeastern university"),
               logo_url="/images/schools/northeastern.png"),
        School("BROWN", "Brown University", "Brown University, Providence, RI 02912",
               41.8186, -71.4088, NY, ("BOS",), ("브라운", "brown", "brown university"),
               logo_url="/images/schools/brown.png"),
        # Yale and Cornell are far from the airports we search; long transfers suggest a shuttle bus.
        School("YALE", "Yale University", "Yale University, New Haven, CT 06510",
               41.3136, -72.9232, NY, ("JFK",), ("예일", "yale", "yale university"),
               logo_url="/images/schools/yale.png"),
        School("CORNELL", "Cornell University", "Ho Plaza, Ithaca, NY 14850",
               42.4476, -76.4850, NY, ("JFK", "EWR"), ("코넬", "cornell", "cornell university"),
               logo_url="/images/schools/cornell.png"),
        School("RUTGERS", "Rutgers University-New Brunswick", "83 Somerset St, New Brunswick, NJ 08901",
               40.4988, -74.4463, NY, ("EWR", "JFK"), ("럿거스", "rutgers", "rutgers university"),
               logo_url="/images/schools/rutgers.png"),
        School("PRINCETON", "Princeton University", "Princeton University, Princeton, NJ 08540",
               40.3387, -74.6584, NY, ("EWR", "PHL"), ("프린스턴", "princeton", "princeton university"),
               logo_url="/images/schools/princeton.png"),
        School("UPENN", "University of Pennsylvania", "University of Pennsylvania, Philadelphia, PA 19104",
               39.9522, -75.1956, NY, ("PHL",), ("유펜", "펜실베이니아대", "upenn", "university of pennsylvania"),
               logo_url="/images/schools/upenn.png"),
        School("CMU", "Carnegie Mellon University", "Carnegie Mellon University, Pittsburgh, PA 15213",
               40.4439, -79.9428, NY, ("PIT",), ("카네기멜론", "카네기 멜론", "carnegie mellon", "carnegie mellon university"),
               logo_url="/images/schools/cmu.png"),
        School("JHU", "Johns Hopkins University", "3400 N Charles St, Baltimore, MD 21218",
               39.3302, -76.6219, NY, ("BWI", "IAD"), ("존스홉킨스", "존스 홉킨스", "johns hopkins", "johns hopkins university"),
               logo_url="/images/schools/jhu.png"),
        School("UMD", "University of Maryland", "7649 Library Ln, College Park, MD 20742",
               38.9859, -76.9451, NY, ("IAD", "BWI"), ("메릴랜드대", "umd", "university of maryland"),
               logo_url="/images/schools/umd.png"),
        School("GEORGETOWN", "Georgetown University", "3700 O St NW, Washington, DC 20057",
               38.9089, -77.0746, NY, ("IAD", "BWI"), ("조지타운", "georgetown", "georgetown university"),
               logo_url="/images/schools/georgetown.png"),
        School("DUKE", "Duke University", "Duke University, Durham, NC 27708",
               36.0002, -78.9442, NY, ("RDU",), ("듀크", "duke", "duke university"),
               logo_url="/images/schools/duke.png"),
        School("GATECH", "Georgia Institute of Technology", "Georgia Tech, Atlanta, GA 30332",
               33.7761, -84.3988, NY, ("ATL",), ("조지아텍", "georgia tech", "georgia institute of technology"),
               logo_url="/images/schools/gatech.png"),
        School("EMORY", "Emory University", "201 Dowman Dr, Atlanta, GA 30322",
               33.7969, -84.3237, NY, ("ATL",), ("에모리", "emory", "emory university"),
               logo_url="/images/schools/emory.png"),
        School("UMICH", "University of Michigan", "500 S State St, Ann Arbor, MI 48109",
               42.2942, -83.7100, "America/Detroit", ("DTW",), ("미시간대", "umich", "university of michigan"),
               logo_url="/images/schools/umich.png"),
        School("OHIO-STATE", "The Ohio State University", "281 W Lane Ave, Columbus, OH 43210",
               40.0057, -83.0287, NY, ("CMH",), ("오하이오주립대", "ohio state", "ohio state university", "the ohio state university"),
               logo_url="/images/schools/ohio-state.png"),
        School("NORTHWESTERN", "Northwestern University", "633 Clark St, Evanston, IL 60208",
               42.0557, -87.6753, CHI, ("ORD",), ("노스웨스턴", "northwestern", "northwestern university"),
               logo_url="/images/schools/northwestern.png"),
        School("UCHICAGO", "University of Chicago", "University of Chicago, Chicago, IL 60637",
               41.7875, -87.5904, CHI, ("ORD",), ("시카고대", "유시카고", "uchicago", "university of chicago"),
               logo_url="/images/schools/uchicago.png"),
        School("UW-MADISON", "University of Wisconsin-Madison", "500 Lincoln Dr, Madison, WI 53706",
               43.0754, -89.4044, CHI, ("ORD",), ("위스콘신대", "wisconsin", "uw madison", "university of wisconsin"),
               logo_url="/images/schools/uw-madison.png"),
        School("UMN", "University of Minnesota", "84 Church St SE, Minneapolis, MN 55455",
               44.9765, -93.2354, CHI, ("MSP",), ("미네소타대", "umn", "university of minnesota"),
               logo_url="/images/schools/umn.png"),
        School("WASHU", "Washington University in St. Louis", "1 Brookings Dr, St. Louis, MO 63130",
               38.6472, -90.3084, CHI, ("STL",), ("세인트루이스 워싱턴대", "와슈", "washu", "wustl", "washington university in st. louis"),
               logo_url="/images/schools/washu.png"),
        School("VANDERBILT", "Vanderbilt University", "2201 West End Ave, Nashville, TN 37235",
               36.1438, -86.8028, CHI, ("BNA",), ("밴더빌트", "vanderbilt", "vanderbilt university"),
               logo_url="/images/schools/vanderbilt.png"),
        School("UT-AUSTIN", "University of Texas at Austin", "University of Texas at Austin, Austin, TX 78712",
               30.2851, -97.7339, CHI, ("AUS",), ("텍사스대", "유티오스틴", "ut austin", "university of texas at austin"),
               logo_url="/images/schools/ut-austin.png"),
        # Arizona doesn't observe daylight saving time.
        School("ASU", "Arizona State University", "1151 S Forest Ave, Tempe, AZ 85281",
               33.4213, -111.9332, "America/Phoenix", ("PHX",), ("애리조나주립대", "asu", "arizona state", "arizona state university"),
               logo_url="/images/schools/asu.png"),
        School("STANFORD", "Stanford University", "450 Jane Stanford Way, Stanford, CA 94305",
               37.4313, -122.1694, LA, ("SFO",), ("스탠퍼드", "스탠포드", "stanford", "stanford university"),
               logo_url="/images/schools/stanford.png"),
        School("UCSD", "University of California, San Diego", "9500 Gilman Dr, San Diego, CA 92093",
               32.8792, -117.2311, LA, ("SAN", "LAX"), ("유씨에스디", "uc san diego", "ucsd"),
               logo_url="/images/schools/ucsd.png"),
        School("UCI", "University of California, Irvine", "Campus Dr, Irvine, CA 92612",
               33.6429, -117.8402, LA, ("LAX",), ("유씨어바인", "uc irvine", "uci"),
               logo_url="/images/schools/uci.png"),
    ]
}


def get_school(name: str) -> School:
    """Find a school by key, full name or a common alias (Korean or English)."""
    key = name.strip().lower()
    for s in SCHOOLS.values():
        if key in (s.key.lower(), s.name.lower(), *s.aliases):
            return s
    raise ValueError(f"unsupported school: {name}. Supported: {', '.join(SCHOOLS)}")
