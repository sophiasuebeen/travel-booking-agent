"""Departure date range rules, shared by the agent tool and the web form."""
from datetime import date, timedelta

MAX_RANGE_DAYS = 7  # departure days, counting both ends


def default_departure_range(move_in: date, today: date) -> tuple[date, date]:
    """The 7 departure days up to and including move-in day, never before today.

    Leaving Seoul on move-in day can still work: you land in New York earlier the
    same calendar day. Flights that miss the move-in time are filtered out later.
    """
    end = move_in
    start = max(end - timedelta(days=MAX_RANGE_DAYS - 1), today)
    return start, end


def complete_range(
    move_in: date, today: date, date_from: date | None, date_to: date | None
) -> tuple[date, date]:
    """Fill in whichever ends the user didn't give, keeping the range within 7 days."""
    if date_from is None and date_to is None:
        return default_departure_range(move_in, today)
    if date_from is None:
        return max(date_to - timedelta(days=MAX_RANGE_DAYS - 1), today), date_to
    if date_to is None:
        return date_from, min(date_from + timedelta(days=MAX_RANGE_DAYS - 1), move_in)
    return date_from, date_to
