"""Business-rule tests run against temporary folders, never real booking data."""

import json
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch

from booking_system import AirlineBookingSystem
from models import flights_on
from storage import StorageError


class BookingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.system = self.reload()
        self.day = (date.today() + timedelta(days=1)).isoformat()
        self.flight = flights_on(self.day)[0]

    def reload(self):
        return AirlineBookingSystem(self.root / "bookings.json", self.root / "tickets")

    def reserve(self, seat="1A"):
        return self.system.reserve(self.flight, "Test Passenger", seat, 15)

    def test_search_normalizes_airport_codes(self):
        result = self.system.search(" cgk ", "dps", self.day)
        self.assertEqual([item.number for item in result], ["AB101", "AB103", "AB105"])

    def test_invalid_searches(self):
        for origin, destination, day in [("CGK", "CGK", self.day),
                                          ("XYZ", "DPS", self.day),
                                          ("CGK", "DPS", "2026-02-30"),
                                          ("CGK", "DPS", "2000-01-01")]:
            with self.subTest(origin=origin, destination=destination, day=day):
                with self.assertRaises(ValueError):
                    self.system.search(origin, destination, day)

    def test_price_breakdown(self):
        quote = self.system.quote(self.flight, "1a", 15)
        self.assertEqual(quote, {"base_fare": 850_000, "seat_fee": 110_000,
                                 "baggage_fee": 100_000, "total": 1_060_000})
        self.assertEqual(self.system.quote(self.flight, "3C", 0)["total"], 850_000)

    def test_save_reload_and_reference_lookup(self):
        booking = self.reserve()
        loaded = self.reload().find(booking.reference.lower())
        self.assertEqual(loaded.to_dict(), booking.to_dict())

    def test_duplicate_seat_rejected_after_reload(self):
        self.reserve()
        self.system = self.reload()
        with self.assertRaises(ValueError):
            self.reserve()
        self.assertEqual(len(self.system.bookings), 1)

    def test_same_seat_on_different_date_allowed(self):
        self.reserve()
        later = (date.today() + timedelta(days=2)).isoformat()
        second = self.system.reserve(flights_on(later)[0], "Other Passenger", "1A", 0)
        self.assertEqual(second.status, "CONFIRMED")

    def test_cancel_releases_seat_and_persists(self):
        booking = self.reserve()
        self.system.cancel(booking.reference)
        self.system = self.reload()
        self.assertEqual(self.system.find(booking.reference).status, "CANCELLED")
        replacement = self.reserve()
        self.assertNotEqual(booking.reference, replacement.reference)
        with self.assertRaises(ValueError):
            self.system.cancel(booking.reference)

    def test_invalid_booking_inputs_do_not_save(self):
        for name, seat, baggage in [("", "1A", 0), ("123", "1A", 0),
                                     ("Test Passenger", "9A", 0),
                                     ("Test Passenger", "1A", 10)]:
            with self.subTest(name=name, seat=seat, baggage=baggage):
                with self.assertRaises(ValueError):
                    self.system.reserve(self.flight, name, seat, baggage)
        self.assertFalse(self.system.bookings)

    def test_missing_reference(self):
        with self.assertRaises(ValueError):
            self.system.find("UNKNOWN")

    def test_ticket_and_cancelled_ticket(self):
        booking = self.reserve()
        path = self.system.export_ticket(booking.reference)
        ticket = path.read_text(encoding="utf-8")
        for text in (booking.reference, "Test Passenger", "1A", "Rp 1.060.000", "CONFIRMED"):
            self.assertIn(text, ticket)
        self.system.cancel(booking.reference)
        self.system.export_ticket(booking.reference)
        self.assertIn("CANCELLED", path.read_text(encoding="utf-8"))

    def test_failed_save_does_not_confirm_booking(self):
        with patch.object(self.system._store, "save", side_effect=StorageError("Disk full")):
            with self.assertRaises(StorageError):
                self.reserve()
        self.assertFalse(self.system.bookings)

    def test_failed_cancel_does_not_release_seat(self):
        booking = self.reserve()
        with patch.object(self.system._store, "save", side_effect=StorageError("Disk full")):
            with self.assertRaises(StorageError):
                self.system.cancel(booking.reference)
        self.assertIn("1A", self.system.occupied_seats(self.flight.flight_id))

    def test_corrupt_data_is_preserved(self):
        path = self.root / "bookings.json"
        path.write_text("broken JSON", encoding="utf-8")
        with self.assertRaises(StorageError):
            self.reload()
        self.assertEqual(path.read_text(encoding="utf-8"), "broken JSON")

    def test_inconsistent_saved_price_rejected(self):
        self.reserve()
        path = self.root / "bookings.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        data["bookings"][0]["total"] = 1
        path.write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaises(StorageError):
            self.reload()

    def test_full_flight(self):
        from models import SEATS
        for seat in SEATS:
            self.reserve(seat)
        self.assertEqual(len(self.system.occupied_seats(self.flight.flight_id)), 48)
        with self.assertRaises(ValueError):
            self.reserve("8F")


if __name__ == "__main__":
    unittest.main()
