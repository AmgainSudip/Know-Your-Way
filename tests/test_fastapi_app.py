from datetime import date

from fastapi import HTTPException
from fastapi.testclient import TestClient

from backend.main import app


def test_fastapi_pages_and_trip_crud_use_configured_database(tmp_path, monkeypatch):
    monkeypatch.setenv("KNOW_YOUR_WAY_DB_PATH", str(tmp_path / "web.sqlite3"))
    with TestClient(app) as client:
        for path in (
            "/",
            "/plan",
            "/trips",
            "/stops",
            "/weather",
            "/alerts",
            "/about",
            "/radio",
        ):
            response = client.get(path)
            assert response.status_code == 200
            assert "Know Your Way" in response.text
        assert client.get("/settings").status_code == 404
        weather_page = client.get("/weather").text.lower()
        assert "<canvas" not in weather_page
        assert "chart.js" not in weather_page
        homepage = client.get("/").text
        assert 'class="hero"' not in homepage
        assert 'href="/radio"' in homepage
        assert 'id="global-radio-player"' in homepage
        assert 'id="global-radio-audio"' in homepage
        assert 'id="global-radio-close"' in homepage
        assert 'href="/stops"' in homepage
        primary_navigation = (
            homepage.split('id="primary-navigation"', 1)[1].split("</nav>", 1)[0]
        )
        assert "Stops &amp; fuel" in primary_navigation
        assert 'href="/alerts"' not in primary_navigation
        assert 'href="/alerts"' in homepage
        stops_page = client.get("/stops").text
        assert 'aria-current="page">Stops &amp; fuel</a>' in stops_page
        assert 'id="nearby-search-form"' in stops_page
        assert "email" not in client.get("/plan").text.lower()
        assert 'id="trip-note"' in client.get("/plan").text

        created = client.post(
            "/api/trips",
            json={
                "name": "Weekend visit",
                "origin": {"name": "Salisbury", "lat": 35.67, "lon": -80.47},
                "destination": {
                    "name": "Washington, DC",
                    "lat": 38.90,
                    "lon": -77.04,
                },
                "departure_date": date(2026, 12, 8).isoformat(),
                "return_date": date(2026, 12, 10).isoformat(),
                "note": "Bring printed tickets.",
            },
        )
        assert created.status_code == 201
        trip = created.json()
        assert trip["note"] == "Bring printed tickets."

        details_page = client.get(f"/trips/{trip['id']}")
        assert details_page.status_code == 200
        assert f'data-trip-id="{trip["id"]}"' in details_page.text
        assert 'data-page="trip-details"' in details_page.text
        for section in ("explore", "itinerary", "expenses", "conditions"):
            assert f'data-tab="{section}"' in details_page.text
            assert f'data-panel="{section}"' in details_page.text
        itinerary_section = details_page.text.index('data-panel="itinerary"')
        expenses_section = details_page.text.index('data-panel="expenses"')
        conditions_section = details_page.text.index('data-panel="conditions"')
        assert itinerary_section < details_page.text.index('id="itinerary-form"') < expenses_section
        assert expenses_section < details_page.text.index('id="trip-expense-form"') < conditions_section
        assert 'id="trip-cost-form"' in details_page.text
        assert 'id="trip-budget-form"' in details_page.text
        assert 'id="route-map"' in details_page.text
        assert 'id="route-directions"' in details_page.text
        assert 'id="open-directions"' not in details_page.text
        assert "leaflet" in details_page.text.lower()
        assert "<canvas" not in details_page.text.lower()
        assert 'id="nearby-search-form"' in details_page.text
        assert 'id="trip-note-panel"' in details_page.text
        assert 'class="tabs trip-dashboard-tabs"' in details_page.text
        add_stop_section = details_page.text.index('class="details-disclosure add-stop-details"')
        assert add_stop_section < details_page.text.index('id="lunch-stop-panel"')
        assert add_stop_section < details_page.text.index('id="nearby-search-form"')
        assert details_page.text.count('id="itinerary-list"') == 1
        assert details_page.text.count('id="trip-stops-list"') == 1
        assert 'id="regional-fuel-prices"' not in details_page.text
        assert 'id="state-fuel-price"' not in details_page.text
        assert "Regional gasoline averages" not in details_page.text
        assert 'id="nearby-map"' not in details_page.text
        assert 'id="road-events"' in details_page.text
        weather_page = client.get("/weather")
        assert weather_page.status_code == 200
        assert 'id="weather-map"' not in weather_page.text
        assert "leaflet" not in weather_page.text.lower()

        listed = client.get("/api/trips")
        assert listed.status_code == 200
        assert listed.json()[0]["name"] == "Weekend visit"
        assert listed.json()[0]["return_date"] == "2026-12-10"
        assert listed.json()[0]["note"] == "Bring printed tickets."

        updated = client.put(
            f"/api/trips/{trip['id']}",
            json={
                "name": "Weekend visit",
                "origin": {"name": "Salisbury", "lat": 35.67, "lon": -80.47},
                "destination": {
                    "name": "Washington, DC",
                    "lat": 38.90,
                    "lon": -77.04,
                },
                "departure_date": date(2026, 12, 8).isoformat(),
                "return_date": date(2026, 12, 10).isoformat(),
                "note": "Tickets are in the glove box.",
            },
        )
        assert updated.status_code == 200
        assert updated.json()["note"] == "Tickets are in the glove box."

        deleted = client.delete(f"/api/trips/{trip['id']}")
        assert deleted.status_code == 204
        assert client.get(f"/api/trips/{trip['id']}").status_code == 404


def test_fastapi_trip_weather_alerts_and_exports(
    tmp_path, monkeypatch
):
    monkeypatch.setenv("KNOW_YOUR_WAY_DB_PATH", str(tmp_path / "flows.sqlite3"))
    monkeypatch.delenv("DRIVENC_API_KEY", raising=False)
    route = {
        "points": [(35.67, -80.47), (38.90, -77.04)],
        "distance_km": 650.0,
        "duration_minutes": 390.0,
        "directions": ["Follow the mapped route."],
        "method": "Test route",
        "closure_status": "No closure feed configured.",
        "note": "Test-only route.",
    }

    import backend.routers.alerts as alerts_router
    import backend.routers.exports as exports_router
    import backend.routers.routes as routes_router
    import backend.routers.weather as weather_router

    def unavailable_route(_trip):
        raise HTTPException(status_code=502, detail="No route in PDF test.")

    monkeypatch.setattr(routes_router, "route_for_trip", lambda _trip: route)
    monkeypatch.setattr(weather_router, "route_for_trip", lambda _trip: route)
    monkeypatch.setattr(alerts_router, "route_for_trip", lambda _trip: route)
    monkeypatch.setattr(exports_router, "route_for_trip", unavailable_route)
    monkeypatch.setattr(
        weather_router,
        "get_route_weather",
        lambda _points, travel_date: {
            "available": True,
            "partial": False,
            "points": [],
            "travel_date": travel_date.isoformat(),
        },
    )
    monkeypatch.setattr(
        alerts_router,
        "get_nws_alerts",
        lambda _lat, _lon: [
            {
                "title": "Severe Thunderstorm Warning",
                "severity": "Severe",
                "url": "https://api.weather.gov/alerts/test",
                "effective": "2026-12-08T10:00:00Z",
                "expires": "2026-12-08T11:00:00Z",
                "area": "Test County",
                "description": "Test alert.",
                "instruction": "Follow local officials.",
                "polygon": None,
            }
        ],
    )

    with TestClient(app) as client:
        created = client.post(
            "/api/trips",
            json={
                "name": "Alert flow",
                "origin": {"name": "Salisbury", "lat": 35.67, "lon": -80.47},
                "destination": {
                    "name": "Washington, DC",
                    "lat": 38.90,
                    "lon": -77.04,
                },
                "departure_date": "2026-12-08",
            },
        )
        assert created.status_code == 201
        trip_id = created.json()["id"]

        assert client.get(f"/api/trips/{trip_id}/route").json()["distance_km"] == 650.0
        weather = client.get(f"/api/trips/{trip_id}/weather")
        assert weather.status_code == 200
        assert weather.json()["available"] is True
        alerts = client.get(f"/api/trips/{trip_id}/alerts").json()
        assert alerts["alerts"][0]["title"] == "Severe Thunderstorm Warning"
        assert alerts["alerts"][0]["locations"]

        impact = client.get(f"/api/trips/{trip_id}/impact")
        assert impact.status_code == 200
        assert impact.json()["route_events"] is None
        assert "DRIVENC_API_KEY" in impact.json()["summary"]["road_status"]

        road_event = {
            "EventType": "accident",
            "County": "Test County",
            "RoadName": "I-40",
            "Description": "Crash reported.",
        }
        monkeypatch.setenv("DRIVENC_API_KEY", "test-key")
        monkeypatch.setattr(
            alerts_router,
            "get_drivenc_events",
            lambda _key: [road_event],
        )
        monkeypatch.setattr(
            alerts_router,
            "events_near_route",
            lambda _events, _points: [road_event],
        )
        impact = client.get(f"/api/trips/{trip_id}/impact").json()
        assert impact["route_events"][0]["title"] == "Crash or accident"
        assert impact["route_events"][0]["road"] == "I-40"

        assert client.get("/api/settings/notifications").status_code == 404
        rejected_email_field = client.post(
            "/api/trips",
            json={
                "name": "Email removed",
                "origin": {"name": "Start", "lat": 35.67, "lon": -80.47},
                "destination": {"name": "End", "lat": 38.90, "lon": -77.04},
                "departure_date": "2026-12-08",
                "notification_email": "traveler@example.com",
            },
        )
        assert rejected_email_field.status_code == 422

        calendar = client.get(f"/api/trips/{trip_id}/export/ics")
        assert calendar.status_code == 200
        assert "BEGIN:VCALENDAR" in calendar.text
        pdf = client.get(f"/api/trips/{trip_id}/export/pdf")
        assert pdf.status_code == 200
        assert pdf.content.startswith(b"%PDF")


def test_trip_stops_can_be_added_removed_and_nearby_stops_returned(
    tmp_path, monkeypatch
):
    monkeypatch.setenv("KNOW_YOUR_WAY_DB_PATH", str(tmp_path / "stops.sqlite3"))
    import backend.routers.trips as trips_router

    monkeypatch.setattr(
        trips_router,
        "find_nearby_travel_stops",
        lambda lat, lon, radius_m: [
            {
                "name": "Test Fuel",
                "category": "Gas station",
                "lat": lat,
                "lon": lon,
                "distance_km": 0.0,
                "address": "",
                "opening_hours": "",
                "osm_url": "",
            }
        ],
    )

    with TestClient(app) as client:
        created = client.post(
            "/api/trips",
            json={
                "name": "Stop management",
                "origin": {"name": "Start", "lat": 35.67, "lon": -80.47},
                "destination": {"name": "End", "lat": 36.0, "lon": -80.0},
                "departure_date": "2026-12-08",
            },
        )
        assert created.status_code == 201
        trip_id = created.json()["id"]

        added = client.post(
            f"/api/trips/{trip_id}/stops",
            json={"name": "Intermediate", "lat": 35.8, "lon": -80.3},
        )
        assert added.status_code == 201
        stop = added.json()["stops"][0]
        assert stop["name"] == "Intermediate"

        nearby = client.get(
            f"/api/trips/{trip_id}/nearby-stops?lat=35.8&lon=-80.3"
        )
        assert nearby.status_code == 200
        assert nearby.json()["stops"][0]["name"] == "Test Fuel"

        removed = client.delete(f"/api/trips/{trip_id}/stops/{stop['id']}")
        assert removed.status_code == 204
        assert client.get(f"/api/trips/{trip_id}").json()["stops"] == []


def test_trip_cost_preferences_and_route_services_are_saved_and_returned(
    tmp_path, monkeypatch
):
    monkeypatch.setenv("KNOW_YOUR_WAY_DB_PATH", str(tmp_path / "costs.sqlite3"))
    import backend.routers.routes as routes_router

    route = {
        "points": [(35.67, -80.47), (38.90, -77.04)],
        "distance_km": 650.0,
        "duration_minutes": 390.0,
        "directions": [],
        "method": "Test route",
        "closure_status": "Unavailable",
        "note": "Test route",
    }
    services = [
        {
            "name": "Fuel station",
            "category": "Gas station",
            "lat": 36.0,
            "lon": -79.0,
            "distance_km": 1.0,
            "address": "",
            "opening_hours": "",
            "osm_url": "https://www.openstreetmap.org/node/1",
        }
    ]
    monkeypatch.setattr(routes_router, "route_for_trip", lambda _trip: route)
    monkeypatch.setattr(
        routes_router,
        "find_route_travel_services",
        lambda points: services if points == route["points"] else [],
    )

    with TestClient(app) as client:
        created = client.post(
            "/api/trips",
            json={
                "name": "Fuel estimate",
                "origin": {"name": "Start", "lat": 35.67, "lon": -80.47},
                "destination": {"name": "End", "lat": 38.90, "lon": -77.04},
                "departure_date": "2026-12-08",
            },
        )
        trip_id = created.json()["id"]
        defaults = client.get(f"/api/trips/{trip_id}/costs")
        assert defaults.status_code == 200
        assert defaults.json() == {
            "fuel_efficiency_mpg": None,
            "fuel_price_per_gallon": None,
            "toll_budget": None,
            "round_trip": False,
            "currency": "USD",
            "trip_budget": None,
        }

        updated = client.put(
            f"/api/trips/{trip_id}/costs",
            json={
                "fuel_efficiency_mpg": 28.5,
                "fuel_price_per_gallon": 3.49,
                "toll_budget": 14,
                "round_trip": True,
            },
        )
        assert updated.status_code == 200
        assert updated.json()["round_trip"] is True
        assert updated.json()["toll_budget"] == 14
        assert client.get(f"/api/trips/{trip_id}/services").json()["services"] == services
        assert client.post(f"/api/trips/{trip_id}/duplicate").status_code == 201
        invalid = client.put(
            f"/api/trips/{trip_id}/costs",
            json={
                "fuel_efficiency_mpg": 0,
                "fuel_price_per_gallon": 3.49,
                "toll_budget": None,
                "round_trip": False,
            },
        )
        assert invalid.status_code == 422


def test_radio_page_and_api_use_directory_results_without_network_calls(
    tmp_path, monkeypatch
):
    monkeypatch.setenv("KNOW_YOUR_WAY_DB_PATH", str(tmp_path / "radio.sqlite3"))
    import backend.routers.radio as radio_router

    searched = []
    station = {
        "stationuuid": "ec4c378f-0c2e-4d8c-a7cf-1c8b87f34b2c",
        "name": "Road Radio",
        "stream_url": "https://radio.example/stream",
        "homepage": "https://radio.example/",
        "country": "United States",
        "countrycode": "US",
        "tags": "road,classic",
        "codec": "MP3",
        "bitrate": 128,
        "lastcheckok": True,
        "lastcheckoktime": "2026-12-01T10:00:00Z",
    }
    monkeypatch.setattr(
        radio_router,
        "search_stations",
        lambda q, tag, limit: searched.append((q, tag, limit)) or [station],
    )
    monkeypatch.setattr(radio_router, "report_station_click", lambda _uuid: True)

    with TestClient(app) as client:
        page = client.get("/radio")
        assert page.status_code == 200
        assert "Road Trip Radio" in page.text
        result = client.get("/api/radio/stations?q=road&tag=classic&limit=5")
        assert result.status_code == 200
        assert result.json()["stations"] == [station]
        assert searched == [("road", "classic", 5)]
        clicked = client.post(
            f"/api/radio/stations/{station['stationuuid']}/click"
        )
        assert clicked.status_code == 204
