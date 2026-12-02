"""Turn an arrival plan into calendar events and an iCalendar (.ics) file. Pure functions, no I/O.

Apple Calendar, Google Calendar and Outlook all import .ics. Times are written in
UTC, so each calendar shows them in the viewer's own time zone.
"""
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone

from app.models import ArrivalPlan
from app.tools.plan import check_in_date

PRODID = "-//arrival//arrival plan//EN"
MOVE_IN_DURATION = timedelta(hours=2)


@dataclass(frozen=True)
class CalendarEvent:
    key: str  # stable per plan, so re-importing updates instead of duplicating
    title: str
    start: datetime | date  # date = all-day
    end: datetime | date  # exclusive for all-day events, as iCalendar expects
    location: str = ""
    description: str = ""
    alarm_before: timedelta | None = None


def plan_events(
    plan: ArrivalPlan, move_in_at: datetime, buffer_min: int, school_address: str
) -> list[CalendarEvent]:
    """Flight, airport ride, hotel stay (all-day) and move-in, in time order."""
    f, ride, hotel = plan.flight, plan.ride, plan.hotel
    leave = f.arrives_at + timedelta(minutes=buffer_min)
    events = [
        CalendarEvent(
            key="flight",
            title=f"Flight {f.origin} → {f.destination} ({f.airline} {f.flight_number})",
            start=f.departs_at,
            end=f.arrives_at,
            location=f"{f.origin} airport",
            description=f"Ticket ${f.price_usd:,.0f}" + (f"\n{f.booking_url}" if f.booking_url else ""),
            alarm_before=timedelta(hours=3),  # time to leave for the airport
        ),
        CalendarEvent(
            key="ride",
            title=f"{ride.vehicle} from {f.destination} to {hotel.name if hotel else 'campus'}",
            start=leave,
            end=leave + timedelta(minutes=ride.duration_min),
            location=f"{f.destination} airport",
            description=(
                f"Leave after immigration and bags ({buffer_min} min buffer). "
                f"Estimated ${ride.low_usd}-{ride.high_usd}.\n{ride.deeplink}"
            ),
        ),
    ]
    if hotel:
        events.append(
            CalendarEvent(
                key="hotel",
                title=f"Hotel: {hotel.name} ({hotel.nights} night{'s' if hotel.nights != 1 else ''})",
                start=check_in_date(f.arrives_at, move_in_at),
                end=move_in_at.date(),
                location=hotel.name,
                description=hotel.booking_url or "",
            )
        )
    events.append(
        CalendarEvent(
            key="move-in",
            title="Dorm move-in",
            start=move_in_at,
            end=move_in_at + MOVE_IN_DURATION,
            location=school_address,
            alarm_before=timedelta(days=1),
        )
    )
    return events


def _escape(text: str) -> str:
    return (
        text.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")
    )


def _fold(line: str) -> str:
    """Split lines longer than 75 octets (RFC 5545 3.1), without breaking UTF-8 characters."""
    out, current = [], b""
    for ch in line:
        encoded = ch.encode()
        limit = 75 if not out else 74  # continuation lines start with a space
        if len(current) + len(encoded) > limit:
            out.append(current.decode())
            current = b""
        current += encoded
    out.append(current.decode())
    return "\r\n ".join(out)


def _when(name: str, value: datetime | date) -> str:
    if isinstance(value, datetime):
        return f"{name}:{value.astimezone(timezone.utc):%Y%m%dT%H%M%SZ}"
    return f"{name};VALUE=DATE:{value:%Y%m%d}"


def _duration(delta: timedelta) -> str:
    minutes = int(delta.total_seconds() // 60)
    if minutes % (24 * 60) == 0:
        return f"-P{minutes // (24 * 60)}D"
    if minutes % 60 == 0:
        return f"-PT{minutes // 60}H"
    return f"-PT{minutes}M"


def to_ics(events: list[CalendarEvent], uid_prefix: str, now: datetime) -> str:
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", f"PRODID:{PRODID}", "CALSCALE:GREGORIAN", "METHOD:PUBLISH"]
    stamp = _when("DTSTAMP", now)
    for e in events:
        lines += [
            "BEGIN:VEVENT",
            f"UID:{uid_prefix}-{e.key}@arrival",
            stamp,
            _when("DTSTART", e.start),
            _when("DTEND", e.end),
            f"SUMMARY:{_escape(e.title)}",
        ]
        if e.location:
            lines.append(f"LOCATION:{_escape(e.location)}")
        if e.description:
            lines.append(f"DESCRIPTION:{_escape(e.description)}")
        if e.alarm_before:
            lines += [
                "BEGIN:VALARM",
                "ACTION:DISPLAY",
                f"DESCRIPTION:{_escape(e.title)}",
                f"TRIGGER:{_duration(e.alarm_before)}",
                "END:VALARM",
            ]
        lines.append("END:VEVENT")
    lines.append("END:VCALENDAR")
    return "\r\n".join(_fold(line) for line in lines) + "\r\n"
