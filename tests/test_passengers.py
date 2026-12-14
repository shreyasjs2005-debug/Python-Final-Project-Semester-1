"""Family/group booking: pricing, guardians, seat capacity and atomic saving."""
import json
import unittest
from unittest.mock import patch
import test_api as base_api
from booking_system import AirlineBookingSystem
from passengers import Passenger, TravelParty
from models import flights_on
from storage import StorageError


class PassengerTests(unittest.TestCase):
    setUp = base_api.ApiTests.setUp
    stop = base_api.ApiTests.stop
    request = base_api.ApiTests.request

    def party(self):
        return [
            {'name':'Demo Adult','kind':'adult','seat':'3C','return_seat':None,'guardian_index':None},
            {'name':'Demo Child','kind':'child','seat':'3D','return_seat':None,'guardian_index':None},
            {'name':'Demo Infant','kind':'infant','seat':None,'return_seat':None,'guardian_index':0},
        ]

    def payload(self):
        return {'flight_id':'AB101-'+self.day,'fare_family':'eco_comfort',
                'baggage_kg':15,'passengers':self.party(),'trip_type':'one_way'}

    def reserve(self, payload=None):
        status, data, _ = self.request('POST','/api/bookings',payload or self.payload())
        self.assertEqual(status,201,data)
        return data['booking']

    def test_passenger_class_prices_infant_without_seat_or_baggage(self):
        infant = Passenger('Demo Infant','infant',guardian_index=0)
        self.assertFalse(infant.needs_seat)
        fare = infant.fare(flights_on(self.day)[0].with_fare('business_comfort'),25)
        self.assertEqual(fare,{'base_fare':467500,'seat_fee':0,'baggage_fee':0,'total':467500})

    def test_counter_rules_are_checked_in_python(self):
        for counts in [(0,1,0),(1,0,2),(5,4,1),(-1,0,0),(True,0,0),(1,0.5,0)]:
            with self.subTest(counts=counts),self.assertRaises(ValueError):
                TravelParty.validate_counts(*counts)
        self.assertEqual(TravelParty.validate_counts(3,3,3),{'adults':3,'children':3,'infants':3})

    def test_search_displays_group_price_and_validates_counts(self):
        url='/api/flights?origin=CGK&destination=DPS&date='+self.day
        _, result, _ = self.request('GET',url+'&adults=1&children=1&infants=1')
        fare = result['flights'][0]['fares'][0]
        self.assertEqual(fare['party_total'],1_785_000)
        self.assertTrue(fare['can_book_party'])
        for suffix in ['&adults=0','&adults=1&infants=2','&adults=9&children=1','&children=bad']:
            self.assertEqual(self.request('GET',url+suffix)[0],400)

    def test_group_quote_ignores_client_prices_and_prices_all_people(self):
        status,quote,_=self.request('POST','/api/quote',{**self.payload(),'total':1,'base_fare':1})
        self.assertEqual(status,200,quote)
        self.assertEqual(quote['base_fare'],1_785_000)
        self.assertEqual(quote['baggage_fee'],200_000)
        self.assertEqual(quote['seat_fee'],0)
        self.assertEqual(quote['total'],1_985_000)
        self.assertEqual(quote['legs'][0]['seats'],['3C','3D'])
        self.assertEqual(quote['legs'][0]['passengers'][2]['total'],85_000)

    def test_persistence_ticket_and_cancellation_cover_everyone(self):
        booking=self.reserve()
        self.assertEqual(self.system.occupied_seats(booking['flight']['flight_id']),{'3C','3D'})
        loaded=AirlineBookingSystem(self.root/'data.json',self.root/'tickets')
        self.assertEqual(loaded.find(booking['reference']).passengers,booking['passengers'])
        ticket=loaded.ticket_text(booking['reference'])
        for text in ['Demo Adult','Demo Child','Demo Infant',"On Demo Adult's lap",'3C','3D']:
            self.assertIn(text,ticket)
        _,cancelled,_=self.request('POST','/api/bookings/'+booking['reference']+'/cancel',{})
        self.assertEqual(cancelled['booking']['refund_amount'],1_985_000*75//100)
        self.assertFalse(self.system.occupied_seats(booking['flight']['flight_id']))
        loaded=AirlineBookingSystem(self.root/'data.json',self.root/'tickets')
        self.assertEqual(loaded.find(booking['reference']).status,'CANCELLED')

    def test_duplicate_or_wrong_cabin_seats_rejected(self):
        for seat in ['3C','1A',None,'9Z']:
            people=self.party();people[1]['seat']=seat
            self.assertEqual(self.request('POST','/api/bookings',{**self.payload(),'passengers':people})[0],400)
        self.assertFalse(self.system.bookings)

    def test_infant_requires_adult_guardian_and_has_no_seat(self):
        for changes in [{'guardian_index':1},{'guardian_index':True},{'guardian_index':9},{'guardian_index':None},{'seat':'3E'}]:
            people=self.party();people[2].update(changes)
            self.assertEqual(self.request('POST','/api/bookings',{**self.payload(),'passengers':people})[0],400)
        self.assertFalse(self.system.bookings)

    def test_bad_names_and_malformed_group_rejected(self):
        people=self.party();people[2]['name']='123'
        self.assertEqual(self.request('POST','/api/bookings',{**self.payload(),'passengers':people})[0],400)
        for people in [None,[],[None],[{'name':'Demo','kind':'pilot'}]]:
            self.assertEqual(self.request('POST','/api/bookings',{**self.payload(),'passengers':people})[0],400)
        self.assertFalse(self.system.bookings)

    def test_one_conflicting_seat_does_not_book_rest_of_group(self):
        first=flights_on(self.day)[0].with_fare('eco_comfort')
        self.system.reserve(first,'Existing Passenger','3D',0)
        self.assertEqual(self.request('POST','/api/bookings',self.payload())[0],400)
        self.assertEqual(self.system.occupied_seats(first.flight_id),{'3D'})
        self.assertEqual(len(self.system.bookings),1)

    def test_failed_save_preserves_all_seats(self):
        with patch.object(self.system._store,'save',side_effect=StorageError('Disk full')):
            self.assertEqual(self.request('POST','/api/bookings',self.payload())[0],503)
        self.assertFalse(self.system.bookings)
        self.assertFalse(self.system.occupied_seats(self.payload()['flight_id']))

    def test_mixed_cabin_round_trip_reserves_and_releases_four_seats(self):
        people=self.party();people[0]['return_seat']='1A';people[1]['return_seat']='1B'
        payload={**self.payload(),'trip_type':'round_trip','return_flight_id':'AB102-'+self.day,
                 'return_fare_family':'business_promo','passengers':people}
        booking=self.reserve(payload)
        self.assertEqual(self.system.occupied_seats(payload['return_flight_id']),{'1A','1B'})
        loaded=AirlineBookingSystem(self.root/'data.json',self.root/'tickets')
        self.assertEqual(len(loaded.find(booking['reference']).legs()),2)
        _,result,_=self.request('POST','/api/bookings/'+booking['reference']+'/cancel',{})
        self.assertEqual(result['booking']['refund_amount'],1_985_000*75//100)
        self.assertFalse(self.system.occupied_seats(payload['flight_id']))
        self.assertFalse(self.system.occupied_seats(payload['return_flight_id']))

    def test_tampered_saved_group_does_not_silently_load(self):
        self.reserve();path=self.root/'data.json';data=json.loads(path.read_text())
        data['bookings'][0]['passengers'][1]['seat']='3C'
        path.write_text(json.dumps(data))
        with self.assertRaises(StorageError):
            AirlineBookingSystem(path,self.root/'tickets')

if __name__=='__main__':
    unittest.main()
