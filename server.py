"""Small local HTTP API using Python's standard library, with no web framework.

The server handles one request at a time. This serializes booking changes and
keeps seat checks and JSON writes together for this single-user application.
"""

import json
import re
from datetime import date, timedelta
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

from airports import AIRPORT_DETAILS
from models import AIRPORTS, BAGGAGE_PRICES, SEATS, FARE_PRODUCTS, flights_on
from storage import StorageError
from passengers import TravelParty
from payments import BANKS, METHODS
from airline_details import CONTACT


STATIC = Path(__file__).resolve().parent / "static"
ASSETS = {"/": ("index.html", "text/html; charset=utf-8"),
          "/app.js": ("app.js", "text/javascript; charset=utf-8"),
          "/styles.css": ("styles.css", "text/css; charset=utf-8"),
          "/assets/aircraft.svg": ("assets/aircraft.svg", "image/svg+xml"),
          "/assets/sunset.avif": ("assets/sunset.avif", "image/avif"),
          "/assets/indonesia-intro.mp4": ("assets/indonesia-intro.mp4", "video/mp4"),
          "/assets/promo-ev-bank.png": ("assets/promo-ev-bank.png", "image/png"),
          "/assets/promo-binus-finance.png": ("assets/promo-binus-finance.png", "image/png"),
          "/assets/promo-binus-ev.png": ("assets/promo-binus-ev.png", "image/png"),
          "/assets/skyair-binus-logo.png": ("assets/skyair-binus-logo.png", "image/png"),
          "/assets/destination-bali.jpg": ("assets/destination-bali.jpg", "image/jpeg"),
          "/assets/destination-raja-ampat.jpg": ("assets/destination-raja-ampat.jpg", "image/jpeg"),
          "/assets/destination-surabaya.jpg": ("assets/destination-surabaya.jpg", "image/jpeg"),
          "/favicon.svg": ("assets/favicon.svg", "image/svg+xml")}


class RequestError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def required_text(data, key, maximum=100):
    value = data.get(key)
    if not isinstance(value, str) or not value.strip() or len(value) > maximum:
        raise RequestError("{} must be non-empty text (maximum {} characters).".format(key, maximum))
    return value.strip()


def flight_by_id(identifier):
    if not isinstance(identifier, str) or "-" not in identifier:
        raise RequestError("Invalid flight identifier.")
    number, travel_date = identifier.split("-", 1)
    for flight in flights_on(travel_date):
        if flight.number == number:
            return flight
    raise RequestError("Flight not found.", 404)


def create_server(system, port=8765):
    """Bind only to this computer. Use port=0 in tests to select a free port."""
    server = HTTPServer(("127.0.0.1", port), BookingHandler)
    server.system = system
    return server


class BookingHandler(BaseHTTPRequestHandler):
    server_version = "SkylineLocal/1.0"

    def log_message(self, format, *args):
        # Log requests without printing passenger details or submitted bodies.
        return

    def do_GET(self):
        self.dispatch("GET")

    def do_POST(self):
        self.dispatch("POST")

    def dispatch(self, method):
        try:
            self.check_local_request(method)
            parsed = urlsplit(self.path)
            path = unquote(parsed.path)
            query = parse_qs(parsed.query)
            if method == "GET" and path in ASSETS:
                filename, content_type = ASSETS[path]
                if content_type == "video/mp4":
                    self.serve_video(STATIC / filename)
                else:
                    self.send_bytes(200, (STATIC / filename).read_bytes(), content_type)
            elif path.startswith("/api/"):
                self.api(method, path, query)
            else:
                raise RequestError("Page not found.", 404)
        except RequestError as error:
            self.send_json(error.status, {"error": str(error)})
        except ValueError as error:
            self.send_json(400, {"error": str(error)})
        except StorageError:
            self.send_json(503, {"error": "Booking data could not be saved. Check folder permissions and disk space; the attempted change was not confirmed."})
        except (BrokenPipeError, ConnectionResetError):
            # Browsers can cancel a video range request when navigating away.
            return
        except OSError:
            self.send_json(500, {"error": "A local file could not be accessed. Check folder permissions and disk space."})

    def check_local_request(self, method):
        expected = "127.0.0.1:{}".format(self.server.server_port)
        if self.headers.get("Host") != expected:
            raise RequestError("Open the app using its printed 127.0.0.1 address.", 403)
        origin = self.headers.get("Origin")
        if origin and origin != "http://" + expected:
            raise RequestError("Requests must come from this local app.", 403)
        if self.headers.get("Sec-Fetch-Site") == "cross-site":
            raise RequestError("Cross-site requests are not allowed.", 403)
        if method == "POST" and self.headers.get("Content-Type", "").split(";", 1)[0] != "application/json":
            raise RequestError("Send application/json data.", 415)

    def body(self):
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            raise RequestError("Invalid body length.")
        if not 0 < length <= 8192:
            raise RequestError("Request body must be between 1 and 8192 bytes.", 413)
        try:
            value = json.loads(self.rfile.read(length).decode("utf-8"))
        except (ValueError, UnicodeError):
            raise RequestError("Request contains invalid JSON.")
        if not isinstance(value, dict):
            raise RequestError("Request body must be a JSON object.")
        return value

    def booking_fields(self, data):
        flight = flight_by_id(required_text(data, "flight_id")).with_fare(data.get("fare_family", "standard"))
        seat = None if "passengers" in data else required_text(data, "seat", 3).upper()
        baggage = data.get("baggage_kg")
        if type(baggage) is not int or baggage not in BAGGAGE_PRICES:
            raise RequestError("Choose 0, 15 or 25 kg of checked baggage.")
        return_flight = return_seat = None
        trip_type = data.get("trip_type", "round_trip" if "return_flight_id" in data else "one_way")
        if trip_type not in ("one_way", "round_trip"):
            raise RequestError("Choose one way or round trip.")
        if trip_type == "round_trip":
            return_flight = flight_by_id(required_text(data, "return_flight_id")).with_fare(data.get("return_fare_family", "standard"))
            return_seat = None if "passengers" in data else required_text(data, "return_seat", 3).upper()
        elif "return_flight_id" in data or "return_seat" in data:
            raise RequestError("Select round trip to include a return flight.")
        return flight, seat, baggage, return_flight, return_seat

    def api(self, method, path, query):
        system = self.server.system
        parts = path.strip("/").split("/")
        if method == "GET" and path == "/api/config":
            self.send_json(200, {"airports": AIRPORTS, "airport_details": AIRPORT_DETAILS,
                                 "min_date": date.today().isoformat(),
                                 "max_date": (date.today() + timedelta(days=365)).isoformat(),
                                 "default_date": (date.today() + timedelta(days=1)).isoformat(),
                                 "seats": SEATS, "baggage_prices": BAGGAGE_PRICES, "fare_products": FARE_PRODUCTS, "payment_banks": BANKS, "payment_methods": METHODS, "contact": CONTACT, "passenger_rules": {"max_total": 9, "adult_min_age": 12, "child_min_age": 2, "infant_fare_percent": 10, "child_fare_percent": 100}})
        elif method == "GET" and path == "/api/flights":
            def parameter(key):
                value = query.get(key, [""])[0]
                if not value:
                    raise RequestError("Missing search field: " + key)
                return value
            trip_type = query.get("trip_type", ["one_way"])[0]
            if trip_type not in ("one_way", "round_trip"):
                raise RequestError("Choose one way or round trip.")
            try:
                counts = {key: int(query.get(key, [default])[0]) for key, default in (("adults", "1"), ("children", "0"), ("infants", "0"))}
            except (ValueError, TypeError):
                raise RequestError("Enter valid whole passenger counts.")
            TravelParty.validate_counts(**counts)
            seated_count = counts["adults"] + counts["children"]
            return_date = parameter("return_date") if trip_type == "round_trip" else None
            flights, inbound = system.search_journey(parameter("origin"), parameter("destination"), parameter("date"), return_date)
            def serialize(items):
                result = []
                for flight in items:
                    occupied = system.occupied_seats(flight.flight_id)
                    fares = []
                    for family, product in FARE_PRODUCTS.items():
                        if family == "standard":
                            continue
                        option = flight.with_fare(family)
                        fares.append({"id": family, **product, "price": option.base_fare,
                                      "available_seats": len(set(option.cabin_seats()) - occupied),
                                      "can_book_party": len(set(option.cabin_seats()) - occupied) >= seated_count,
                                      "party_total": option.base_fare * seated_count + (option.base_fare // 10) * counts["infants"]})
                    result.append({**flight.to_dict(), "available_seats": len(SEATS) - len(occupied), "fares": fares,
                                   "departure_at": flight.departure_moment().isoformat(),
                                   "arrival_at": flight.arrival_moment().isoformat(),
                                   "duration_minutes": int((flight.arrival_moment()-flight.departure_moment()).total_seconds() // 60)})
                return result
            self.send_json(200, {"flights": serialize(flights), "return_flights": serialize(inbound)})
        elif method == "GET" and len(parts) == 4 and parts[1] == "flights" and parts[3] == "seats":
            flight = flight_by_id(parts[2]).with_fare(query.get("fare_family", ["standard"])[0])
            self.send_json(200, {"flight": flight.to_dict(), "seats": flight.cabin_seats(),
                                 "occupied": sorted(system.occupied_seats(flight.flight_id))})
        elif method == "POST" and path == "/api/quote":
            data = self.body()
            flight, seat, baggage, inbound, return_seat = self.booking_fields(data)
            price = system.quote_party(flight, data["passengers"], baggage, inbound) if "passengers" in data else system.quote_journey(flight, seat, baggage, inbound, return_seat)
            self.send_json(200, price)
        elif path == "/api/bookings" and method == "GET":
            self.send_json(200, {"bookings": [booking.to_dict() for booking in reversed(list(system.bookings.values()))]})
        elif path == "/api/bookings" and method == "POST":
            data = self.body()
            flight, seat, baggage, inbound, return_seat = self.booking_fields(data)
            # Python validates the group and computes prices; browser totals are ignored.
            if "payment" in data and not isinstance(data["payment"],dict):
                raise RequestError("Choose a demo bank and payment method.")
            if "passengers" in data:
                booking = system.reserve_party(flight, data["passengers"], baggage, inbound, payment=data.get("payment"))
            else:
                passenger = required_text(data, "passenger", 80)
                booking = system.reserve(flight, passenger, seat, baggage, inbound, return_seat, payment=data.get("payment"))
            warning = None
            try:
                system.export_ticket(booking.reference)
            except OSError:
                warning = "Your booking is saved, but the local ticket file could not be written. You can still download the ticket."
            self.send_json(201, {"booking": booking.to_dict(), "warning": warning})
        elif len(parts) >= 3 and parts[1] == "bookings":
            reference = parts[2]
            try:
                booking = system.find(reference)
            except ValueError:
                raise RequestError("Booking reference not found.", 404)
            if method == "GET" and len(parts) == 3:
                self.send_json(200, {"booking": booking.to_dict()})
            elif method == "POST" and len(parts) == 4 and parts[3] == "cancel":
                self.body()
                booking = system.cancel(reference)
                warning = None
                try:
                    system.export_ticket(reference)
                except OSError:
                    warning = "Cancellation is saved; the old local ticket file could not be refreshed. Download the updated ticket here."
                self.send_json(200, {"booking": booking.to_dict(), "warning": warning})
            elif method == "GET" and len(parts) == 4 and parts[3] == "receipt":
                from receipt import TicketReceipt
                self.send_json(200, {"html": TicketReceipt(booking).html()})
            elif method == "GET" and len(parts) == 4 and parts[3] == "ticket.pdf":
                self.send_bytes(200, system.ticket_pdf(reference), "application/pdf",
                                attachment="SkyAir-BINUS-" + booking.reference + ".pdf")
            elif method == "GET" and len(parts) == 4 and parts[3] == "ticket":
                # Generate from current saved state, even if a prior export failed.
                text = system.ticket_text(reference)
                self.send_bytes(200, text.encode("utf-8"), "text/plain; charset=utf-8",
                                attachment="SkyAir-BINUS-" + booking.reference + ".txt")
            else:
                raise RequestError("Endpoint not found.", 404)
        else:
            raise RequestError("Endpoint not found.", 404)

    def send_json(self, status, value):
        self.send_bytes(status, json.dumps(value, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

    def serve_video(self, path):
        """Support byte ranges, needed for reliable Safari video playback."""
        size = path.stat().st_size
        requested = self.headers.get("Range")
        if not requested:
            self.send_bytes(200, path.read_bytes(), "video/mp4", extra_headers={"Accept-Ranges": "bytes"})
            return
        match = re.fullmatch(r"bytes=(\d*)-(\d*)", requested)
        start, end = 0, size - 1
        if match and any(match.groups()):
            first, last = match.groups()
            if first:
                start = int(first)
                end = min(int(last), size - 1) if last else size - 1
            else:
                start = max(0, size - int(last))
        else:
            start = size
        if start >= size or end < start:
            self.send_bytes(416, b"", "video/mp4", extra_headers={"Content-Range": "bytes */{}".format(size)})
            return
        with path.open("rb") as file:
            file.seek(start)
            data = file.read(end - start + 1)
        self.send_bytes(206, data, "video/mp4", extra_headers={
            "Accept-Ranges": "bytes", "Content-Range": "bytes {}-{}/{}".format(start, end, size)})

    def send_bytes(self, status, body, content_type, attachment=None, extra_headers=None):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "same-origin")
        self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'")
        if attachment:
            self.send_header("Content-Disposition", 'attachment; filename="{}"'.format(attachment))
        for name, value in (extra_headers or {}).items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)
