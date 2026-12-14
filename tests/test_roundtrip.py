"""Round-trip rules: two seats, one reference, one atomic save/cancellation."""

import json
import unittest
from datetime import date, timedelta
from unittest.mock import patch

from booking_system import AirlineBookingSystem
from models import flights_on
from storage import StorageError
import test_api as base_api


class RoundTripTests(unittest.TestCase):
    setUp = base_api.ApiTests.setUp
    stop = base_api.ApiTests.stop
    request = base_api.ApiTests.request
    book = base_api.ApiTests.book

    def fields_base(self):
        # ApiTests installs a one-way payload as self.fields; avoid a name clash.
        return self.__dict__["fields"]

    def return_day(self):
        return (date.today() + timedelta(days=3)).isoformat()

    def journey(self):
        return {**self.fields_base(), "trip_type": "round_trip",
                "return_flight_id": "AB102-" + self.return_day(), "return_seat": "3C"}

    def reserve_journey(self):
        status, data, _ = self.request("POST", "/api/bookings", self.journey())
        self.assertEqual(status, 201, data)
        return data["booking"]

    def test_search_returns_reversed_route_and_validates_date(self):
        path = "/api/flights?origin=CGK&destination=DPS&date=" + self.day + "&trip_type=round_trip&return_date="
        status, data, _ = self.request("GET", path + self.return_day())
        self.assertEqual(status, 200)
        self.assertEqual(data["return_flights"][0]["origin"], "DPS")
        self.assertEqual(data["return_flights"][0]["destination"], "CGK")
        self.assertEqual(self.request("GET", path + date.today().isoformat())[0], 400)

    def test_combined_fare_and_return_seat_persistence(self):
        status, quote, _ = self.request("POST", "/api/quote", self.journey())
        self.assertEqual(status, 200)
        self.assertEqual(quote["total"], 2_010_000)
        self.assertEqual(quote["base_fare"], 1_700_000)
        self.assertEqual(quote["seat_fee"], 110_000)
        self.assertEqual(quote["baggage_fee"], 200_000)
        self.assertEqual(len(quote["legs"]), 2)
        booking = self.reserve_journey()
        loaded = AirlineBookingSystem(self.root / "data.json", self.root / "tickets")
        self.assertEqual(loaded.find(booking["reference"]).return_seat, "3C")
        self.assertEqual(loaded.occupied_seats(self.fields_base()["flight_id"]), {"1A"})
        self.assertEqual(loaded.occupied_seats(self.journey()["return_flight_id"]), {"3C"})
        self.assertEqual(len(loaded.bookings), 1)

    def test_return_conflict_does_not_reserve_outbound(self):
        inbound = flights_on(self.return_day())[1]
        self.system.reserve(inbound, "Existing Passenger", "3C", 0)
        status, data, _ = self.request("POST", "/api/bookings", self.journey())
        self.assertEqual(status, 400)
        self.assertIn("already booked", data["error"])
        self.assertFalse(self.system.occupied_seats(self.fields_base()["flight_id"]))
        self.assertEqual(len(self.system.bookings), 1)

    def test_cancel_releases_both_seats_and_ticket_has_both_flights(self):
        booking = self.reserve_journey()
        reference = booking["reference"]
        _, text, _ = self.request("GET", "/api/bookings/" + reference + "/ticket")
        self.assertIn(b"OUTBOUND FLIGHT", text)
        self.assertIn(b"RETURN FLIGHT", text)
        self.assertIn(b"AB101", text)
        self.assertIn(b"AB102", text)
        status, result, _ = self.request("POST", "/api/bookings/" + reference + "/cancel", {})
        self.assertEqual(status, 200)
        self.assertEqual(result["booking"]["status"], "CANCELLED")
        self.assertFalse(self.system.occupied_seats(self.fields_base()["flight_id"]))
        self.assertFalse(self.system.occupied_seats(self.journey()["return_flight_id"]))
        self.assertEqual(self.request("POST", "/api/bookings/" + reference + "/cancel", {})[0], 400)

    def test_wrong_return_route_missing_seat_and_mixed_mode_rejected(self):
        base = self.journey()
        for payload in ({**base, "return_flight_id": "AB101-" + self.return_day()},
                        {**base, "return_seat": None},
                        {**base, "trip_type": "one_way"}):
            self.assertEqual(self.request("POST", "/api/bookings", payload)[0], 400)
        self.assertFalse(self.system.bookings)

    def test_same_day_return_checks_actual_local_times(self):
        valid = {**self.journey(), "return_flight_id": "AB102-" + self.day}
        self.assertEqual(self.request("POST", "/api/quote", valid)[0], 200)
        invalid = {**self.journey(), "flight_id": "AB102-" + self.day,
                   "return_flight_id": "AB101-" + self.day}
        self.assertEqual(self.request("POST", "/api/quote", invalid)[0], 400)

    def test_failed_round_trip_save_keeps_both_seats_free(self):
        with patch.object(self.system._store, "save", side_effect=StorageError("Disk full")):
            status, _, _ = self.request("POST", "/api/bookings", self.journey())
        self.assertEqual(status, 503)
        self.assertFalse(self.system.bookings)

    def test_legacy_one_way_records_still_load(self):
        booking = self.book()
        path = self.root / "data.json"
        data = json.loads(path.read_text())
        for record in data["bookings"]:
            record.pop("return_flight")
            record.pop("return_seat")
        path.write_text(json.dumps(data))
        loaded = AirlineBookingSystem(path, self.root / "tickets")
        self.assertIsNone(loaded.find(booking["reference"]).return_flight)
        self.assertIn("1A", loaded.occupied_seats(self.fields_base()["flight_id"]))


if __name__ == "__main__":
    unittest.main(verbosity=2)
