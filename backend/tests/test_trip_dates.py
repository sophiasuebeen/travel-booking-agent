from datetime import date

from app.trip_dates import complete_range, default_departure_range

TODAY = date(2026, 12, 2)
MOVE_IN = date(2027, 1, 5)


def test_default_is_seven_days_ending_on_move_in():
    assert default_departure_range(MOVE_IN, TODAY) == (date(2026, 12, 30), date(2027, 1, 5))


def test_default_never_starts_in_the_past():
    assert default_departure_range(date(2026, 12, 4), TODAY) == (TODAY, date(2026, 12, 4))


def test_complete_range_fills_the_missing_end():
    assert complete_range(MOVE_IN, TODAY, date(2026, 12, 28), None) == (date(2026, 12, 28), date(2027, 1, 3))
    assert complete_range(MOVE_IN, TODAY, None, date(2027, 1, 2)) == (date(2026, 12, 27), date(2027, 1, 2))
    assert complete_range(MOVE_IN, TODAY, date(2027, 1, 1), date(2027, 1, 3)) == (date(2027, 1, 1), date(2027, 1, 3))
