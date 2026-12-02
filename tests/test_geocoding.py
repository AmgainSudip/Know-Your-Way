from modules import geocoding


def test_location_search_includes_state_only_for_u_s_results(monkeypatch):
    class MockResponse:
        def raise_for_status(self):
            pass

        def json(self):
            return [
                {
                    "display_name": "Chicago, Illinois, United States",
                    "lat": "41.8781",
                    "lon": "-87.6298",
                    "address": {"state": "Illinois", "country_code": "us"},
                },
                {
                    "display_name": "Toronto, Ontario, Canada",
                    "lat": "43.6532",
                    "lon": "-79.3832",
                    "address": {"state": "Ontario", "country_code": "ca"},
                },
            ]

    def fake_get(_url, **kwargs):
        assert kwargs["params"]["addressdetails"] == 1
        assert "countrycodes" not in kwargs["params"]
        return MockResponse()

    monkeypatch.setattr(geocoding.requests, "get", fake_get)

    results = geocoding.search_locations("Chicago")

    assert results[0]["state"] == "Illinois"
    assert results[1]["state"] is None


def test_location_search_restricts_us_state_queries_to_the_us(monkeypatch):
    class MockResponse:
        def raise_for_status(self):
            pass

        def json(self):
            return [
                {
                    "display_name": "28144, South Korea",
                    "lat": "36.6424",
                    "lon": "127.4890",
                    "address": {"country_code": "kr"},
                },
                {
                    "display_name": "Salisbury, North Carolina, United States",
                    "lat": "35.6709",
                    "lon": "-80.4742",
                    "address": {
                        "state": "North Carolina",
                        "country_code": "us",
                    },
                },
            ]

    def fake_get(_url, **kwargs):
        assert kwargs["params"]["q"] == "28144 Salsibury, NC"
        assert kwargs["params"]["countrycodes"] == "us"
        return MockResponse()

    monkeypatch.setattr(geocoding.requests, "get", fake_get)

    results = geocoding.search_locations("28144 Salsibury, NC", limit=5)

    assert len(results) == 1
    assert results[0]["name"] == "Salisbury, North Carolina, United States"
    assert results[0]["lat"] == 35.6709
    assert results[0]["lon"] == -80.4742


def test_standalone_five_digit_postal_code_prefers_us_results(monkeypatch):
    class MockResponse:
        def raise_for_status(self):
            pass

        def json(self):
            return [
                {
                    "display_name": "28144, Cheongju, South Korea",
                    "lat": "36.7227",
                    "lon": "127.5306",
                    "address": {"country_code": "kr"},
                },
                {
                    "display_name": "Salisbury, North Carolina, United States",
                    "lat": "35.6709",
                    "lon": "-80.4742",
                    "address": {
                        "state": "North Carolina",
                        "country_code": "us",
                    },
                },
            ]

    def fake_get(_url, **kwargs):
        assert kwargs["params"]["q"] == "28144"
        assert kwargs["params"]["countrycodes"] == "us"
        return MockResponse()

    monkeypatch.setattr(geocoding.requests, "get", fake_get)

    results = geocoding.search_locations("28144", limit=5)

    assert len(results) == 1
    assert results[0]["name"] == "Salisbury, North Carolina, United States"
    assert results[0]["lat"] == 35.6709
    assert results[0]["lon"] == -80.4742
