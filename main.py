"""Start the local website with Python only: python3 main.py."""

import argparse
import errno
import json
import threading
import webbrowser
from pathlib import Path
from urllib.request import ProxyHandler, build_opener

from booking_system import AirlineBookingSystem
from server import create_server
from storage import StorageError
from airline_details import CONTACT


ROOT = Path(__file__).resolve().parent


def airline_is_running(port):
    """Check the existing local server before reusing its browser address."""
    if not port:
        return False
    url = "http://127.0.0.1:{}/api/config".format(port)
    try:
        # Local requests should not go through a system internet proxy.
        opener = build_opener(ProxyHandler({}))
        with opener.open(url, timeout=3) as response:
            config = json.loads(response.read(64_000).decode("utf-8"))
        return (isinstance(config, dict)
                and config.get("contact", {}).get("email") == CONTACT["email"]
                and "CGK" in config.get("airports", {})
                and "binus_finance" in config.get("payment_banks", {}))
    except (OSError, ValueError, TypeError, AttributeError):
        return False


def open_website(url, no_browser):
    """Open the default browser, keeping the printed link as a fallback."""
    if not no_browser:
        try:
            if not webbrowser.open(url):
                print("Open this link in your browser: " + url, flush=True)
        except webbrowser.Error:
            print("Open this link in your browser: " + url, flush=True)


def main():
    parser = argparse.ArgumentParser(description="SkyAir BINUS local booking website")
    parser.add_argument("--port", type=int, default=8765, help="Local port (default: 8765)")
    parser.add_argument("--no-browser", action="store_true", help="Do not automatically open the browser")
    parser.add_argument("--data-dir", type=Path, default=ROOT, help="Folder holding data/ and tickets/")
    args = parser.parse_args()
    if not 0 <= args.port <= 65535:
        parser.error("Port must be between 0 and 65535.")
    # A second click on Run should open the website already running.
    if airline_is_running(args.port):
        url = "http://127.0.0.1:{}/".format(args.port)
        print("SkyAir BINUS is already running: " + url, flush=True)
        print("Keep the original server terminal open while using the website.", flush=True)
        open_website(url, args.no_browser)
        return 0
    try:
        system = AirlineBookingSystem(args.data_dir / "data" / "bookings.json", args.data_dir / "tickets")
        try:
            server = create_server(system, port=args.port)
        except OSError as error:
            if error.errno != errno.EADDRINUSE:
                raise
            # Another program (or a busy old server) owns the requested port.
            # Let the operating system choose an unused local port automatically.
            print("Port {} is busy. Choosing another local port.".format(args.port), flush=True)
            server = create_server(system, port=0)
    except (StorageError, OSError) as error:
        print("Could not start SkyAir BINUS:", error)
        return 1
    url = "http://127.0.0.1:{}/".format(server.server_port)
    print("\nSkyAir BINUS is ready: " + url, flush=True)
    print("Python backend · HTML/CSS/JavaScript interface · JSON storage", flush=True)
    print("Keep this terminal open. Press Ctrl+C to stop.\n", flush=True)
    if not args.no_browser:
        timer = threading.Timer(0.5, open_website, args=(url, args.no_browser))
        timer.daemon = True
        timer.start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nSkyAir BINUS stopped. Confirmed changes are saved.")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
