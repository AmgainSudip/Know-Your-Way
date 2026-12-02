from fastapi.testclient import TestClient

from backend.main import app


def test_nearby_search_geocodes_location_and_returns_services(
    tmp_path, monkeypatch
):
    monkeypatch.setenv("KNOW_YOUR_WAY_DB_PATH", str(tmp_path / "nearby.sqlite3"))
    import backend.routers.locations as locations_router

    monkeypatch.setattr(
        locations_router,
        "resolve_location",
        lambda _location: {
            "name": "Chicago, Illinois",
            "lat": 41.8781,
            "lon": -87.6298,
            "state": "Illinois",
        },
    )
    monkeypatch.setattr(
        locations_router,
        "find_nearby_travel_stops",
        lambda lat, lon: [
            {
                "name": "Nearby Fuel",
                "category": "Gas station",
                "lat": lat,
                "lon": lon,
                "distance_km": 0.3,
            }
        ],
    )

    with TestClient(app) as client:
        response = client.post(
            "/api/locations/nearby",
            json={"name": "Chicago, Illinois"},
        )

    assert response.status_code == 200
    assert response.json()["radius_m"] == 5000
    assert response.json()["services"][0]["name"] == "Nearby Fuel"


def test_location_services_report_provider_outage(
    tmp_path, monkeypatch
):
    monkeypatch.setenv("KNOW_YOUR_WAY_DB_PATH", str(tmp_path / "outages.sqlite3"))
    import backend.routers.locations as locations_router

    monkeypatch.setattr(
        locations_router,
        "resolve_location",
        lambda _location: {
            "name": "Chicago",
            "lat": 41.8781,
            "lon": -87.6298,
        },
    )
    monkeypatch.setattr(locations_router, "find_nearby_travel_stops", lambda *_: None)

    with TestClient(app) as client:
        nearby = client.post("/api/locations/nearby", json={"name": "Chicago"})

    assert nearby.status_code == 503
    assert "Nearby map listings" in nearby.json()["detail"]


def test_fuel_price_api_endpoints_are_removed(tmp_path, monkeypatch):
    monkeypatch.setenv("KNOW_YOUR_WAY_DB_PATH", str(tmp_path / "no-fuel-prices.sqlite3"))

    with TestClient(app) as client:
        regional = client.get("/api/locations/fuel-prices")
        state = client.get(
            "/api/locations/fuel-prices/state",
            params={"state": "Illinois"},
        )

    assert regional.status_code == 404
    assert state.status_code == 404
