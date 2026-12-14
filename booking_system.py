"""Booking rules, pricing, persistence and electronic ticket generation."""

from datetime import datetime
from pathlib import Path
from uuid import uuid4

from models import AIRPORTS, BAGGAGE_PRICES, SEATS, Booking, Flight, flights_on, money
from storage import BookingStore, StorageError
from passengers import TravelParty
from payments import Payment


class AirlineBookingSystem:
    """One local user/process at a time; this is an educational simulation."""

    # Set up this object and load its starting data.
    def __init__(self, data_path, ticket_directory):
        # Single underscore: protected-style internal helpers (Python convention).
        self._store = BookingStore(data_path)
        self._ticket_directory = Path(ticket_directory)
        # Double underscore: private booking collection, owned by this class.
        self.__bookings = {}
        occupied = set()
        try:
            for record in self._store.load():
                booking = Booking(**record)
                flight = Flight(**booking.flight)
                numeric = (booking.base_fare, booking.seat_fee, booking.baggage_fee, booking.total)
                if (not isinstance(booking.reference, str) or not booking.reference
                        or booking.reference in self.__bookings
                        or not booking.reference.isalnum()
                        or not isinstance(booking.passenger, str)
                        or not booking.passenger.strip()
                        or not isinstance(flight.flight_id, str)
                        or booking.status not in ("CONFIRMED", "CANCELLED")
                        or booking.seat not in SEATS
                        or type(booking.baggage_kg) is not int
                        or booking.baggage_kg not in BAGGAGE_PRICES
                        or any(type(value) is not int or value < 0 for value in numeric)
                        or booking.total != sum(numeric[:3])):
                    raise ValueError("Invalid booking fields.")
                if (booking.return_flight is None) != (booking.return_seat is None):
                    raise ValueError("Return flight and seat must be saved together.")
                if booking.return_flight is not None:
                    self.validate_return(flight, Flight(**booking.return_flight))
                if booking.payment is not None:
                    Payment.from_saved(booking.payment, booking.total)
                legs = booking.legs()
                for key in ("base_fare", "seat_fee", "baggage_fee", "total"):
                    if getattr(booking, key) != sum(leg[key] for leg in legs):
                        raise ValueError("Saved journey fare is inconsistent.")
                datetime.fromisoformat(booking.created_at)
                if booking.status == "CONFIRMED":
                    for leg in legs:
                        for seat in leg.get("seats", [leg["seat"]]):
                            key = (leg["flight"]["flight_id"], seat)
                            if key in occupied:
                                raise ValueError("Duplicate seat reservation.")
                            occupied.add(key)
                self.__bookings[booking.reference] = booking
        except (TypeError, ValueError, KeyError) as error:
            raise StorageError("Saved bookings are invalid; original file preserved. "
                               + str(error)) from error

    # Provide a copy of the booking collection for other code to read.
    @property
    def bookings(self):
        """Read a copy; callers cannot add/remove our actual saved bookings."""
        return dict(self.__bookings)

    # Find matching flights that have not departed and sort them by time.
    def search(self, origin, destination, travel_date):
        origin, destination = origin.strip().upper(), destination.strip().upper()
        if origin not in AIRPORTS or destination not in AIRPORTS:
            raise ValueError("Choose a valid departure and destination from the airport list.")
        if origin == destination:
            raise ValueError("Departure and destination must be different.")
        return sorted([flight for flight in flights_on(travel_date)
                       if flight.origin == origin and flight.destination == destination
                       and not flight.has_departed()],
                      key=lambda flight: flight.departure)

    # Collect all seats already reserved on this dated flight.
    def occupied_seats(self, flight_id):
        return {seat for booking in self.__bookings.values()
                if booking.status == "CONFIRMED" for leg in booking.legs()
                if leg["flight"]["flight_id"] == flight_id
                for seat in leg.get("seats", [leg["seat"]])}

    # Check that the return route and departure time fit the outbound trip.
    @staticmethod
    def validate_return(outbound, inbound):
        if (inbound.origin, inbound.destination) != (outbound.destination, outbound.origin):
            raise ValueError("The return flight must reverse the outbound route.")
        if inbound.departure_moment() < outbound.arrival_moment():
            raise ValueError("Return departure must be after outbound arrival.")

    # Find outbound and return flights for the requested journey.
    def search_journey(self, origin, destination, travel_date, return_date=None):
        outbound = self.search(origin, destination, travel_date)
        inbound = self.search(destination, origin, return_date) if return_date else []
        if return_date:
            if return_date < travel_date:
                raise ValueError("Return date cannot be before departure date.")
            inbound = [flight for flight in inbound
                       if any(flight.departure_moment() >= item.arrival_moment() for item in outbound)]
            if not inbound:
                raise ValueError("No return departure is available after outbound arrival. Choose a later date.")
        return outbound, inbound

    # Check the selected seat and calculate a one-passenger flight price.
    def quote(self, flight, seat, baggage_kg):
        flight.check_not_departed()
        seat = seat.strip().upper()
        seat_fee = flight.seat_fee(seat)
        if type(baggage_kg) is not int or baggage_kg not in BAGGAGE_PRICES:
            raise ValueError("Choose 0, 15 or 25 kg of checked baggage.")
        if seat in self.occupied_seats(flight.flight_id):
            raise ValueError("That seat is already booked. Choose another seat.")
        baggage_fee = BAGGAGE_PRICES[baggage_kg]
        return {"base_fare": flight.base_fare, "seat_fee": seat_fee,
                "baggage_fee": baggage_fee,
                "total": flight.base_fare + seat_fee + baggage_fee}

    # Add the outbound and return prices into one journey total.
    def quote_journey(self, flight, seat, baggage_kg, return_flight=None, return_seat=None):
        if (return_flight is None) != (return_seat is None):
            raise ValueError("Choose both a return flight and a return seat.")
        legs = [{"flight": flight.to_dict(), "seat": seat.strip().upper(),
                 **self.quote(flight, seat, baggage_kg)}]
        if return_flight is not None:
            self.validate_return(flight, return_flight)
            legs.append({"flight": return_flight.to_dict(), "seat": return_seat.strip().upper(),
                         **self.quote(return_flight, return_seat, baggage_kg)})
        return {**{key: sum(leg[key] for leg in legs)
                   for key in ("base_fare", "seat_fee", "baggage_fee", "total")}, "legs": legs}

    # Validate and save a one-passenger reservation.
    def reserve(self, flight, passenger, seat, baggage_kg, return_flight=None, return_seat=None, payment=None):
        passenger = " ".join(passenger.split())
        if not 2 <= len(passenger) <= 80 or not any(c.isalpha() for c in passenger):
            raise ValueError("Passenger name must contain letters and be 2–80 characters.")
        # Rebuild from our schedule, preventing altered or expired flight details.
        for selected in [flight] + ([return_flight] if return_flight is not None else []):
            valid_flights = {item.flight_id: item for item in flights_on(selected.travel_date)}
            if selected.flight_id not in valid_flights or selected != valid_flights[selected.flight_id].with_fare(selected.fare_family):
                raise ValueError("This flight is not in the fictional schedule.")
        seat = seat.strip().upper()
        return_seat = return_seat.strip().upper() if return_seat is not None else None
        price = self.quote_journey(flight, seat, baggage_kg, return_flight, return_seat)
        reference = uuid4().hex[:8].upper()
        while reference in self.__bookings:
            reference = uuid4().hex[:8].upper()
        booking = Booking(reference, passenger, flight.to_dict(), seat, baggage_kg,
                          price["base_fare"], price["seat_fee"], price["baggage_fee"],
                          price["total"], "CONFIRMED", datetime.now().isoformat(timespec="seconds"),
                          return_flight.to_dict() if return_flight else None, return_seat,
                          payment=Payment.simulate(payment, price["total"]).to_dict() if payment is not None else None)
        updated = dict(self.__bookings)
        updated[reference] = booking
        self._commit(updated)
        return booking

    # Validate every passenger and seat and calculate the group price.
    def quote_party(self, flight, passengers, baggage_kg, return_flight=None, require_names=False):
        """Price every traveller and check every seat before changing any data."""
        if type(baggage_kg) is not int or baggage_kg not in BAGGAGE_PRICES:
            raise ValueError("Choose 0, 15 or 25 kg of additional baggage.")
        flight.check_not_departed()
        if return_flight:
            return_flight.check_not_departed()
        party = TravelParty(passengers)
        party.validate(flight, return_flight, require_names=require_names)
        if return_flight:
            self.validate_return(flight, return_flight)
        legs = [party.leg(flight, baggage_kg)]
        if return_flight:
            legs.append(party.leg(return_flight, baggage_kg, returning=True))
        for leg in legs:
            if set(leg["seats"]) & self.occupied_seats(leg["flight"]["flight_id"]):
                raise ValueError("One of the selected seats is already booked. Choose another seat.")
        return {**{key: sum(leg[key] for leg in legs)
                   for key in ("base_fare", "seat_fee", "baggage_fee", "total")},
                "legs": legs, "passenger_counts": party.counts()}

    # Validate and save all passengers and flights as one booking.
    def reserve_party(self, flight, passengers, baggage_kg, return_flight=None, payment=None):
        """Reserve the complete group and both legs with one atomic JSON save."""
        for selected in [flight] + ([return_flight] if return_flight else []):
            schedule = {item.flight_id: item for item in flights_on(selected.travel_date)}
            if selected.flight_id not in schedule or selected != schedule[selected.flight_id].with_fare(selected.fare_family):
                raise ValueError("This flight is not in the fictional schedule.")
        party = TravelParty(passengers)
        party.validate(flight, return_flight, require_names=True)
        price = self.quote_party(flight, party.to_list(), baggage_kg, return_flight, require_names=True)
        reference = uuid4().hex[:8].upper()
        while reference in self.__bookings:
            reference = uuid4().hex[:8].upper()
        lead = party.passengers[0]
        booking = Booking(reference, lead.name, flight.to_dict(), lead.seat, baggage_kg,
                          price["base_fare"], price["seat_fee"], price["baggage_fee"], price["total"],
                          "CONFIRMED", datetime.now().isoformat(timespec="seconds"),
                          return_flight.to_dict() if return_flight else None, lead.return_seat,
                          passengers=party.to_list(),
                          payment=Payment.simulate(payment, price["total"]).to_dict() if payment is not None else None)
        updated = dict(self.__bookings)
        updated[reference] = booking
        self._commit(updated)
        return booking

    # Find a saved booking using its reference.
    def find(self, reference):
        reference = reference.strip().upper()
        if reference not in self.__bookings:
            raise ValueError("Booking reference not found.")
        return self.__bookings[reference]

    # Allow cancellation before departure, save it and release the seats.
    def cancel(self, reference):
        booking = self.find(reference)
        if booking.status == "CANCELLED":
            raise ValueError("This booking is already cancelled.")
        if any(Flight(**leg["flight"]).has_departed() for leg in booking.legs()):
            raise ValueError("Bookings cannot be cancelled once the first flight has departed.")
        updated = dict(self.__bookings)
        updated[booking.reference] = booking.cancelled_copy()
        self._commit(updated)
        return updated[booking.reference]

    # Save the new bookings before replacing the data held in memory.
    def _commit(self, updated):
        # Update memory only after persistence succeeds.
        self._store.save([booking.to_dict() for booking in updated.values()])
        self.__bookings = updated

    # Build the text version of a saved booking receipt.
    def ticket_text(self, reference):
        from receipt import TicketReceipt
        return TicketReceipt(self.find(reference)).text()

    # Build the PDF version of a saved booking receipt.
    def ticket_pdf(self, reference):
        from receipt_pdf import ReceiptPdf
        return ReceiptPdf(self.find(reference)).render()

    # Write the text and PDF receipts into the local ticket folder.
    def export_ticket(self, reference):
        booking = self.find(reference)
        self._ticket_directory.mkdir(parents=True, exist_ok=True)
        path = self._ticket_directory / (booking.reference + ".txt")
        path.write_text(self.ticket_text(booking.reference), encoding="utf-8")
        (self._ticket_directory / (booking.reference + ".pdf")).write_bytes(self.ticket_pdf(booking.reference))
        return path
