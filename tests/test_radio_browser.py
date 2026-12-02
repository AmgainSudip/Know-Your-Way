from modules import radio_browser


class MockResponse:
    def __init__(self, payload):
        self.payload = payload

    def raise_for_status(self):
        pass

    def json(self):
        return self.payload


def test_radio_search_uses_server_list_and_discards_invalid_streams(monkeypatch):
    calls = []
    payload = [
        {
            "stationuuid": "ec4c378f-0c2e-4d8c-a7cf-1c8b87f34b2c",
            "name": "Road Radio",
            "url": "http://radio.example/stream",
            "url_resolved": "https://radio.example/stream",
            "homepage": "https://radio.example/",
            "country": "United States",
            "countrycode": "US",
            "lastcheckok": 1,
            "lastcheckoktime_iso8601": "2026-12-01T10:00:00Z",
            "bitrate": 128,
        },
        {
            "stationuuid": "invalid",
            "name": "Unsafe station",
            "url_resolved": "javascript:alert(1)",
        },
    ]

    monkeypatch.setattr(radio_browser, "_servers", lambda: ("radio.api.radio-browser.info",))

    def get(url, params, **kwargs):
        calls.append((url, params, kwargs))
        return MockResponse(payload)

    monkeypatch.setattr(radio_browser.requests, "get", get)
    stations = radio_browser.search_stations("road", "classic", 5)

    assert len(stations) == 1
    assert stations[0]["stream_url"] == "https://radio.example/stream"
    assert stations[0]["lastcheckok"]
    assert calls[0][1]["name"] == "road"
    assert calls[0][1]["tag"] == "classic"
    assert calls[0][1]["limit"] == 5
    assert calls[0][2]["headers"]["User-Agent"].startswith("Know-Your-Way/")


def test_radio_click_tracking_rejects_bad_uuid_before_network(monkeypatch):
    monkeypatch.setattr(
        radio_browser.requests,
        "get",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(
            AssertionError("Invalid UUID must not make a network request")
        ),
    )

    assert not radio_browser.report_station_click("not-a-uuid")


def test_radio_default_search_uses_valid_top_station_endpoint(monkeypatch):
    requested = []
    monkeypatch.setattr(radio_browser, "_servers", lambda: ("radio.api.radio-browser.info",))
    monkeypatch.setattr(
        radio_browser.requests,
        "get",
        lambda url, **_kwargs: requested.append(url) or MockResponse([]),
    )

    assert radio_browser.search_stations(limit=4) == []
    assert requested == [
        "https://radio.api.radio-browser.info/json/stations/topclick/4"
    ]
