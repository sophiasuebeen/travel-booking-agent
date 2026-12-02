"""Keys for the ADK session state. Values are JSON-serializable dicts.

The conversation moves through stages:
collecting -> choosing_flight -> choosing_hotel -> done
"""
STAGE = "stage"
TRIP = "trip"  # TripParams + school key
FLIGHT_OPTIONS = "flight_options"  # list[RankedFlight]
SELECTED_FLIGHT = "selected_flight"  # RankedFlight
HOTEL_OPTIONS = "hotel_options"  # list[HotelOption]
RIDE = "ride"  # RideEstimate
PLAN = "plan"  # ArrivalPlan
PLAN_ID = "plan_id"  # id in the plans table, or None if saving failed
