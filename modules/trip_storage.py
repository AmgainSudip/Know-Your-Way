import os
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime, timezone
from pathlib import Path


DEFAULT_DATABASE_PATH = (
    Path(__file__).resolve().parents[1] / "data" / "trips.sqlite3"
)


@contextmanager
def _connection(database_path=None):
    path = Path(
        database_path
        or os.environ.get("KNOW_YOUR_WAY_DB_PATH")
        or DEFAULT_DATABASE_PATH
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path, timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def initialize_database(database_path=None):
    with _connection(database_path) as connection:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS trips (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                origin_name TEXT NOT NULL,
                origin_lat REAL NOT NULL,
                origin_lon REAL NOT NULL,
                destination_name TEXT,
                destination_lat REAL,
                destination_lon REAL,
                travel_date TEXT NOT NULL,
                note TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS trip_stops (
                id INTEGER PRIMARY KEY,
                trip_id INTEGER NOT NULL REFERENCES trips(id) ON DELETE CASCADE,
                position INTEGER NOT NULL,
                name TEXT NOT NULL,
                lat REAL NOT NULL,
                lon REAL NOT NULL,
                UNIQUE(trip_id, position)
            );
            CREATE INDEX IF NOT EXISTS trip_stops_trip_idx
                ON trip_stops(trip_id, position);
            CREATE TABLE IF NOT EXISTS trip_cost_preferences (
                trip_id INTEGER PRIMARY KEY REFERENCES trips(id) ON DELETE CASCADE,
                fuel_efficiency_mpg REAL,
                fuel_price_per_gallon REAL,
                toll_budget REAL,
                round_trip INTEGER NOT NULL DEFAULT 0,
                updated_at TEXT NOT NULL
            );
            """
        )
        _ensure_column(connection, "trips", "return_date", "TEXT")
        _ensure_column(connection, "trips", "note", "TEXT NOT NULL DEFAULT ''")
        _remove_email_storage(connection)


def list_trips(database_path=None):
    initialize_database(database_path)
    with _connection(database_path) as connection:
        rows = connection.execute(
            """
            SELECT id, name, origin_name, destination_name, travel_date,
                   return_date, note,
                   updated_at
            FROM trips
            ORDER BY updated_at DESC, id DESC
            """
        ).fetchall()
    return [dict(row) for row in rows]


def get_trip(trip_id, database_path=None):
    initialize_database(database_path)
    with _connection(database_path) as connection:
        row = connection.execute(
            "SELECT * FROM trips WHERE id = ?",
            (trip_id,),
        ).fetchone()
        if row is None:
            return None
        trip = dict(row)
        trip["stops"] = [
            dict(stop)
            for stop in connection.execute(
                """
                SELECT id, position, name, lat, lon
                FROM trip_stops
                WHERE trip_id = ?
                ORDER BY position
                """,
                (trip_id,),
            ).fetchall()
        ]
    return trip


def create_trip(
    name,
    origin,
    destination,
    travel_date,
    database_path=None,
    return_date=None,
    stops=(),
    note="",
):
    initialize_database(database_path)
    name = _required_text(name, "Trip name")
    travel_date = _travel_date(travel_date)
    return_date = _return_date(return_date, travel_date)
    now = datetime.now(timezone.utc).isoformat()
    with _connection(database_path) as connection:
        cursor = connection.execute(
            """
            INSERT INTO trips (
                name, origin_name, origin_lat, origin_lon, destination_name,
                destination_lat, destination_lon, travel_date,
                return_date, note, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                name,
                _required_text(origin.get("name"), "Starting location"),
                float(origin["lat"]),
                float(origin["lon"]),
                destination.get("name") if destination else None,
                float(destination["lat"]) if destination else None,
                float(destination["lon"]) if destination else None,
                travel_date.isoformat(),
                return_date.isoformat() if return_date else None,
                str(note or "").strip(),
                now,
                now,
            ),
        )
        trip_id = cursor.lastrowid
        for position, stop in enumerate(stops):
            connection.execute(
                """
                INSERT INTO trip_stops (trip_id, position, name, lat, lon)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    trip_id,
                    position,
                    _required_text(stop.get("name"), "Stop name"),
                    float(stop["lat"]),
                    float(stop["lon"]),
                ),
            )
        return trip_id


def update_trip(
    trip_id,
    name,
    origin,
    destination,
    travel_date,
    database_path=None,
    return_date=None,
    stops=None,
    note="",
):
    initialize_database(database_path)
    name = _required_text(name, "Trip name")
    travel_date = _travel_date(travel_date)
    return_date = _return_date(return_date, travel_date)
    with _connection(database_path) as connection:
        cursor = connection.execute(
            """
            UPDATE trips
            SET name = ?, origin_name = ?, origin_lat = ?, origin_lon = ?,
                destination_name = ?, destination_lat = ?, destination_lon = ?,
                travel_date = ?, return_date = ?, note = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                name,
                _required_text(origin.get("name"), "Starting location"),
                float(origin["lat"]),
                float(origin["lon"]),
                destination.get("name") if destination else None,
                float(destination["lat"]) if destination else None,
                float(destination["lon"]) if destination else None,
                travel_date.isoformat(),
                return_date.isoformat() if return_date else None,
                str(note or "").strip(),
                datetime.now(timezone.utc).isoformat(),
                trip_id,
            ),
        )
        if cursor.rowcount == 0:
            raise KeyError(f"Trip {trip_id} does not exist.")
        if stops is not None:
            connection.execute(
                "DELETE FROM trip_stops WHERE trip_id = ?",
                (trip_id,),
            )
            for position, stop in enumerate(stops):
                connection.execute(
                    """
                    INSERT INTO trip_stops (trip_id, position, name, lat, lon)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        trip_id,
                        position,
                        _required_text(stop.get("name"), "Stop name"),
                        float(stop["lat"]),
                        float(stop["lon"]),
                    ),
                )


def duplicate_trip(trip_id, database_path=None):
    initialize_database(database_path)
    with _connection(database_path) as connection:
        trip = connection.execute(
            "SELECT * FROM trips WHERE id = ?",
            (trip_id,),
        ).fetchone()
        if trip is None:
            raise KeyError(f"Trip {trip_id} does not exist.")
        now = datetime.now(timezone.utc).isoformat()
        cursor = connection.execute(
            """
            INSERT INTO trips (
                name, origin_name, origin_lat, origin_lon, destination_name,
                destination_lat, destination_lon, travel_date,
                return_date, note, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                f"{trip['name']} (copy)",
                trip["origin_name"],
                trip["origin_lat"],
                trip["origin_lon"],
                trip["destination_name"],
                trip["destination_lat"],
                trip["destination_lon"],
                trip["travel_date"],
                trip["return_date"],
                trip["note"],
                now,
                now,
            ),
        )
        new_trip_id = cursor.lastrowid
        connection.execute(
            """
            INSERT INTO trip_stops (trip_id, position, name, lat, lon)
            SELECT ?, position, name, lat, lon
            FROM trip_stops
            WHERE trip_id = ?
            """,
            (new_trip_id, trip_id),
        )
        connection.execute(
            """
            INSERT INTO trip_cost_preferences (
                trip_id, fuel_efficiency_mpg, fuel_price_per_gallon,
                toll_budget, round_trip, updated_at
            )
            SELECT ?, fuel_efficiency_mpg, fuel_price_per_gallon,
                   toll_budget, round_trip, ?
            FROM trip_cost_preferences
            WHERE trip_id = ?
            """,
            (new_trip_id, now, trip_id),
        )
        return new_trip_id


def delete_trip(trip_id, database_path=None):
    initialize_database(database_path)
    with _connection(database_path) as connection:
        cursor = connection.execute("DELETE FROM trips WHERE id = ?", (trip_id,))
        return cursor.rowcount > 0


def add_stop(trip_id, stop, database_path=None):
    initialize_database(database_path)
    with _connection(database_path) as connection:
        if connection.execute(
            "SELECT 1 FROM trips WHERE id = ?",
            (trip_id,),
        ).fetchone() is None:
            raise KeyError(f"Trip {trip_id} does not exist.")
        position = connection.execute(
            "SELECT COALESCE(MAX(position), -1) + 1 FROM trip_stops WHERE trip_id = ?",
            (trip_id,),
        ).fetchone()[0]
        cursor = connection.execute(
            """
            INSERT INTO trip_stops (trip_id, position, name, lat, lon)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                trip_id,
                position,
                _required_text(stop.get("name"), "Stop name"),
                float(stop["lat"]),
                float(stop["lon"]),
            ),
        )
        connection.execute(
            "UPDATE trips SET updated_at = ? WHERE id = ?",
            (datetime.now(timezone.utc).isoformat(), trip_id),
        )
        return cursor.lastrowid


def remove_stop(trip_id, stop_id, database_path=None):
    initialize_database(database_path)
    with _connection(database_path) as connection:
        cursor = connection.execute(
            "DELETE FROM trip_stops WHERE id = ? AND trip_id = ?",
            (stop_id, trip_id),
        )
        if cursor.rowcount:
            remaining_stops = connection.execute(
                """
                SELECT id FROM trip_stops
                WHERE trip_id = ?
                ORDER BY position
                """,
                (trip_id,),
            ).fetchall()
            for position, row in enumerate(remaining_stops):
                connection.execute(
                    "UPDATE trip_stops SET position = ? WHERE id = ?",
                    (position, row["id"]),
                )
            connection.execute(
                "UPDATE trips SET updated_at = ? WHERE id = ?",
                (datetime.now(timezone.utc).isoformat(), trip_id),
            )
        return cursor.rowcount > 0


def get_trip_cost_preferences(trip_id, database_path=None):
    initialize_database(database_path)
    with _connection(database_path) as connection:
        row = connection.execute(
            """
            SELECT fuel_efficiency_mpg, fuel_price_per_gallon, toll_budget,
                   round_trip
            FROM trip_cost_preferences
            WHERE trip_id = ?
            """,
            (trip_id,),
        ).fetchone()
    if row is None:
        return {
            "fuel_efficiency_mpg": None,
            "fuel_price_per_gallon": None,
            "toll_budget": None,
            "round_trip": False,
        }
    return {
        **dict(row),
        "round_trip": bool(row["round_trip"]),
    }


def save_trip_cost_preferences(trip_id, preferences, database_path=None):
    initialize_database(database_path)
    with _connection(database_path) as connection:
        if connection.execute(
            "SELECT 1 FROM trips WHERE id = ?",
            (trip_id,),
        ).fetchone() is None:
            raise KeyError(f"Trip {trip_id} does not exist.")
        connection.execute(
            """
            INSERT INTO trip_cost_preferences (
                trip_id, fuel_efficiency_mpg, fuel_price_per_gallon,
                toll_budget, round_trip, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(trip_id) DO UPDATE SET
                fuel_efficiency_mpg = excluded.fuel_efficiency_mpg,
                fuel_price_per_gallon = excluded.fuel_price_per_gallon,
                toll_budget = excluded.toll_budget,
                round_trip = excluded.round_trip,
                updated_at = excluded.updated_at
            """,
            (
                trip_id,
                preferences["fuel_efficiency_mpg"],
                preferences["fuel_price_per_gallon"],
                preferences["toll_budget"],
                int(preferences["round_trip"]),
                datetime.now(timezone.utc).isoformat(),
            ),
        )
    return get_trip_cost_preferences(trip_id, database_path)


def _required_text(value, label):
    text = str(value or "").strip()
    if not text:
        raise ValueError(f"{label} cannot be blank.")
    return text


def _travel_date(value):
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value))


def _return_date(value, travel_date):
    if value in (None, ""):
        return None
    result = value if isinstance(value, date) else date.fromisoformat(str(value))
    if result < travel_date:
        raise ValueError("Return date cannot be before the departure date.")
    return result


def _ensure_column(connection, table, column, definition):
    columns = {
        row["name"] for row in connection.execute(f"PRAGMA table_info({table})")
    }
    if column not in columns:
        connection.execute(
            f"ALTER TABLE {table} ADD COLUMN {column} {definition}"
        )


def _remove_email_storage(connection):
    connection.execute("DROP TABLE IF EXISTS sent_alerts")
    connection.execute("DROP TABLE IF EXISTS app_preferences")
    columns = {
        row["name"] for row in connection.execute("PRAGMA table_info(trips)")
    }
    for column in ("notification_email", "email_notifications"):
        if column in columns:
            connection.execute(f"ALTER TABLE trips DROP COLUMN {column}")
