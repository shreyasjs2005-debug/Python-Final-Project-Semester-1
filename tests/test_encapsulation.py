"""Important booking data cannot be changed through public attributes or copies."""
import tempfile
import unittest
from dataclasses import FrozenInstanceError
from datetime import date, timedelta
from pathlib import Path

from booking_system import AirlineBookingSystem
from models import Flight, flights_on
from passengers import Passenger, TravelParty


class EncapsulationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.system = AirlineBookingSystem(root/'bookings.json',root/'tickets')
        self.flight = flights_on((date.today()+timedelta(days=2)).isoformat())[0].with_fare('eco_comfort')
        self.people = [{'name':'Test Adult','kind':'adult','seat':'3C'}]
        self.booking = self.system.reserve_party(self.flight,self.people,0)

    def test_booking_seats_status_and_price_have_no_public_setters(self):
        for name, value in [('seat','3D'),('return_seat','1A'),('status','CANCELLED'),
                            ('total',1),('flight',{}),('passengers',[])]:
            with self.subTest(attribute=name), self.assertRaises(AttributeError):
                setattr(self.booking,name,value)
        self.assertEqual(self.system.occupied_seats(self.flight.flight_id),{'3C'})
        self.assertEqual(self.booking.status,'CONFIRMED')

    def test_returned_nested_values_do_not_change_the_actual_booking(self):
        self.booking.passengers[0]['seat']='3D'
        self.booking.flight['base_fare']=1
        record=self.booking.to_dict()
        record['passengers'][0]['seat']='3E'
        record['flight']['base_fare']=2
        legs=self.booking.legs()
        legs[0]['seats'].clear()
        self.assertEqual(self.booking.passengers[0]['seat'],'3C')
        self.assertEqual(self.booking.flight['base_fare'],850_000)
        self.assertEqual(self.system.occupied_seats(self.flight.flight_id),{'3C'})

    def test_private_collection_is_not_exposed_by_public_property(self):
        snapshot=self.system.bookings
        snapshot.clear()
        with self.assertRaises(AttributeError):
            self.system.bookings={}
        self.assertEqual(self.system.find(self.booking.reference).seat,'3C')
        self.assertEqual(len(self.system.bookings),1)

    def test_passenger_seats_and_party_members_are_read_only(self):
        person=Passenger('Test Adult','adult',seat='3C')
        with self.assertRaises(AttributeError):
            person.seat='3D'
        with self.assertRaises(AttributeError):
            person.return_seat='3E'
        party=TravelParty(self.people)
        with self.assertRaises(AttributeError):
            party.passengers.append(person)
        with self.assertRaises(AttributeError):
            party.passengers=[]
        # Caller-owned input is copied into independent passenger objects.
        self.people[0]['seat']='3D'
        self.assertEqual(party.passengers[0].seat,'3C')
        self.assertEqual(self.booking.passengers[0]['seat'],'3C')

    def test_flight_fields_are_frozen_and_product_is_a_copy(self):
        with self.assertRaises(FrozenInstanceError):
            self.flight.base_fare=1
        self.flight.product()['refund_percent']=100
        self.assertEqual(self.flight.product()['refund_percent'],75)
        # Forged flight snapshots are still rejected against the real schedule.
        forged=Flight(**{**self.flight.to_dict(),'base_fare':1})
        with self.assertRaises(ValueError):
            self.system.reserve(forged,'Other Passenger','3D',0)

    def test_controlled_cancellation_persists_and_releases_seats(self):
        preview=self.booking.cancelled_copy()
        self.assertEqual(preview.status,'CANCELLED')
        self.assertEqual(self.system.find(self.booking.reference).status,'CONFIRMED')
        self.assertEqual(self.system.occupied_seats(self.flight.flight_id),{'3C'})
        cancelled=self.system.cancel(self.booking.reference)
        self.assertEqual(cancelled.status,'CANCELLED')
        self.assertFalse(self.system.occupied_seats(self.flight.flight_id))
        root=Path(self.temp.name)
        loaded=AirlineBookingSystem(root/'bookings.json',root/'tickets')
        self.assertEqual(loaded.find(cancelled.reference).status,'CANCELLED')
        self.assertEqual(cancelled.to_dict()['passengers'][0]['seat'],'3C')
        self.assertFalse(any(key.startswith('_') for key in cancelled.to_dict()))
