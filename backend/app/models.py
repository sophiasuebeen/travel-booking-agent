"""Pydantic schemas shared by tools, the agent and the API."""
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field, computed_field, field_validator


def _require_aware(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("datetime must be timezone-aware")
    return value


class FlightOption(BaseModel):
    """One normalized flight from the search results."""

    airline: str
    flight_number: str
    origin: str
    destination: str
    departs_at: datetime  # origin airport local time
    arrives_at: datetime  # destination airport local time
    stops: int = Field(ge=0)
    layovers: list[str] = []  # e.g. ["SFO 5h04m", "IAD 5h01m"]
    longest_layover_min: int = 0
    price_usd: float = Field(ge=0)
    booking_url: str | None = None

    _check_departs = field_validator("departs_at")(_require_aware)
    _check_arrives = field_validator("arrives_at")(_require_aware)

    @property
    def is_direct(self) -> bool:
        return self.stops == 0


class RankedFlight(BaseModel):
    """A flight scored by the total arrival cost, not just the ticket price."""

    flight: FlightOption
    effective_flight_usd: float  # price + direct premium for connecting flights
    hotel_nights: int
    hotel_usd: float  # estimated from a nightly rate before the hotel search
    ride_mid_usd: float
    total_usd: float  # real money: ticket + hotel + ride
    score_usd: float = 0.0  # what we rank by: total + nonstop premium for connecting flights
    reason: str = ""  # for the model (English)
    reason_ko: str = ""  # for the web UI (Korean); same facts as `reason`

    def summary(self) -> str:
        """One line for the model."""
        f = self.flight
        stops = "direct" if f.is_direct else f"{f.stops} stop(s)"
        if f.layovers:
            stops += f" via {', '.join(f.layovers)}"
        return (
            f"{f.airline} {f.flight_number}: {f.origin} {f.departs_at:%m/%d %H:%M} -> "
            f"{f.destination} {f.arrives_at:%m/%d %H:%M}, {stops}, ticket ${f.price_usd:.0f}, "
            f"{self.hotel_nights} hotel night(s), est. total ~${self.total_usd:.0f}. {self.reason}"
        ).strip()


class HotelOption(BaseModel):
    """One hotel near school for the nights before move-in."""

    name: str
    nightly_usd: float = Field(ge=0)  # lowest rate including taxes and fees
    nights: int = Field(ge=0)
    walk_minutes: int | None = None
    rating: float | None = None
    booking_url: str | None = None

    @computed_field  # included in JSON for the web UI
    @property
    def total_usd(self) -> float:
        return self.nightly_usd * self.nights

    def summary(self) -> str:
        """One line for the model."""
        walk = f", {self.walk_minutes} min walk to school" if self.walk_minutes is not None else ""
        rating = f", rated {self.rating}" if self.rating else ""
        return (
            f"{self.name}: ${self.nightly_usd:.0f}/night x {self.nights} = ${self.total_usd:.0f}"
            f"{walk}{rating}"
        )


class RideEstimate(BaseModel):
    """Estimated airport ride. Always a range, never a single price."""

    from_airport: str
    vehicle: Literal["UberX", "UberXL"]
    low_usd: int
    high_usd: int
    duration_min: int
    late_night: bool
    long_transfer: bool = False  # far from the airport; a shuttle bus is often the practical choice
    destination: str = ""
    deeplink: str

    @computed_field  # included in JSON for the web UI
    @property
    def mid_usd(self) -> float:
        return (self.low_usd + self.high_usd) / 2

    def summary(self) -> str:
        """One line for the model."""
        night = ", late-night pricing likely" if self.late_night else ""
        far = ", long transfer: an airport shuttle bus is usually much cheaper" if self.long_transfer else ""
        return (
            f"{self.vehicle} from {self.from_airport}: about ${self.low_usd}-{self.high_usd}, "
            f"~{self.duration_min} min{night}{far}"
        )


class TripParams(BaseModel):
    """What the student told us about their trip."""

    date_from: date
    date_to: date
    origins: list[str] = ["ICN"]
    destinations: list[str] = ["JFK", "EWR"]
    move_in_at: datetime  # in the campus time zone
    school: str = "NYU"  # key in app.schools.SCHOOLS
    school_address: str
    large_suitcases: int = Field(default=2, ge=0)
    buffer_min: int = Field(default=90, ge=0)

    _check_move_in = field_validator("move_in_at")(_require_aware)


class ArrivalPlan(BaseModel):
    """Final plan: chosen flight, hotel and ride, with the total cost."""

    flight: FlightOption
    hotel: HotelOption | None  # None when arriving on move-in day
    ride: RideEstimate

    @computed_field  # included in JSON for the web UI
    @property
    def total_usd(self) -> float:
        hotel = self.hotel.total_usd if self.hotel else 0.0
        return self.flight.price_usd + hotel + self.ride.mid_usd
