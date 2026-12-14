# Python Final Project Semester 1 — SkyAir BINUS

An airline booking system with a browser interface inspired by the blue-and-white
airline reference. **Python is the backend language**: it searches flights,
validates seats, calculates prices, reserves/cancels bookings, saves data, and
generates electronic tickets. HTML, CSS and JavaScript provide the interface.

This version uses **no Tkinter, SQLite, Flask or Node.js**. It needs Python 3.9+
and a modern browser. The project was developed and tested on this Mac using
**Python 3.9.6**. Bookings are saved in ordinary JSON files. The application uses
the standard library; systems missing time-zone data may also need `tzdata` (see below).
The app runs locally on your computer and works offline after downloading it.

Saved passenger bookings and generated tickets are excluded from this repository.
Python creates local data and ticket files when you make your own bookings.

## Run it

1. Clone this repository, or download and extract its ZIP.
2. Open the project folder containing `main.py` in VS Code.
3. Open VS Code's integrated terminal in that folder and run:

```sh
python3 main.py
```

On Windows, use `py main.py` if appropriate for your Python installation.
On macOS, you can also double-click **Start Airline Booking.command**, or run:

```sh
zsh "Start Airline Booking.command"
```

Python starts a local server and opens your default browser at:

**http://127.0.0.1:8765/**

Keep the terminal open while using the app. Press **Ctrl+C** in that terminal
to stop it. Closing a browser tab does not stop Python. Confirmed bookings are
already saved, so stopping and restarting the program preserves them.

The older system Python that could not run Tkinter can run this browser version;
it does not import Tkinter or need the special Codex runtime. No extra package is normally needed on this Mac; other systems may need `tzdata`, as explained below.

**Do not open `static/index.html` directly or use VS Code Live Server.** Those
methods do not run the Python booking API. Start `main.py` and use its printed URL.

### Time-zone data on other computers

Python's `zoneinfo` reads the operating system's time-zone database. On Windows
or a minimal system without that database, install the fallback data once:

```sh
python3 -m pip install tzdata
```

On Windows, `py -m pip install tzdata` can be used instead. This is only needed
if the time-zone database is missing (for example, `ZoneInfoNotFoundError`).
See the [official Python zoneinfo documentation](https://docs.python.org/3.9/library/zoneinfo.html#data-sources).

### Other startup options

```sh
python3 main.py --port 8766
python3 main.py --no-browser
```

Use another port if 8765 is occupied. `--no-browser` starts the server without
opening a browser automatically. The optional `--data-dir PATH` stores `data/`
and `tickets/` under a different folder; this is useful for demonstrations/tests.
The default stores data beside the source regardless of the terminal's starting folder.

## Features

- Airline-style home page with the supplied SkyAir BINUS logo, full background video, promotion slideshow and destination cards.
- Search one-way or round-trip flights by airport/date, plus a working airport-swap button.
- Three departures per route/day, with separate Economy and Business prices and cabin availability.
- Cabin-specific seat maps: 36 Economy seats in rows 3–8, 12 Business seats in rows 1–2; separate outbound/return choices.
- Passenger details, baggage choices and live **Python-calculated** fare quotes.
- A review screen and explicit confirmation before saving a reservation.
- Unique references, an airline-style receipt and downloadable PDF tickets ending after Hand Luggage.
- My trips with saved booking history and case-insensitive reference lookup.
- Cancellation confirmation, fare-based simulated refunds and released seats.
- Responsive layouts for desktop and smaller browser windows.
- Help information, clear input errors, keyboard focus styles and accessible form labels.

No real flights, card details, payments or refunds are involved. Use fictional
passenger names for coursework demonstrations.

## Try a booking

1. Leave the initial route as **Jakarta, CGK → Bali, DPS**, with tomorrow's date.
2. Click **Search flights**, expand **Select** under Economy, then select **Eco Comfort** with **Select flight**. Use **More details** to inspect the comparison.
3. Click **3C**, enter **Test Passenger**, and choose **Extra 15 kg** baggage.
4. Check the total: Rp 850.000 base + Rp 0 seat + Rp 100.000 additional baggage
   = **Rp 950.000**. The fare includes 1 × 23 kg before extra baggage.
5. Click **Review booking**, inspect the details, then **Confirm & book**.
6. Confirm in the dialog. Choosing **Go back** creates no booking.
7. The electronic ticket shows your generated reference. **Download e-ticket**
   downloads a `.pdf` receipt through your browser. A legacy text endpoint is still available.
8. Open **My trips** to look up or reopen the saved booking.
9. Click **Cancel booking** on the ticket and confirm. Its status becomes CANCELLED
   and seat 3C becomes available again for that flight/date.
10. Restart Python and open **My trips** to see the saved history.

The passenger name must contain letters and be 2–80 characters long. A valid
name, a selected seat, and a successful fare quote are needed to enable Review.

## Sample routes and pricing

There are three fictional daily services in each direction between CGK (Jakarta),
DPS (Bali), and SUB (Surabaya). Dates range from today through 365 days ahead.
The app checks both the date and the airport-local departure time. Flights are unavailable for booking at or after departure, including flights departing today.

| Component | Price |
|---|---|
| CGK ↔ DPS base fare | Rp 850.000 |
| CGK ↔ SUB base fare | Rp 650.000 |
| SUB ↔ DPS base fare | Rp 550.000 |
| Eco Comfort | Route base; 1 × 23 kg included |
| Business Promo / Affordable / Comfort | 315% / 380% / 550% of route base; 2 × 32 kg included |
| Seat selection in the selected cabin | Included |
| 0 / 15 / 25 kg additional baggage | Rp 0 / Rp 100.000 / Rp 175.000 per flight |

The later daily services add Rp 75.000 and Rp 125.000 to the route base before the cabin multiplier. Older Standard bookings retain their original seat fees and full-refund rules. New Eco Comfort and Business Comfort fares refund 75%; Business Promo and Business Affordable refund zero. Prices are integers in whole rupiah; no separate
tax is calculated. Times are local to each airport. Bali is one hour ahead of
Jakarta/Surabaya, explaining the same-clock departure/arrival in the sample
DPS-to-SUB schedule.

Both one-way and round-trip journeys support up to nine travellers per booking, including adults, children and lap infants. Accounts,
live airline services, email delivery and actual payment processing are outside
this version's scope. Cancelled records remain in history. A booking can only be cancelled before its first flight departs; round trips cannot be cancelled once the outbound flight has departed.

## What each technology does

| Technology | Responsibility |
|---|---|
| **Python** | Server, flight search, seat availability, validation, prices, booking rules, files and tickets |
| **HTML** | Page structure, forms, buttons and content |
| **CSS** | Colours, spacing, layout and responsive design |
| **JavaScript** | Button actions, screen navigation, sending requests and displaying Python's responses |
| **JSON** | Data exchanged between browser and Python, and booking storage on disk |

Example: clicking seat 1A sends its label and baggage choice to Python. Python
calculates the price and returns a JSON response. JavaScript displays that price.
When confirming, Python recalculates from its own fare rules; a price supplied
or changed in the browser cannot override the final booking price.

## Project structure

| File | Purpose |
|---|---|
| `main.py` | Entry point, startup options, browser opening and server lifecycle |
| `server.py` | Local HTTP server, API routes, validation and HTTP responses |
| `models.py` | Flight/Booking classes, airports, schedule, seats and date/fare rules |
| `booking_system.py` | Search, quotes, reservation/cancellation, references, ticket generation |
| `storage.py` | JSON loading and safe replacement of booking data |
| `passengers.py` | Passenger and TravelParty classes: counts, guardian links, seats and individual fares |
| `airports.py` | Indonesian airport names, codes, time zones and schedule identifiers |
| `airline_details.py` | Shared customer support phone and email |
| `payments.py` | Fictional banks, payment choices and simulated transaction validation |
| `receipt.py` | Shared ticket content and HTML/text receipts |
| `receipt_pdf.py` | PDF ticket layout and PDF byte generation |
| `static/index.html` | All UI screens and form structure |
| `static/styles.css` | All visual styles, layouts and responsive rules |
| `static/app.js` | UI events and requests to Python |
| `static/assets/` | Airline logos, destination photos, promotional banners and background video |
| `tests/` | Business-rule and HTTP integration tests |

The backend demonstrates functions, loops, conditionals, classes/methods, lists,
tuples, dictionaries, sets, imported modules, file handling and exceptions.
`http.server`, `argparse`, `json`, `datetime`, `pathlib`, `uuid`, `webbrowser`,
and the other Python imports are from the standard library. `@dataclass` supplies
constructors for small data classes.

### Main Python interfaces

| Request | Behaviour |
|---|---|
| `GET /api/config` | Airport choices, seat labels, allowed dates and baggage prices |
| `GET /api/flights?origin=CGK&destination=DPS&date=YYYY-MM-DD` | Flight search and available seat count |
| `GET /api/flights/FLIGHT_ID/seats` | Seat availability for a dated flight |
| `POST /api/quote` | Python-calculated fare for `flight_id`, `seat`, `baggage_kg` |
| `POST /api/bookings` | Reserve with those fields plus `passenger`; returns reference and booking |
| `GET /api/bookings` | All local saved booking history |
| `GET /api/bookings/REFERENCE` | Find one booking |
| `POST /api/bookings/REFERENCE/cancel` | Cancel with a JSON `{}` body |
| `GET /api/bookings/REFERENCE/ticket.pdf` | Download current PDF receipt |
| `GET /api/bookings/REFERENCE/receipt` | Receipt HTML generated from saved booking data |
| `GET /api/bookings/REFERENCE/ticket` | Legacy UTF-8 text receipt |

The browser's `fetch()` sends JSON with `Content-Type: application/json` for
POST requests. Python sends useful error messages in JSON. The local server
handles one request at a time, so concurrent requests in the same server cannot
both claim the same seat between checking and saving it.

## Persistence and error handling

After the first booking, Python creates:

- `data/bookings.json` for confirmed/cancelled reservations.
- `tickets/REFERENCE.txt` and `tickets/REFERENCE.pdf` for locally generated receipt files.

Downloaded copies go to the browser's chosen download location. Ticket downloads
are generated from the latest saved booking state, so a cancelled booking's next
download says CANCELLED. Existing copies are snapshots.

New JSON is written to a temporary file and replaces the previous file only
after a successful write. In-memory booking state changes after the save succeeds.
Damaged or inconsistent saved data stops startup without overwriting the original.
Ticket-export failure does not undo a successful reservation/cancellation; the
UI reports it and still permits downloading a current ticket.

## Verification

Run from this folder:

```sh
python3 -m unittest discover -s tests -v
```

**All 35 automated tests passed:** 15 business-rule tests, 11 HTTP integration
tests, 8 round-trip tests and a video byte-range test. Tests use temporary directories and local temporary server ports, leaving
your real booking data untouched. Coverage includes prices, date/name/seat input,
persistence, double-booking prevention (including concurrent HTTP requests),
cancellation/rebooking, tickets, corrupted storage, failed saves, altered client
prices, invalid JSON, restricted static-file access and cross-origin rejection.

Manual browser checks also passed for search, live quotes, declined/confirmed
booking, downloaded ticket contents, cancellation, reference lookup, and the
released seat. Desktop and 390-pixel mobile layouts were checked for horizontal
overflow. No browser console errors appeared during the tested flow.

## Troubleshooting and limits

- **Page won't connect:** keep the terminal running and use its printed
  `http://127.0.0.1:PORT/` URL. Do not replace `127.0.0.1` with `localhost`.
- **Port occupied:** stop the existing app with Ctrl+C, or choose another port.
- **Save error:** check write permissions and disk space. A failed save does not
  confirm the attempted change. If the connection drops during confirmation,
  check My trips before retrying because the change may have reached the server.
- **Corrupt JSON:** back it up before investigating. To intentionally start over,
  move `data/bookings.json` elsewhere; this resets tracked bookings and seats.
- **Blank/static form:** run `main.py`, rather than opening HTML directly.
- **Another tab changed availability:** Python checks again before saving.
  Refresh or repeat the search if your selected seat has become unavailable.
- Run only one server instance per data file. This local, single-user coursework
  app is not a public production booking service. It binds to the computer's
  loopback address and has no authentication. Do not expose it to the internet.

## Coursework preparation

Suggested demo: explain the problem, search tomorrow's flight, show seat and
baggage price changes, review and book, download the ticket, restart Python to
show persistence, then cancel and demonstrate the released seat. Explain how
JavaScript requests connect the interface to Python methods and JSON storage.

This package includes the app, tests, README and Mac launcher. The final report
PDF, recorded video, GitHub upload and email submission are not performed here.
AI generated this implementation, documentation and tests; review and understand
the code, adapt it as appropriate, and truthfully complete your instructor's
required AI Use Declaration. No student declaration has been signed for you.

## Round-trip booking

Choose **Round trip** on the home page to reveal the return date. Choose a date
on or after departure, then search. Select the outbound flight and the reversed
return route, and click **Continue to seats**. Switch between the **Outbound seat**
and **Return seat** buttons to choose a seat on each flight. Both choices are
required before review. The checked-baggage allowance applies to each flight and
is charged separately for each; all supplements are included in the combined
Python-calculated price.

For the earliest CGK–DPS service with outbound Eco Comfort seat 3C, return Business Promo seat 1C, and 15 kg extra baggage per flight,
the outbound fare is Rp 950.000, the return fare is Rp 2.777.500, and the combined
total is **Rp 3.727.500**. Both flights are confirmed with one reference and one
electronic ticket. Cancelling that reference cancels the entire journey and
releases both seats; cancelling just one flight is not supported in this version.

Python checks that the return route reverses the outbound route and that return
departure is after outbound arrival, accounting for airport time zones. Same-day
returns are accepted only when the schedule permits them. It validates both
seats before one JSON save, so failure on the return seat does not partially book
the outbound seat.

The search API accepts `trip_type=round_trip` and `return_date=YYYY-MM-DD`. Quote
and booking POSTs add `trip_type: "round_trip"`, `return_flight_id` and
`return_seat` to the original fields. Quotes include a `legs` list and combined
fare fields. Saved bookings add optional `return_flight` and `return_seat` fields;
old one-way records without these fields still load.

The supplied photo is stored unchanged in `static/assets/sunset.avif`. CSS places
it behind the hero text with a light contrast overlay. No image generation,
Tkinter or SQL database is used.

## Background video

The hero banner plays the complete user-supplied `combined_video_smooth.mp4`,
without trimming, re-encoding, or changing its content. It is stored under the
existing asset filename `static/assets/indonesia-intro.mp4` for compatibility.
It autoplays muted, loops after the full video ends, plays inline on mobile, and
has a pause/play button. Playback pauses away from the home page or when the
tab is hidden. Reduced-motion users start paused. The sunset image is retained
only as a poster/fallback. Python supports video byte ranges for Safari playback.

## Cabin fares and comparisons

The search screen displays three independent services for each route and date. **Select** expands either Eco Comfort or three Business products. **More details** opens an English comparison of fifteen features. SkyMiles, rebooking, upgrades, lounge and meal services are clearly marked as policy previews; those services are not operational in this local project.

The browser sends `fare_family` and (for a round trip) `return_fare_family`. Python validates these identifiers, derives prices itself, restricts cabin seats, and saves the selected family inside each flight snapshot. Quote totals, review, electronic tickets and cancellation refunds use those saved choices. Each dated service has separate inventory; Business products share the same twelve physical seats.

New tests in `tests/test_fares.py` verify distinct departures, forged-price rejection, cabin restrictions, shared capacity, mixed-cabin round trips, ticket persistence and partial/zero refunds. Existing saved records without a fare family still load as legacy Standard bookings.

## Adults, children and infants

Click the passenger summary beside the trip type to open **Passengers and cabin**. Use the plus/minus controls, choose Economy or Business, and press **Continue**. **Reset** restores one adult and Economy; closing the dialog without Continue discards draft changes. You can also switch cabins on the results screen.

Project rules are deliberately simple and shown before booking:

- At least one adult (12 years or older), with a maximum of nine travellers in total.
- Children are 2–11 years old. They pay the full displayed fare, get their own seat, and receive the selected fare’s included baggage allowance.
- Infants are under two, pay 10% of the selected fare, and travel on a different accompanying adult’s lap. They receive no separate seat or checked-baggage allowance.
- Passenger types are declared by the user; this version does not collect dates of birth.
- Optional additional baggage is charged per adult/child on each flight.
- Enter every traveller’s name. Use **Choose a seat for** to assign distinct seats to all adults/children, on both flights if applicable.
- One reference and electronic ticket cover everyone. Confirmation saves every seat atomically; cancellation releases them all and applies each flight’s fare refund rule to the group total.

These are fictional coursework policies, not real-airline fare rules. Existing single-passenger JSON records still load.

### Python OOP used for this feature

`Passenger` represents one traveller and calculates that person’s fare. `TravelParty` contains Passenger objects and validates counts, accompanying adults and unique seats. `Flight` owns cabin/fare rules; `Booking` contains the party and dated flights; `AirlineBookingSystem` coordinates search, quotes, saving and cancellation; `BookingStore` handles JSON files. This demonstrates composition and methods together with ordinary functions, conditions, loops, lists, dictionaries, sets, string validation, exceptions and file handling.

Python remains authoritative: group prices shown in search, quotes, reservations, persistence and refunds are computed or validated in Python. JavaScript handles the counters, passenger form and seat-map interactions.

`tests/test_passengers.py` covers infant pricing, invalid counts/guardians/names, duplicate and conflicting seats, atomic save failure, family round trips, ticket contents, persistence and cancellation. The complete test suite has 55 passing tests.

## Light booking flow

The passenger/cabin selector uses a white background with blue accents. After searching, a four-step bar shows **1 Flight → 2 Passengers → 3 Seat & Extras → 4 Summary**. Passenger names are collected at step 2; **Continue to seats & extras** advances to individual seats and baggage. The active stage is announced through `aria-current`.

The route summary stays above the booking screens with dotted directional arrows (one arrow for one-way, two for round-trip), travel dates, cabin and passenger counts, plus **Change Search**. The booking still uses a simulated confirmation with no payment details.

## Electronic ticket receipt

The e-ticket uses the supplied reference’s document structure with SkyAir BINUS branding: issuing office, passenger names and receipt IDs, flight segments, seats and baggage, payment/fare details, receipt remarks, baggage policy, then **Hand Luggage**. No legal-notice pages, special-services link or later sections are included. The source PDF’s personal information, payment-card information, contact details and branding are not copied into generated tickets.

`receipt.py` contains the `TicketReceipt` class and the common content for screen and text. `receipt_pdf.py` uses `ReceiptPdf` and `PdfDocument` classes to produce a real PDF using Python’s standard library and the bundled print logo; no PDF package needs installing to run the app. PDF text uses the standard Windows-1252 Helvetica fonts; the browser receipt supports Unicode names.

**Download e-ticket PDF** downloads the current receipt. **Print receipt** prints only the receipt document. Cancellation and download buttons are outside the receipt and do not appear in the PDF or printout. Cancelling a booking refreshes both saved text and PDF copies. Print and download always reflect the stored status.

## Fictional bank payments and customer support

Step 4 (Summary) includes BINUS Finance, EV Bank, SkyVista Bank and Nusantara Trust Bank. Each offers debit card, credit card and net banking. After choosing a bank/method, **Simulate payment & book** creates a local transaction together with the reservation. There is no real bank connection, money movement, card entry, password or OTP.

`payments.py` defines the `Payment` class. Python validates the bank and method, derives the amount from the fare, generates an `SBPAY-` transaction ID and saves the payment in the booking’s JSON record. The e-ticket’s Payment Details section includes the selected bank, method, simulated status, amount and transaction reference. Old records without a bank remain readable.

`airline_details.py` provides the customer-support phone **+62 88211672036** and email **shreyas.jingade@binus.ac.id** to the footer, Help and electronic receipts. The receipt still ends at Hand Luggage. Existing generated receipts have been refreshed to include these details.

### Searchable airports

The From and To fields search 11 Indonesian airports by city, airport name, country or code.
Each light dropdown row shows the full airport name and an airport-code badge.
The network includes CGK, DPS, SUB, UPG, KNO, BPN, YIA, BTH, SOQ (Sorong / Raja Ampat gateway), AAP and AMQ.
`airports.py` holds the shared catalogue used by search, tickets and time zones.
New routes have three fictional daily departures with Economy/Business and return bookings.
Their fares and durations are estimated for coursework, not real airline schedules.
Python's standard-library `zoneinfo` handles Indonesia’s three time zones; arrival dates can be the next day.
Existing AB flight numbers and fares are preserved.

### One-click startup in VS Code

Open `main.py` and click **Run Python File** (the triangle at the top right).
The first run starts Python and opens the default browser automatically.
Clicking Run again opens the existing SkyAir BINUS website instead of reporting an address-in-use error.
If another application owns the port, Python chooses an unused local port and opens that address.
Keep the original server terminal open; press Control+C there to stop the server.
If the browser cannot open automatically, the terminal prints the link to open manually.
Live Server is not needed.

### Destination card photos

- Bali: Luiz Guimaraes / Unsplash — https://unsplash.com/photos/4URi5BIvZC4
- Raja Ampat: Simon Spring / Unsplash — https://unsplash.com/photos/Szabb9A5U4o
- Surabaya (Suramadu Bridge): Traveloka — https://www.traveloka.com/id-id/explore/destination/wisata-malam-di-surabaya-acc/79813

Photos are stored locally in `static/assets/destination-*.jpg`. The Raja Ampat card selects Sorong (SOQ), the gateway airport, in the booking form.

### Simple OOP encapsulation (for the project explanation)

Encapsulation means keeping important data inside a class and controlling how other code uses it.

| Example in this project | Meaning |
| --- | --- |
| `AirlineBookingSystem.__bookings` | Private collection of the actual bookings. |
| `Booking.__seat` and `Booking.__return_seat` | Private seat assignments; no public setters. |
| `Passenger.__seat` and `Passenger.__return_seat` | Private passenger seat choices. |
| `_store`, `_ticket_directory`, `_name` | Protected-style internal attributes, using Python's single-underscore convention. |
| `@property` | Lets other code read a value without assigning a new one. |

For example, `booking.seat` reads the seat, but `booking.seat = "1A"` raises `AttributeError`.
`system.bookings` returns a new dictionary, so clearing that copy does not delete real bookings.
Flight, passenger and payment dictionaries/lists returned from a booking are also copies.
`Flight` uses `@dataclass(frozen=True)`, making its public fields read-only after creation.

All reservations go through `reserve()` or `reserve_party()`, which check the schedule, cabin, price and seat availability before saving.
Cancellation goes through `system.cancel(reference)`. It creates a cancelled booking and saves it before replacing the old one and releasing its seats.
To choose a different seat in this version, cancel and make a new booking; there is no direct seat-change feature.
Existing JSON keys and e-ticket contents are unchanged.

An explanation for the lecturer: "I made the booking collection and seat assignments private. Read-only properties let the interface display them. Booking methods validate changes, and returned copies prevent accidental edits to the stored data."

Python's underscores support encapsulation, not encryption or customer authentication. This remains a local coursework simulation, with no login or booking-ownership checks.

After editing Python files, stop the running server with Control+C in its terminal, then run `main.py` again to load the changes.

### Departure-time checks

Search hides departed flights. Quotes and reservations check again using the current time, so a quote cannot be used to book a flight after it has departed. Each airport's time zone is converted to UTC for comparison, and the exact departure instant is considered departed.

Cancellation is blocked once the first flight departs, even if a return flight is still in the future. The cancelled status and refund are only saved when cancellation is permitted. Saved history and tickets remain viewable after departure.

`booking_system.py` and `models.py` include a short plain-language comment above every method/function to support the project explanation.
