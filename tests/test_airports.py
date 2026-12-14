"""New destinations must be bookable, time-zone aware, and printable on tickets."""
import tempfile
import unittest
from datetime import date, timedelta, timezone
from pathlib import Path
from airports import AIRPORTS, AIRPORT_DETAILS
from booking_system import AirlineBookingSystem
from models import flights_on
from receipt import TicketReceipt


class AirportTests(unittest.TestCase):
    def test_complete_network_has_unique_flights_and_positive_durations(self):
        day = (date.today() + timedelta(days=2)).isoformat()
        schedule = flights_on(day)
        self.assertEqual(len(AIRPORTS), 11)
        self.assertEqual(len(schedule), 11 * 10 * 3)
        self.assertEqual(len({flight.flight_id for flight in schedule}), len(schedule))
        for flight in schedule:
            duration = (flight.arrival_moment().astimezone(timezone.utc) - flight.departure_moment().astimezone(timezone.utc)).total_seconds()/60
            self.assertGreater(duration, 0)
            self.assertLess(duration, 24*60)

    def test_new_return_booking_saves_airport_names_and_releases_both_seats(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            system = AirlineBookingSystem(root/'bookings.json', root/'tickets')
            day = (date.today() + timedelta(days=2)).isoformat()
            later = (date.today() + timedelta(days=5)).isoformat()
            for code in AIRPORTS:
                if code == 'CGK':
                    continue
                outbound, inbound = system.search_journey('CGK',code,day,later)
                self.assertEqual((len(outbound),len(inbound)),(3,3))
                booking = system.reserve(outbound[0].with_fare('eco_comfort'),'Test Traveller','3C',0,
                                         inbound[0].with_fare('business_comfort'),'1C')
                receipt = TicketReceipt(booking)
                self.assertIn(AIRPORT_DETAILS[code]['name'],receipt.text())
                system.export_ticket(booking.reference)
                system.cancel(booking.reference)
                self.assertFalse(system.occupied_seats(outbound[0].flight_id))
                self.assertFalse(system.occupied_seats(inbound[0].flight_id))
            self.assertEqual(len(AirlineBookingSystem(root/'bookings.json',root/'tickets').bookings),10)

    def test_only_indonesian_airports_and_three_time_zones(self):
        self.assertEqual({item['country'] for item in AIRPORT_DETAILS.values()}, {'Indonesia'})
        day = (date.today()+timedelta(days=10)).isoformat()
        schedule = flights_on(day)
        for code, hours in (('CGK',7),('DPS',8),('AMQ',9)):
            flight=next(f for f in schedule if f.origin==code)
            self.assertEqual(flight.departure_moment().utcoffset(),timedelta(hours=hours))
        self.assertFalse({'AMS','AMD','AMM','AKL','AOJ'} & set(AIRPORTS))
        with tempfile.TemporaryDirectory() as folder:
            system=AirlineBookingSystem(Path(folder)/'bookings.json',Path(folder)/'tickets')
            for code in ('AMS','AMD','AMM','AKL','AOJ'):
                with self.assertRaises(ValueError):
                    system.search('CGK',code,day)
