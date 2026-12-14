"""Passenger objects and group rules for this fictional airline.

Adults and children need seats and pay the displayed fare. Infants travel on
an accompanying adult's lap and pay 10% of that fare, without extra baggage.
These are project rules, not a claim about any real airline's policies.
"""


class Passenger:
    """Passenger details with private seat choices and read-only properties."""

    def __init__(self, name, kind, seat=None, return_seat=None, guardian_index=None):
        self._name = name  # Protected-style: changed internally by validate_name().
        self.__kind = kind
        self.__seat = seat
        self.__return_seat = return_seat
        self.__guardian_index = guardian_index

    @property
    def name(self):
        return self._name

    @property
    def kind(self):
        return self.__kind

    @property
    def seat(self):
        return self.__seat

    @property
    def return_seat(self):
        return self.__return_seat

    @property
    def guardian_index(self):
        return self.__guardian_index

    @property
    def needs_seat(self):
        return self.kind != "infant"

    def validate_name(self):
        if not isinstance(self.name, str):
            raise ValueError("Enter a name for every passenger.")
        self._name = " ".join(self.name.split())
        if not 2 <= len(self.name) <= 80 or not any(c.isalpha() for c in self.name):
            raise ValueError("Every passenger name must contain letters and be 2–80 characters.")

    def fare(self, flight, baggage_kg, returning=False):
        from models import BAGGAGE_PRICES
        if not self.needs_seat:
            return {"base_fare": flight.base_fare // 10, "seat_fee": 0, "baggage_fee": 0,
                    "total": flight.base_fare // 10}
        seat = self.return_seat if returning else self.seat
        supplement = flight.seat_fee(seat)
        return {"base_fare": flight.base_fare, "seat_fee": supplement,
                "baggage_fee": BAGGAGE_PRICES[baggage_kg],
                "total": flight.base_fare + supplement + BAGGAGE_PRICES[baggage_kg]}

    def to_dict(self):
        return {"name": self.name, "kind": self.kind, "seat": self.seat,
                "return_seat": self.return_seat, "guardian_index": self.guardian_index}


class TravelParty:
    """Validate a complete group, its guardian links and unique cabin seats."""
    MAX_PASSENGERS = 9

    def __init__(self, passengers):
        if not isinstance(passengers, list) or not 1 <= len(passengers) <= self.MAX_PASSENGERS:
            raise ValueError("Choose between 1 and 9 passengers per booking.")
        self.__passengers = []
        for item in passengers:
            if not isinstance(item, dict):
                raise ValueError("Each passenger must be an object.")
            try:
                person = Passenger(**item)
            except TypeError as error:
                raise ValueError("Invalid passenger fields.") from error
            if person.kind not in ("adult", "child", "infant"):
                raise ValueError("Choose adult, child or infant for each passenger.")
            self.__passengers.append(person)
        self.validate_counts(**self.counts())
        used_guardians = set()
        for person in self.__passengers:
            if person.kind == "infant":
                guardian = person.guardian_index
                if (type(guardian) is not int or not 0 <= guardian < len(self.__passengers)
                        or self.__passengers[guardian].kind != "adult" or guardian in used_guardians):
                    raise ValueError("Each infant needs a different accompanying adult.")
                if person.seat is not None or person.return_seat is not None:
                    raise ValueError("Lap infants do not have separate seats.")
                used_guardians.add(guardian)
            elif person.guardian_index is not None:
                raise ValueError("Only infants need an accompanying adult link.")
        if self.__passengers[0].kind != "adult":
            raise ValueError("The lead passenger must be an adult.")

    @property
    def passengers(self):
        """An immutable sequence prevents callers adding/removing travellers."""
        return tuple(self.__passengers)

    @classmethod
    def validate_counts(cls, adults=1, children=0, infants=0):
        values = (adults, children, infants)
        if any(type(value) is not int or value < 0 for value in values):
            raise ValueError("Passenger counts must be whole numbers, zero or greater.")
        if adults < 1:
            raise ValueError("At least one adult must travel with the group.")
        if sum(values) > cls.MAX_PASSENGERS:
            raise ValueError("A maximum of 9 passengers can be booked together.")
        if infants > adults:
            raise ValueError("Each lap infant must travel with a separate adult.")
        return {"adults": adults, "children": children, "infants": infants}

    def counts(self):
        return {key: sum(p.kind == kind for p in self.__passengers)
                for key, kind in (("adults", "adult"), ("children", "child"), ("infants", "infant"))}

    def validate(self, flight, return_flight=None, require_names=False):
        for person in self.__passengers:
            if require_names:
                person.validate_name()
        for returning, selected in ((False, flight), (True, return_flight)):
            seats = []
            for person in self.__passengers:
                seat = person.return_seat if returning else person.seat
                if selected is None:
                    if seat is not None:
                        raise ValueError("Select a return flight before choosing return seats.")
                elif person.needs_seat:
                    if not isinstance(seat, str) or seat not in selected.cabin_seats():
                        raise ValueError("Choose a valid cabin seat for every adult and child on each flight.")
                    seats.append(seat)
            if len(seats) != len(set(seats)):
                raise ValueError("Passengers cannot share the same seat.")

    def leg(self, flight, baggage_kg, returning=False):
        people = []
        for person in self.__passengers:
            seat = person.return_seat if returning else person.seat
            people.append({**person.to_dict(), "seat": seat, **person.fare(flight, baggage_kg, returning)})
        seats = [p["seat"] for p in people if p["kind"] != "infant"]
        return {"flight": flight.to_dict(), "seat": seats[0], "seats": seats, "passengers": people,
                **{key: sum(p[key] for p in people) for key in ("base_fare", "seat_fee", "baggage_fee", "total")}}

    def to_list(self):
        return [person.to_dict() for person in self.__passengers]
