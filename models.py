"""Small domain classes and the fictional flight schedule."""

from dataclasses import asdict, dataclass, replace
from copy import deepcopy
from datetime import date, datetime, timedelta, timezone
from typing import Optional
from zoneinfo import ZoneInfo
from math import radians, sin, cos, asin, sqrt, ceil
from airports import AIRPORTS, AIRPORT_DETAILS, AIRPORT_SCHEDULE_IDS


# All prices are whole Indonesian rupiah, avoiding floating-point money errors.
BAGGAGE_PRICES = {0: 0, 15: 100_000, 25: 175_000}
SEATS = tuple(str(row) + letter for row in range(1, 9) for letter in "ABCDEF")
ROUTES = (
    ("AB101", "CGK", "DPS", "08:00", "10:50", 850_000),
    ("AB102", "DPS", "CGK", "12:00", "12:50", 850_000),
    ("AB201", "CGK", "SUB", "09:30", "11:00", 650_000),
    ("AB202", "SUB", "CGK", "14:00", "15:30", 650_000),
    ("AB301", "SUB", "DPS", "10:00", "12:00", 550_000),
    ("AB302", "DPS", "SUB", "16:00", "16:00", 550_000),
)
# Three independently bookable departures on every route. Original numbers stay valid.
ROUTES = ROUTES + tuple(
    (number[:-1] + str(int(number[-1]) + offset), origin, destination,
     (datetime.strptime(departure, "%H:%M") + timedelta(hours=hours - 12 if departure >= "16:00" else hours)).strftime("%H:%M"),
     (datetime.strptime(arrival, "%H:%M") + timedelta(hours=hours - 12 if departure >= "16:00" else hours)).strftime("%H:%M"),
     fare + increase)
    for offset, hours, increase in ((2, 4, 75_000), (4, 8, 125_000))
    for number, origin, destination, departure, arrival, fare in ROUTES
)

# Python supplies these products and prices to the browser. "standard" keeps old
# saved bookings and API clients readable with their original fare rules.
FARE_PRODUCTS = {
    "standard": {"name": "Economy Standard", "cabin": "Economy", "percent": 100,
                 "baggage": "No checked baggage included", "included_kg": 0, "refund_percent": 100},
    "eco_comfort": {"name": "Eco Comfort", "cabin": "Economy", "percent": 100,
                    "baggage": "1 × 23 kg", "included_kg": 23, "refund_percent": 75},
    "business_promo": {"name": "Business Promo", "cabin": "Business", "percent": 315,
                       "baggage": "2 × 32 kg", "included_kg": 64, "refund_percent": 0},
    "business_affordable": {"name": "Business Affordable", "cabin": "Business", "percent": 380,
                            "baggage": "2 × 32 kg", "included_kg": 64, "refund_percent": 0},
    "business_comfort": {"name": "Business Comfort", "cabin": "Business", "percent": 550,
                        "baggage": "2 × 32 kg", "included_kg": 64, "refund_percent": 75},
}



# Display an integer price as Indonesian rupiah.
def money(amount):
    """Format a whole-rupiah amount for display."""
    return "Rp {:,}".format(amount).replace(",", ".")


# Check that the travel date is valid and within the booking range.
def validate_travel_date(value):
    try:
        travel_date = date.fromisoformat(value)
    except (ValueError, TypeError):
        raise ValueError("Enter a valid date in YYYY-MM-DD format.")
    if value != travel_date.isoformat():
        raise ValueError("Use YYYY-MM-DD format.")
    if not date.today() <= travel_date <= date.today() + timedelta(days=365):
        raise ValueError("Choose today or a date within the next 365 days.")
    return travel_date


@dataclass(frozen=True)
class Flight:
    flight_id: str
    number: str
    origin: str
    destination: str
    travel_date: str
    departure: str
    arrival: str
    base_fare: int
    fare_family: str = "standard"
    # Explicit calendar-day offset for new schedules; legacy flights infer it.
    arrival_day_offset: Optional[int] = None

    # Read the baggage and refund rules for this fare.
    def product(self):
        if self.fare_family not in FARE_PRODUCTS:
            raise ValueError("Choose a valid fare family.")
        return dict(FARE_PRODUCTS[self.fare_family])

    # List the seats allowed in the selected cabin.
    def cabin_seats(self):
        if self.fare_family == "standard":
            return SEATS
        business = self.product()["cabin"] == "Business"
        return tuple(seat for seat in SEATS if (int(seat[:-1]) <= 2) == business)

    # Create a new flight using the chosen fare and its price.
    def with_fare(self, family):
        if not isinstance(family, str) or family not in FARE_PRODUCTS:
            raise ValueError("Choose a valid fare family.")
        if self.fare_family != "standard":
            raise ValueError("Select a fare from the original flight schedule.")
        return replace(self, fare_family=family, base_fare=self.base_fare * FARE_PRODUCTS[family]["percent"] // 100)

    # Return a separate dictionary that can be saved as JSON.
    def to_dict(self):
        return asdict(self)

    # Read or calculate the seat charge.
    def seat_fee(self, seat):
        if seat not in self.cabin_seats():
            raise ValueError("Choose an available seat in your selected cabin.")
        if self.fare_family != "standard":
            return 0
        # The first two rows and window seats have independent supplements.
        return (75_000 if int(seat[:-1]) <= 2 else 0) + (
            35_000 if seat[-1] in "AF" else 0
        )

    # Combine the departure date, time and airport time zone.
    def departure_moment(self):
        local = datetime.fromisoformat(self.travel_date + "T" + self.departure)
        return local.replace(tzinfo=ZoneInfo(AIRPORT_DETAILS[self.origin]["timezone"]))

    # Check whether the departure time has already been reached.
    def has_departed(self):
        """Use aware UTC times, so every Indonesian airport follows its local time."""
        return self.departure_moment().astimezone(timezone.utc) <= datetime.now(timezone.utc)

    # Stop a quote or booking when the flight has already departed.
    def check_not_departed(self):
        if self.has_departed():
            raise ValueError("This flight has already departed. Choose a later flight.")

    # Work out the local arrival date and time, including the next day.
    def arrival_moment(self):
        local = datetime.fromisoformat(self.travel_date + "T" + self.arrival)
        if self.arrival_day_offset is not None:
            local += timedelta(days=self.arrival_day_offset)
        arrival = local.replace(tzinfo=ZoneInfo(AIRPORT_DETAILS[self.destination]["timezone"]))
        if self.arrival_day_offset is None and arrival.astimezone(timezone.utc) < self.departure_moment().astimezone(timezone.utc):
            arrival += timedelta(days=1)
        return arrival


# Build the fictional flight schedule for the requested date.
def flights_on(travel_date):
    """Generate three fictional daily departures per route; no internet connection is needed."""
    validate_travel_date(travel_date)
    original = [
        Flight(number + "-" + travel_date, number, origin, destination,
               travel_date, departure, arrival, fare)
        for number, origin, destination, departure, arrival, fare in ROUTES
    ]
    # Keep all existing flight IDs/prices intact. Add three demo departures for
    # every remaining airport pair; these are not real airline services.
    existing = {(route[1], route[2]) for route in ROUTES}
    for origin in AIRPORTS:
        i = AIRPORT_SCHEDULE_IDS[origin]
        for destination in AIRPORTS:
            j = AIRPORT_SCHEDULE_IDS[destination]
            if origin == destination or (origin, destination) in existing:
                continue
            start, end = AIRPORT_DETAILS[origin], AIRPORT_DETAILS[destination]
            lat1, lat2 = radians(start["latitude"]), radians(end["latitude"])
            delta = radians(end["longitude"] - start["longitude"])
            distance = 12742 * asin(min(1, sqrt(sin((lat2-lat1)/2)**2 + cos(lat1)*cos(lat2)*sin(delta/2)**2)))
            minutes = max(45, ceil((distance / 780 * 60 + 30) / 5) * 5)
            base_fare = max(450_000, ceil((distance * 600 + 250_000) / 25_000) * 25_000)
            for k, hour in enumerate((6, 10, 14)):
                number = "SB{:02d}{:02d}{}".format(i, j, k+1)
                departure = datetime.fromisoformat(travel_date).replace(hour=hour, tzinfo=ZoneInfo(start["timezone"]))
                arrival = (departure.astimezone(timezone.utc) + timedelta(minutes=minutes)).astimezone(ZoneInfo(end["timezone"]))
                original.append(Flight(number + "-" + travel_date, number, origin, destination,
                                       travel_date, departure.strftime("%H:%M"), arrival.strftime("%H:%M"),
                                       base_fare + k * 75_000,
                                       arrival_day_offset=(arrival.date()-departure.date()).days))
    return original


class Booking:
    """A saved booking exposes read-only properties, not writable attributes.

    __seat and __return_seat are private. There are deliberately no public
    setters: reserve through AirlineBookingSystem, or cancel and book again.
    Nested dictionaries/lists are copied so editing a returned value cannot
    silently change the saved booking.
    """

    # Set up this object and load its starting data.
    def __init__(self, reference, passenger, flight, seat, baggage_kg, base_fare,
                 seat_fee, baggage_fee, total, status, created_at,
                 return_flight=None, return_seat=None, refund_amount=None,
                 passengers=None, payment=None):
        self.__reference = reference
        self.__passenger = passenger
        self.__flight = deepcopy(flight)
        self.__seat = seat
        self.__baggage_kg = baggage_kg
        self.__base_fare = base_fare
        self.__seat_fee = seat_fee
        self.__baggage_fee = baggage_fee
        self.__total = total
        self.__status = status
        self.__created_at = created_at
        self.__return_flight = deepcopy(return_flight)
        self.__return_seat = return_seat
        self.__refund_amount = refund_amount
        self.__passengers = deepcopy(passengers)
        self.__payment = deepcopy(payment)

    # A property lets other classes read a value, but supplies no setter.
    # Read the reference without allowing direct assignment.
    @property
    def reference(self):
        return self.__reference

    # Read the passenger without allowing direct assignment.
    @property
    def passenger(self):
        return self.__passenger

    # Read the flight without allowing direct assignment.
    @property
    def flight(self):
        return deepcopy(self.__flight)

    # Read the seat without allowing direct assignment.
    @property
    def seat(self):
        return self.__seat

    # Read the baggage kg without allowing direct assignment.
    @property
    def baggage_kg(self):
        return self.__baggage_kg

    # Read the base fare without allowing direct assignment.
    @property
    def base_fare(self):
        return self.__base_fare

    # Read or calculate the seat charge.
    @property
    def seat_fee(self):
        return self.__seat_fee

    # Read the baggage fee without allowing direct assignment.
    @property
    def baggage_fee(self):
        return self.__baggage_fee

    # Read the total without allowing direct assignment.
    @property
    def total(self):
        return self.__total

    # Read the status without allowing direct assignment.
    @property
    def status(self):
        return self.__status

    # Read the created at without allowing direct assignment.
    @property
    def created_at(self):
        return self.__created_at

    # Read the return flight without allowing direct assignment.
    @property
    def return_flight(self):
        return deepcopy(self.__return_flight)

    # Read the return seat without allowing direct assignment.
    @property
    def return_seat(self):
        return self.__return_seat

    # Read the refund amount without allowing direct assignment.
    @property
    def refund_amount(self):
        return self.__refund_amount

    # Read the passengers without allowing direct assignment.
    @property
    def passengers(self):
        return deepcopy(self.__passengers)

    # Read the payment without allowing direct assignment.
    @property
    def payment(self):
        return deepcopy(self.__payment)

    # Return a separate dictionary that can be saved as JSON.
    def to_dict(self):
        """Keep the original JSON keys; never expose private attribute names."""
        return {
            "reference": self.reference,
            "passenger": self.passenger,
            "flight": self.flight,
            "seat": self.seat,
            "baggage_kg": self.baggage_kg,
            "base_fare": self.base_fare,
            "seat_fee": self.seat_fee,
            "baggage_fee": self.baggage_fee,
            "total": self.total,
            "status": self.status,
            "created_at": self.created_at,
            "return_flight": self.return_flight,
            "return_seat": self.return_seat,
            "refund_amount": self.refund_amount,
            "passengers": self.passengers,
            "payment": self.payment,
        }

    # Make a cancelled copy without changing the saved booking yet.
    def cancelled_copy(self):
        """Create a cancellation record; the system saves it before replacing us."""
        if self.__status == "CANCELLED":
            raise ValueError("This booking is already cancelled.")
        details = self.to_dict()
        details["status"] = "CANCELLED"
        details["refund_amount"] = self.cancellation_refund()
        return Booking(**details)

    # Calculate the refund allowed by each booked fare.
    def cancellation_refund(self):
        return sum(leg["total"] * Flight(**leg["flight"]).product()["refund_percent"] // 100
                   for leg in self.legs())

    # Describe the outbound and optional return flight with their prices and seats.
    def legs(self):
        """Return the dated flight, seat and fare for each part of the journey."""
        if self.passengers is not None:
            from passengers import TravelParty
            party = TravelParty(self.passengers)
            outbound = Flight(**self.flight)
            inbound = Flight(**self.return_flight) if self.return_flight else None
            party.validate(outbound, inbound, require_names=True)
            if party.passengers[0].name != self.passenger or party.passengers[0].seat != self.seat:
                raise ValueError("Saved lead passenger does not match the group.")
            if party.passengers[0].return_seat != self.return_seat:
                raise ValueError("Saved lead return seat does not match the group.")
            result = [party.leg(outbound, self.baggage_kg)]
            if inbound:
                result.append(party.leg(inbound, self.baggage_kg, returning=True))
            return result
        result = []
        flights = [(self.flight, self.seat)]
        if self.return_flight is not None:
            flights.append((self.return_flight, self.return_seat))
        for snapshot, seat in flights:
            flight = Flight(**snapshot)
            seat_fee = flight.seat_fee(seat)
            baggage_fee = BAGGAGE_PRICES[self.baggage_kg]
            result.append({"flight": snapshot, "seat": seat, "base_fare": flight.base_fare,
                           "seat_fee": seat_fee, "baggage_fee": baggage_fee,
                           "total": flight.base_fare + seat_fee + baggage_fee})
        return result
