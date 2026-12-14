"""Freeze the clock to check the exact departure boundary without waiting."""
from datetime import date, datetime, timedelta, timezone
from unittest.mock import patch
import unittest
import test_api as base_api
from models import flights_on


class DepartureRuleTests(unittest.TestCase):
    setUp = base_api.ApiTests.setUp
    stop = base_api.ApiTests.stop
    request = base_api.ApiTests.request

    def clock(self, moment):
        clock = patch('models.datetime', wraps=datetime)
        mocked = clock.start()
        mocked.now.return_value = moment
        self.addCleanup(clock.stop)
        return mocked

    def test_boundary_and_indonesian_time_zones(self):
        today = date.today().isoformat()
        schedule = flights_on(today)
        for origin in ('CGK','DPS','AMQ'):
            flight=next(f for f in schedule if f.origin==origin)
            departure=flight.departure_moment().astimezone(timezone.utc)
            with patch('models.datetime',wraps=datetime) as clock:
                clock.now.return_value=departure-timedelta(microseconds=1)
                self.assertFalse(flight.has_departed())
                clock.now.return_value=departure
                self.assertTrue(flight.has_departed())
                clock.now.return_value=departure+timedelta(seconds=1)
                with self.assertRaisesRegex(ValueError,'already departed'):
                    flight.check_not_departed()

    def test_today_search_excludes_departed_but_keeps_later_flights(self):
        today=date.today().isoformat()
        first=next(f for f in flights_on(today) if f.number=='AB101')
        self.clock(first.departure_moment().astimezone(timezone.utc)+timedelta(hours=1))
        status,result,_=self.request('GET','/api/flights?origin=CGK&destination=DPS&date='+today)
        self.assertEqual(status,200,result)
        self.assertEqual([f['number'] for f in result['flights']],['AB103','AB105'])
        self.assertEqual(len(self.system.search('CGK','DPS',self.day)),3)

    def test_quote_can_expire_before_final_booking_and_nothing_is_saved(self):
        today=date.today().isoformat()
        first=next(f for f in flights_on(today) if f.number=='AB101')
        departure=first.departure_moment().astimezone(timezone.utc)
        clock=self.clock(departure-timedelta(seconds=1))
        payload={**self.fields,'flight_id':first.flight_id}
        self.assertEqual(self.request('POST','/api/quote',payload)[0],200)
        clock.now.return_value=departure
        for endpoint in ('/api/quote','/api/bookings'):
            status,result,_=self.request('POST',endpoint,payload)
            self.assertEqual(status,400,result)
            self.assertIn('already departed',result['error'])
        self.assertFalse(self.system.bookings)
        self.assertFalse(self.system.occupied_seats(first.flight_id))

    def test_group_cannot_bypass_departure_check(self):
        today=date.today().isoformat()
        first=next(f for f in flights_on(today) if f.number=='AB101')
        self.clock(first.departure_moment().astimezone(timezone.utc))
        payload={'flight_id':first.flight_id,'fare_family':'eco_comfort','baggage_kg':0,
                 'passengers':[{'name':'Test Adult','kind':'adult','seat':'3C'}]}
        for endpoint in ('/api/quote','/api/bookings'):
            status,result,_=self.request('POST',endpoint,payload)
            self.assertEqual(status,400,result)
            self.assertIn('already departed',result['error'])
        self.assertFalse(self.system.bookings)

    def test_cancellation_after_departure_preserves_saved_record_and_seat(self):
        today=date.today().isoformat()
        first=next(f for f in flights_on(today) if f.number=='AB101')
        departure=first.departure_moment().astimezone(timezone.utc)
        clock=self.clock(departure-timedelta(seconds=1))
        status,result,_=self.request('POST','/api/bookings',{**self.fields,'flight_id':first.flight_id})
        self.assertEqual(status,201,result)
        reference=result['booking']['reference']
        saved=(self.root/'data.json').read_bytes()
        clock.now.return_value=departure
        status,result,_=self.request('POST','/api/bookings/'+reference+'/cancel',{})
        self.assertEqual(status,400,result)
        self.assertIn('first flight has departed',result['error'])
        self.assertEqual((self.root/'data.json').read_bytes(),saved)
        self.assertEqual(self.system.find(reference).status,'CONFIRMED')
        self.assertEqual(self.system.occupied_seats(first.flight_id),{'1A'})

    def test_round_trip_cannot_be_cancelled_after_outbound_departure(self):
        today=date.today().isoformat()
        first=next(f for f in flights_on(today) if f.number=='AB101')
        departure=first.departure_moment().astimezone(timezone.utc)
        clock=self.clock(departure-timedelta(seconds=1))
        booking=self.system.reserve(first.with_fare('eco_comfort'),'Test Adult','3C',0,
                                    next(f for f in flights_on(self.day) if f.number=='AB102').with_fare('eco_comfort'),'3D')
        clock.now.return_value=departure
        with self.assertRaisesRegex(ValueError,'first flight has departed'):
            self.system.cancel(booking.reference)
        self.assertEqual(self.system.find(booking.reference).status,'CONFIRMED')
