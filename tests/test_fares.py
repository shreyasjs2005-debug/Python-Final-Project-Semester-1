"""Fare prices, cabin capacity, persistence and round-trip rules via the HTTP API."""
import unittest
from booking_system import AirlineBookingSystem
from models import flights_on
import test_api as base_api


class FareTests(unittest.TestCase):
    setUp = base_api.ApiTests.setUp
    stop = base_api.ApiTests.stop
    request = base_api.ApiTests.request

    def test_three_distinct_times_and_python_fares(self):
        _, result, _ = self.request('GET', '/api/flights?origin=CGK&destination=DPS&date=' + self.day)
        flights = result['flights']
        self.assertEqual(len(flights), 3)
        self.assertEqual(len({f['departure'] for f in flights}), 3)
        self.assertEqual(len({f['flight_id'] for f in flights}), 3)
        self.assertEqual(flights[0]['duration_minutes'], 110)
        fares = {f['id']: f for f in flights[0]['fares']}
        self.assertEqual(fares['business_promo']['price'], 2_677_500)
        self.assertEqual(fares['eco_comfort']['available_seats'], 36)
        self.assertEqual(fares['business_comfort']['available_seats'], 12)

    def test_fare_seats_and_forged_prices(self):
        payload = {**self.fields, 'fare_family': 'business_comfort', 'base_fare': 1, 'total': 1}
        status, quote, _ = self.request('POST', '/api/quote', payload)
        self.assertEqual(status, 200, quote)
        self.assertEqual(quote['base_fare'], 4_675_000)
        self.assertEqual(quote['seat_fee'], 0)
        self.assertEqual(quote['total'], 4_775_000)
        self.assertEqual(self.request('POST', '/api/quote', {**payload, 'seat': '3C'})[0], 400)
        self.assertEqual(self.request('POST', '/api/quote', {**payload, 'fare_family': 'eco_comfort'})[0], 400)
        self.assertEqual(self.request('POST', '/api/quote', {**payload, 'fare_family': 'fake'})[0], 400)
        self.assertEqual(self.request('POST', '/api/quote', {**payload, 'fare_family': []})[0], 400)

    def test_seat_endpoint_limits_to_cabin(self):
        path = '/api/flights/' + self.fields['flight_id'] + '/seats?fare_family='
        _, business, _ = self.request('GET', path + 'business_promo')
        _, economy, _ = self.request('GET', path + 'eco_comfort')
        self.assertEqual(len(business['seats']), 12)
        self.assertEqual(len(economy['seats']), 36)
        self.assertFalse(set(business['seats']) & set(economy['seats']))

    def test_fare_survives_save_ticket_reload_and_refund(self):
        status, result, _ = self.request('POST', '/api/bookings', {**self.fields, 'fare_family': 'business_comfort'})
        self.assertEqual(status, 201, result)
        booking = result['booking']
        loaded = AirlineBookingSystem(self.root / 'data.json', self.root / 'tickets')
        self.assertEqual(loaded.find(booking['reference']).flight['fare_family'], 'business_comfort')
        ticket = loaded.ticket_text(booking['reference'])
        self.assertIn('Business Comfort', ticket)
        self.assertIn('2 × 32 kg', ticket)
        _, result, _ = self.request('POST', '/api/bookings/' + booking['reference'] + '/cancel', {})
        self.assertEqual(result['booking']['refund_amount'], booking['total'] * 75 // 100)
        self.assertFalse(self.system.occupied_seats(booking['flight']['flight_id']))
        loaded = AirlineBookingSystem(self.root / 'data.json', self.root / 'tickets')
        self.assertEqual(loaded.find(booking['reference']).refund_amount, booking['total'] * 75 // 100)

    def test_non_refundable_fare_still_releases_seat(self):
        _, result, _ = self.request('POST', '/api/bookings', {**self.fields, 'fare_family': 'business_promo'})
        reference = result['booking']['reference']
        _, result, _ = self.request('POST', '/api/bookings/' + reference + '/cancel', {})
        self.assertEqual(result['booking']['refund_amount'], 0)
        self.assertFalse(self.system.occupied_seats(self.fields['flight_id']))

    def test_capacity_shared_across_business_products_not_departures(self):
        first = flights_on(self.day)[0]
        self.system.reserve(first.with_fare('business_promo'), 'Test Passenger', '1A', 0)
        self.assertEqual(self.request('POST', '/api/bookings', {**self.fields, 'fare_family': 'business_comfort'})[0], 400)
        later = next(f for f in flights_on(self.day) if f.number == 'AB103')
        other = self.system.reserve(later.with_fare('business_comfort'), 'Test Passenger', '1A', 0)
        self.assertEqual(other.status, 'CONFIRMED')

    def test_mixed_cabin_round_trip(self):
        payload = {**self.fields, 'seat': '3C', 'fare_family': 'eco_comfort',
                   'trip_type': 'round_trip', 'return_flight_id': 'AB102-' + self.day,
                   'return_seat': '1A', 'return_fare_family': 'business_promo'}
        status, result, _ = self.request('POST', '/api/bookings', payload)
        self.assertEqual(status, 201, result)
        booking = result['booking']
        self.assertEqual(booking['base_fare'], 850_000 + 2_677_500)
        self.assertEqual(booking['seat_fee'], 0)
        _, cancelled, _ = self.request('POST', '/api/bookings/' + booking['reference'] + '/cancel', {})
        self.assertEqual(cancelled['booking']['refund_amount'], (850_000 + 100_000) * 75 // 100)
        self.assertFalse(self.system.occupied_seats(payload['return_flight_id']))

    def test_legacy_flight_snapshot_without_family_still_loads(self):
        import json
        first = flights_on(self.day)[0]
        booked = self.system.reserve(first, 'Legacy Passenger', '1A', 0)
        path = self.root / 'data.json'
        data = json.loads(path.read_text())
        data['bookings'][0]['flight'].pop('fare_family')
        data['bookings'][0].pop('refund_amount')
        path.write_text(json.dumps(data))
        loaded = AirlineBookingSystem(path, self.root / 'tickets')
        self.assertEqual(loaded.find(booked.reference).total, booked.total)
        self.assertEqual(loaded.find(booked.reference).cancellation_refund(), booked.total)

if __name__ == '__main__':
    unittest.main()
