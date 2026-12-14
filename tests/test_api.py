"""HTTP integration tests. All server data is stored in temporary directories."""

import http.client
import json
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch

from booking_system import AirlineBookingSystem
from server import create_server
from storage import StorageError


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.system = AirlineBookingSystem(self.root / "data.json", self.root / "tickets")
        self.server = create_server(self.system, port=0)
        self.thread = threading.Thread(target=lambda: self.server.serve_forever(poll_interval=0.01), daemon=True)
        self.thread.start()
        self.addCleanup(self.stop)
        self.day = (date.today() + timedelta(days=1)).isoformat()
        self.fields = {"flight_id": "AB101-" + self.day, "seat": "1A",
                       "passenger": "API Test Passenger", "baggage_kg": 15}

    def stop(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=3)

    def request(self, method, path, payload=None, raw=None, headers=None):
        connection = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=3)
        body = json.dumps(payload).encode() if payload is not None else raw
        request_headers = {"Content-Type": "application/json"} if body is not None else {}
        request_headers.update(headers or {})
        connection.request(method, path, body=body, headers=request_headers)
        response = connection.getresponse()
        data = response.read()
        status, response_headers = response.status, dict(response.getheaders())
        connection.close()
        if response_headers.get("Content-Type", "").startswith("application/json"):
            data = json.loads(data)
        return status, data, response_headers

    def book(self, **overrides):
        status, data, _ = self.request("POST", "/api/bookings", {**self.fields, **overrides})
        self.assertEqual(status, 201, data)
        return data["booking"]

    def test_home_assets_and_config(self):
        for path in ("/", "/styles.css", "/app.js", "/assets/aircraft.svg", "/favicon.svg"):
            status, data, headers = self.request("GET", path)
            self.assertEqual(status, 200, path)
            self.assertGreater(len(data), 30)
            self.assertEqual(headers["X-Content-Type-Options"], "nosniff")
        status, data, _ = self.request("GET", "/api/config")
        self.assertEqual(status, 200)
        self.assertEqual(len(data["seats"]), 48)
        self.assertEqual(data["default_date"], self.day)

    def test_background_video_byte_ranges(self):
        path = "/assets/indonesia-intro.mp4"
        status, data, headers = self.request("GET", path, headers={"Range": "bytes=0-31"})
        self.assertEqual(status, 206)
        self.assertEqual(len(data), 32)
        self.assertEqual(headers["Content-Type"], "video/mp4")
        self.assertTrue(headers["Content-Range"].startswith("bytes 0-31/"))
        status, data, _ = self.request("GET", path, headers={"Range": "bytes=-16"})
        self.assertEqual(status, 206)
        self.assertEqual(len(data), 16)
        self.assertEqual(self.request("GET", path, headers={"Range": "bytes=9999999999-"})[0], 416)
        self.assertEqual(self.request("GET", path, headers={"Range": "bytes=bad"})[0], 416)

    def test_search_and_seat_availability(self):
        status, data, _ = self.request("GET", "/api/flights?origin=CGK&destination=DPS&date=" + self.day)
        self.assertEqual(status, 200)
        self.assertEqual(data["flights"][0]["available_seats"], 48)
        self.book()
        status, data, _ = self.request("GET", "/api/flights/" + self.fields["flight_id"] + "/seats")
        self.assertEqual(status, 200)
        self.assertEqual(data["occupied"], ["1A"])

    def test_quote_is_calculated_by_python(self):
        status, data, _ = self.request("POST", "/api/quote", {**self.fields, "total": 1})
        self.assertEqual(status, 200)
        self.assertEqual(data["total"], 1_060_000)
        booking = self.book(total=1, base_fare=0, seat_fee=0)
        self.assertEqual(booking["total"], 1_060_000)

    def test_lifecycle_lookup_cancel_ticket_and_reload(self):
        booking = self.book()
        reference = booking["reference"]
        status, data, _ = self.request("GET", "/api/bookings/" + reference.lower())
        self.assertEqual(status, 200)
        self.assertEqual(data["booking"]["status"], "CONFIRMED")
        status, ticket, headers = self.request("GET", "/api/bookings/" + reference + "/ticket")
        self.assertEqual(status, 200)
        self.assertIn(reference.encode(), ticket)
        self.assertIn("attachment", headers["Content-Disposition"])
        status, data, _ = self.request("POST", "/api/bookings/" + reference + "/cancel", {})
        self.assertEqual(status, 200)
        self.assertEqual(data["booking"]["status"], "CANCELLED")
        status, ticket, _ = self.request("GET", "/api/bookings/" + reference + "/ticket")
        self.assertIn(b"CANCELLED", ticket)
        reloaded = AirlineBookingSystem(self.root / "data.json", self.root / "tickets")
        self.assertEqual(reloaded.find(reference).status, "CANCELLED")
        self.book()

    def test_duplicate_requests_cannot_book_same_seat_twice(self):
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: self.request("POST", "/api/bookings", self.fields)[0], range(2)))
        self.assertEqual(sorted(results), [201, 400])
        self.assertEqual(len(self.system.bookings), 1)

    def test_bad_fields_and_json_are_rejected(self):
        cases = [{**self.fields, "passenger": ["Invalid"]}, {**self.fields, "seat": None},
                 {**self.fields, "baggage_kg": True}, {**self.fields, "baggage_kg": "15"},
                 {**self.fields, "flight_id": "FAKE-" + self.day}, {**self.fields, "seat": "9Z"},
                 {**self.fields, "passenger": "123"}]
        for fields in cases:
            with self.subTest(fields=fields):
                status, data, _ = self.request("POST", "/api/bookings", fields)
                self.assertIn(status, (400, 404))
                self.assertIn("error", data)
        self.assertEqual(self.request("POST", "/api/bookings", raw=b"broken")[0], 400)
        self.assertEqual(self.request("POST", "/api/bookings", raw=b"[]")[0], 400)
        self.assertFalse(self.system.bookings)

    def test_invalid_search_date_and_unknown_reference(self):
        paths = ["/api/flights", "/api/flights?origin=CGK&destination=CGK&date=" + self.day,
                 "/api/flights?origin=CGK&destination=DPS&date=2000-01-01"]
        for path in paths:
            self.assertEqual(self.request("GET", path)[0], 400)
        self.assertEqual(self.request("GET", "/api/bookings/UNKNOWN")[0], 404)

    def test_cross_origin_host_content_type_and_traversal(self):
        self.assertEqual(self.request("POST", "/api/bookings", self.fields, headers={"Origin": "https://other.example"})[0], 403)
        self.assertEqual(self.request("GET", "/api/bookings", headers={"Host": "other.example"})[0], 403)
        self.assertEqual(self.request("GET", "/api/bookings", headers={"Sec-Fetch-Site": "cross-site"})[0], 403)
        self.assertEqual(self.request("POST", "/api/bookings", self.fields, headers={"Content-Type": "text/plain"})[0], 415)
        self.assertEqual(self.request("GET", "/../booking_system.py")[0], 404)
        self.assertEqual(self.request("GET", "/data/bookings.json")[0], 404)

    def test_failed_save_keeps_previous_state(self):
        with patch.object(self.system._store, "save", side_effect=StorageError("Disk full")):
            status, data, _ = self.request("POST", "/api/bookings", self.fields)
        self.assertEqual(status, 503)
        self.assertIn("not confirmed", data["error"])
        self.assertFalse(self.system.bookings)

    def test_export_failure_still_allows_download(self):
        with patch.object(self.system, "export_ticket", side_effect=OSError("Disk full")):
            status, data, _ = self.request("POST", "/api/bookings", self.fields)
        self.assertEqual(status, 201)
        self.assertIsNotNone(data["warning"])
        reference = data["booking"]["reference"]
        self.assertEqual(self.request("GET", "/api/bookings/" + reference + "/ticket")[0], 200)

    def test_booking_text_is_data_not_html(self):
        booking = self.book(passenger='<img src=x onerror="alert(1)">')
        status, data, headers = self.request("GET", "/api/bookings/" + booking["reference"])
        self.assertEqual(status, 200)
        self.assertEqual(data["booking"]["passenger"], '<img src=x onerror="alert(1)">')
        self.assertTrue(headers["Content-Type"].startswith("application/json"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
