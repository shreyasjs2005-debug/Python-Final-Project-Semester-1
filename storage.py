"""JSON persistence. Invalid files are reported rather than silently reset."""

import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile


class StorageError(Exception):
    """A saved-data file could not be read or safely written."""


class BookingStore:
    def __init__(self, path):
        self.path = Path(path)

    def load(self):
        if not self.path.exists():
            return []
        try:
            with self.path.open(encoding="utf-8") as file:
                data = json.load(file)
            if (not isinstance(data, dict) or data.get("version") != 1
                    or not isinstance(data.get("bookings"), list)):
                raise ValueError("Unexpected file structure.")
            return data["bookings"]
        except (OSError, ValueError) as error:
            raise StorageError("Cannot read {}: {}".format(self.path, error)) from error

    def save(self, bookings):
        temporary_path = None
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            # Replace only after writing the complete new file successfully.
            with NamedTemporaryFile(mode="w", encoding="utf-8",
                                    dir=self.path.parent, delete=False) as file:
                temporary_path = Path(file.name)
                json.dump({"version": 1, "bookings": bookings}, file,
                          indent=2, ensure_ascii=False)
                file.flush()
                os.fsync(file.fileno())
            os.replace(temporary_path, self.path)
        except OSError as error:
            raise StorageError("Cannot save bookings: {}".format(error)) from error
        finally:
            if temporary_path is not None and temporary_path.exists():
                temporary_path.unlink()
