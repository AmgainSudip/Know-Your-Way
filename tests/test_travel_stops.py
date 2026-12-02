from modules import travel_stops


def test_nearby_stops_are_classified_and_sorted(monkeypatch):
    class MockResponse:
        def raise_for_status(self):
            pass

        def json(self):
            return {
                "elements": [
                    {
                        "type": "node",
                        "id": 2,
                        "lat": 35.01,
                        "lon": -80.0,
                        "tags": {"amenity": "fuel", "name": "Fuel Stop"},
                    },
                    {
                        "type": "way",
                        "id": 1,
                        "center": {"lat": 35.001, "lon": -80.0},
                        "tags": {"amenity": "toilets"},
                    },
                    {
                        "type": "node",
                        "id": 3,
                        "lat": 35.0,
                        "lon": -80.0,
                        "tags": {"shop": "convenience"},
                    },
                ]
            }

    monkeypatch.setattr(
        travel_stops.requests,
        "post",
        lambda *args, **kwargs: MockResponse(),
    )
    results = travel_stops.find_nearby_travel_stops(35.0, -80.0)

    assert [item["category"] for item in results] == [
        "Restroom",
        "Gas station",
    ]
    assert results[0]["name"] == "Restroom"
    assert results[0]["distance_km"] < results[1]["distance_km"]


def test_nearby_stops_fall_back_when_primary_overpass_is_unavailable(monkeypatch):
    calls = []

    class MockResponse:
        def raise_for_status(self):
            pass

        def json(self):
            return {"elements": []}

    def post(endpoint, **_kwargs):
        calls.append(endpoint)
        if len(calls) == 1:
            raise travel_stops.requests.HTTPError("Primary Overpass unavailable")
        return MockResponse()

    monkeypatch.setattr(travel_stops.requests, "post", post)

    assert travel_stops.find_nearby_travel_stops(40.7128, -74.006) == []
    assert calls == list(travel_stops.OVERPASS_URLS)


def test_route_services_cover_multiple_route_points_and_use_osm_categories(monkeypatch):
    queries = []

    class MockResponse:
        def raise_for_status(self):
            pass

        def json(self):
            return {
                "elements": [
                    {
                        "type": "node",
                        "id": 10,
                        "lat": 35.0,
                        "lon": -80.0,
                        "tags": {"amenity": "fuel", "name": "Route Fuel"},
                    },
                    {
                        "type": "node",
                        "id": 11,
                        "lat": 35.0,
                        "lon": -79.5,
                        "tags": {"amenity": "restaurant", "name": "Roadside Cafe"},
                    },
                    {
                        "type": "node",
                        "id": 12,
                        "lat": 35.0,
                        "lon": -79.0,
                        "tags": {"tourism": "hotel", "name": "Route Hotel"},
                    },
                    {
                        "type": "node",
                        "id": 13,
                        "lat": 35.0,
                        "lon": -79.0,
                        "tags": {"leisure": "park", "name": "Roadside Park"},
                    },
                ]
            }

    def post(_endpoint, data, **_kwargs):
        queries.append(data)
        return MockResponse()

    monkeypatch.setattr(travel_stops.requests, "post", post)
    results = travel_stops.find_route_travel_services(
        [(35.0, -80.0), (35.0, -79.0)]
    )

    assert {item["category"] for item in results} == {
        "Gas station",
        "Restaurant",
        "Hotel",
        "Outdoor",
    }
    assert len(queries) == 1
    assert "35.0,-80.0" in queries[0]
    assert "35.0,-79.0" in queries[0]
