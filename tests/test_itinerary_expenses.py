from datetime import date

from modules import trip_storage
from backend.services.trips import summarize_expenses


def _trip(database_path):
    return trip_storage.create_trip(
        "Road week",
        {"name": "Start", "lat": 35.0, "lon": -80.0},
        {"name": "Finish", "lat": 38.0, "lon": -77.0},
        date(2026, 12, 8),
        return_date=date(2026, 12, 10),
        database_path=database_path,
    )


def test_timed_stops_persist_reorder_and_adjust_later_eta(tmp_path):
    database = tmp_path / "trip.sqlite3"
    trip_id = _trip(database)
    first = trip_storage.add_itinerary_stop(trip_id, {
        "title": "Breakfast", "category": "breakfast", "stop_date": "2026-12-08",
        "arrival_time": "08:00", "duration_minutes": 30,
    }, database_path=database)
    second = trip_storage.add_itinerary_stop(trip_id, {
        "title": "Lunch", "category": "lunch", "stop_date": "2026-12-08",
        "arrival_time": "12:00", "duration_minutes": 45,
    }, database_path=database)
    trip_storage.update_itinerary_stop(trip_id, first, {
        "title": "Breakfast", "category": "breakfast", "stop_date": "2026-12-08",
        "arrival_time": "08:00", "duration_minutes": 30,
        "actual_arrival": "2026-12-08T08:30:00", "completed_at": "2026-12-08T09:00:00",
    }, database_path=database)
    stops = trip_storage.list_itinerary_stops(trip_id, database)
    assert stops[0]["planned_departure"] == "2026-12-08T08:30"
    assert stops[1]["adjusted_eta"] == "12:30"
    assert stops[0]["actual_completion"] == "2026-12-08T09:00:00"
    next_day = trip_storage.add_itinerary_stop(trip_id, {
        "title": "Hotel", "category": "lodging", "stop_date": "2026-12-09",
        "arrival_time": "18:00", "duration_minutes": 600,
    }, database)
    duplicate_id = trip_storage.duplicate_trip(trip_id, database)
    copied = trip_storage.list_itinerary_stops(duplicate_id, database)
    assert [stop["title"] for stop in copied] == ["Breakfast", "Lunch", "Hotel"]
    assert copied[0]["actual_arrival"] is None
    assert copied[0]["completed_at"] is None
    assert copied[2]["id"] != next_day
    reordered = trip_storage.reorder_itinerary_stops(
        trip_id, [second, first, next_day], database
    )
    assert [item["id"] for item in reordered] == [second, first, next_day]
    assert {item["id"]: item["position"] for item in reordered} == {
        second: 0, first: 1, next_day: 2,
    }


def test_expenses_edit_totals_split_and_budget_are_persisted(tmp_path):
    database = tmp_path / "trip.sqlite3"
    trip_id = _trip(database)
    trip_storage.save_trip_cost_preferences(trip_id, {
        "fuel_efficiency_mpg": None, "fuel_price_per_gallon": None,
        "toll_budget": None, "round_trip": False, "currency": "USD", "trip_budget": 500,
    }, database)
    expense = trip_storage.save_trip_expense(trip_id, {
        "title": "Dinner", "category": "food", "amount": 80,
        "currency": "USD", "expense_date": "2026-12-08", "split_count": 4,
    }, database)
    updated = trip_storage.save_trip_expense(trip_id, {
        "title": "Dinner", "category": "food", "amount": 100,
        "currency": "USD", "expense_date": "2026-12-08", "split_count": 4,
    }, expense_id=expense["id"], database_path=database)
    assert updated["amount"] == 100
    assert trip_storage.list_trip_expenses(trip_id, database)[0]["split_count"] == 4
    assert trip_storage.get_trip_cost_preferences(trip_id, database)["trip_budget"] == 500
    assert trip_storage.delete_trip_expense(trip_id, expense["id"], database)
    assert trip_storage.list_trip_expenses(trip_id, database) == []


def test_expense_totals_group_currency_and_budget_remaining():
    result = summarize_expenses([
        {"currency": "USD", "amount": 41.25, "split_count": 2},
        {"currency": "USD", "amount": 10, "split_count": 1},
        {"currency": "CAD", "amount": 8, "split_count": 2},
    ], budget=100, currency="USD")
    assert result["totals"]["USD"] == {
        "actual": 51.25, "per_person": 30.63, "count": 2,
    }
    assert result["totals"]["CAD"]["actual"] == 8
    assert result["remaining"] == 48.75


def test_progress_state_survives_reads_and_supports_reopening(tmp_path):
    database = tmp_path / "trip.sqlite3"
    trip_id = _trip(database)
    started = trip_storage.set_trip_progress(trip_id, "start", database)
    completed = trip_storage.set_trip_progress(trip_id, "complete", database)
    assert started["started_at"]
    assert completed["started_at"] == started["started_at"]
    assert completed["completed_at"]
    reopened = trip_storage.set_trip_progress(trip_id, "reopen", database)
    assert reopened["started_at"] == started["started_at"]
    assert reopened["completed_at"] is None


