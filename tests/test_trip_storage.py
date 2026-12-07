import sqlite3
from datetime import date

from modules import trip_storage


def create_sample_trip(database_path):
    return trip_storage.create_trip(
        "Family visit",
        {"name": "Salisbury", "lat": 35.67, "lon": -80.47},
        {"name": "Washington, DC", "lat": 38.90, "lon": -77.04},
        date(2026, 12, 8),
        database_path=database_path,
    )


def test_trip_persists_and_can_be_edited_and_duplicated(tmp_path):
    database_path = tmp_path / "trips.sqlite3"
    trip_id = create_sample_trip(database_path)
    loaded = trip_storage.get_trip(trip_id, database_path)

    assert loaded["name"] == "Family visit"
    assert loaded["travel_date"] == "2026-12-08"
    assert loaded["note"] == ""
    assert trip_storage.list_trips(database_path)[0]["id"] == trip_id

    trip_storage.update_trip(
        trip_id,
        "Updated visit",
        {"name": "Salisbury, NC", "lat": 35.67, "lon": -80.47},
        {"name": "Washington, DC", "lat": 38.90, "lon": -77.04},
        date(2026, 12, 9),
        database_path=database_path,
        note="Bring the museum tickets.",
    )
    duplicate_id = trip_storage.duplicate_trip(trip_id, database_path)

    updated = trip_storage.get_trip(trip_id, database_path)
    assert updated["name"] == "Updated visit"
    assert updated["note"] == "Bring the museum tickets."
    duplicate = trip_storage.get_trip(duplicate_id, database_path)
    assert duplicate["name"] == "Updated visit (copy)"
    assert duplicate["travel_date"] == "2026-12-09"
    assert duplicate["note"] == "Bring the museum tickets."


def test_return_date_persists_and_must_follow_departure(tmp_path):
    database_path = tmp_path / "trips.sqlite3"
    trip_id = trip_storage.create_trip(
        "Family visit",
        {"name": "Salisbury", "lat": 35.67, "lon": -80.47},
        {"name": "Washington, DC", "lat": 38.90, "lon": -77.04},
        date(2026, 12, 8),
        database_path=database_path,
        return_date=date(2026, 12, 11),
    )

    assert trip_storage.get_trip(trip_id, database_path)["return_date"] == (
        "2026-12-11"
    )
    assert trip_storage.list_trips(database_path)[0]["return_date"] == (
        "2026-12-11"
    )
    duplicate_id = trip_storage.duplicate_trip(trip_id, database_path)
    assert trip_storage.get_trip(duplicate_id, database_path)["return_date"] == (
        "2026-12-11"
    )

    try:
        trip_storage.update_trip(
            trip_id,
            "Family visit",
            {"name": "Salisbury", "lat": 35.67, "lon": -80.47},
            {"name": "Washington, DC", "lat": 38.90, "lon": -77.04},
            date(2026, 12, 8),
            database_path=database_path,
            return_date=date(2026, 12, 7),
        )
    except ValueError as error:
        assert "before the departure" in str(error)
    else:
        raise AssertionError("A return date before departure must be rejected.")


def test_initialization_removes_email_storage_and_preserves_trips(tmp_path):
    database_path = tmp_path / "trips.sqlite3"
    with sqlite3.connect(database_path) as connection:
        connection.executescript(
            """
            CREATE TABLE trips (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                origin_name TEXT NOT NULL,
                origin_lat REAL NOT NULL,
                origin_lon REAL NOT NULL,
                destination_name TEXT,
                destination_lat REAL,
                destination_lon REAL,
                travel_date TEXT NOT NULL,
                notification_email TEXT NOT NULL DEFAULT '',
                email_notifications INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            INSERT INTO trips VALUES (
                1, 'Saved trip', 'Start', 1, 2, 'End', 3, 4,
                '2026-12-08', 'saved-address@example.com', 1, 'now', 'now'
            );
            CREATE TABLE app_preferences (
                id INTEGER PRIMARY KEY,
                notification_email TEXT,
                notifications_enabled INTEGER
            );
            CREATE TABLE sent_alerts (
                trip_id INTEGER,
                alert_key TEXT,
                sent_at TEXT
            );
            """
        )

    trip_storage.initialize_database(database_path)
    trip = trip_storage.get_trip(1, database_path)
    assert trip["name"] == "Saved trip"
    assert "notification_email" not in trip
    assert "email_notifications" not in trip

    with sqlite3.connect(database_path) as connection:
        columns = {
            row[1] for row in connection.execute("PRAGMA table_info(trips)")
        }
        tables = {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            )
        }
    assert "notification_email" not in columns
    assert "email_notifications" not in columns
    assert "app_preferences" not in tables
    assert "sent_alerts" not in tables


def test_stops_are_added_removed_and_deleted_with_trip(tmp_path):
    database_path = tmp_path / "trips.sqlite3"
    trip_id = create_sample_trip(database_path)
    trip_storage.add_stop(
        trip_id,
        {"name": "Richmond, VA", "lat": 37.54, "lon": -77.44},
        database_path,
    )
    stop_id = trip_storage.add_stop(
        trip_id,
        {"name": "Fredericksburg, VA", "lat": 38.30, "lon": -77.46},
        database_path,
    )
    trip_storage.add_stop(
        trip_id,
        {"name": "Alexandria, VA", "lat": 38.80, "lon": -77.05},
        database_path,
    )
    duplicate_id = trip_storage.duplicate_trip(trip_id, database_path)

    assert len(trip_storage.get_trip(trip_id, database_path)["stops"]) == 3
    assert len(trip_storage.get_trip(duplicate_id, database_path)["stops"]) == 3
    assert trip_storage.remove_stop(trip_id, stop_id, database_path)
    remaining = trip_storage.get_trip(trip_id, database_path)["stops"]
    assert [stop["name"] for stop in remaining] == [
        "Richmond, VA",
        "Alexandria, VA",
    ]
    assert [stop["position"] for stop in remaining] == [0, 1]
    assert trip_storage.delete_trip(trip_id, database_path)
    assert trip_storage.get_trip(trip_id, database_path) is None


def test_trip_cost_preferences_persist_and_duplicate_with_trip(tmp_path):
    database_path = tmp_path / "trip-costs.sqlite3"
    trip_id = create_sample_trip(database_path)
    preferences = {
        "fuel_efficiency_mpg": 28.5,
        "fuel_price_per_gallon": 3.49,
        "toll_budget": 14.0,
        "round_trip": True,
        "currency": "USD",
        "trip_budget": None,
    }

    saved = trip_storage.save_trip_cost_preferences(
        trip_id,
        preferences,
        database_path,
    )
    duplicate_id = trip_storage.duplicate_trip(trip_id, database_path)

    assert saved == preferences
    assert trip_storage.get_trip_cost_preferences(trip_id, database_path) == preferences
    assert trip_storage.get_trip_cost_preferences(duplicate_id, database_path) == preferences
