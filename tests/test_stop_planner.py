from datetime import time

import pytest
from fastapi.testclient import TestClient

from backend.main import app
from modules import stop_planner


ORIGIN = (35.67, -80.47)
DESTINATION = (35.60, -82.55)


def _place(name, lat):
    return {
        "name": name,
        "lat": lat,
        "lon": -81,
        "address": "",
        "osm_url": "",
    }


def test_lunch_candidates_use_road_times(monkeypatch):
    stops = [
        _place("Late arrival", 1),
        _place("Long detour", 2),
        _place("Best", 3),
        _place("Too early", 4),
    ]

    def route(coordinates, geometry=False):
        if geometry:
            return [154], [ORIGIN, DESTINATION]
        via = {
            1: [65, 130],
            2: [65, 109],
            3: [65, 97],
            4: [25, 130],
        }
        legs = via[coordinates[1][0]]
        return legs, []

    monkeypatch.setattr(stop_planner, "_route", route)
    monkeypatch.setattr(
        stop_planner,
        "find_lunch_stops",
        lambda centers: stops,
    )

    result = stop_planner.suggest_lunch_stops(
        ORIGIN,
        DESTINATION,
        time(11),
        time(12),
        30,
        time(14, 30),
    )

    assert [
        stop["location"]["name"]
        for stop in result["suggestions"]
    ] == ["Best", "Long detour"]


def test_provider_unavailability_is_distinct_from_no_matches(monkeypatch):
    monkeypatch.setattr(
        stop_planner,
        "_route",
        lambda *args, **kwargs: ([154], [ORIGIN, DESTINATION]),
    )
    monkeypatch.setattr(
        stop_planner,
        "find_lunch_stops",
        lambda centers: [],
    )
    args = (ORIGIN, DESTINATION, time(11), time(12), 30)
    assert stop_planner.suggest_lunch_stops(*args)["reason"] == "no_match"

    monkeypatch.setattr(
        stop_planner,
        "find_lunch_stops",
        lambda centers: None,
    )
    with pytest.raises(stop_planner.StopSearchUnavailable):
        stop_planner.suggest_lunch_stops(*args)


def test_api_rejects_lunch_before_departure(monkeypatch, tmp_path):
    monkeypatch.setenv(
        "KNOW_YOUR_WAY_DB_PATH",
        str(tmp_path / "lunch.sqlite3"),
    )
    with TestClient(app) as client:
        created = client.post("/api/trips", json={
            "origin": {"name": "Salisbury", "lat": ORIGIN[0], "lon": ORIGIN[1]},
            "destination": {"name": "Asheville", "lat": DESTINATION[0], "lon": DESTINATION[1]},
            "departure_date": "2026-12-08",
        })
        trip_id = created.json()["id"]
        response = client.post(
            f"/api/trips/{trip_id}/stop-suggestions",
            json={
                "leave_at": "11:00",
                "lunch_at": "10:00",
                "stop_minutes": 30,
            },
        )
        assert response.status_code == 422
