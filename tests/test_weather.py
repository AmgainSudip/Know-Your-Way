from datetime import date, timedelta

from modules import weather


def test_past_date_is_not_presented_as_forecast():
    result = weather.get_forecast_for_date(
        35.67,
        -80.47,
        date.today() - timedelta(days=1),
    )

    assert not result["available"]
    assert "past" in result["reason"]


def test_forecast_outside_available_period_is_not_available():
    result = weather.get_forecast_for_date(
        35.67,
        -80.47,
        date.today() + timedelta(days=30),
    )

    assert not result["available"]
    assert "not available yet" in result["reason"]


def test_hourly_forecast_returns_actual_departure_time_conditions(monkeypatch):
    class MockResponse:
        def raise_for_status(self):
            pass

        def json(self):
            return {
                "hourly": {
                    "time": [
                        f"{date.today().isoformat()}T08:00",
                        f"{date.today().isoformat()}T12:00",
                    ],
                    "temperature_2m": [55, 62],
                    "precipitation_probability": [20, 70],
                    "precipitation": [0.0, 0.1],
                    "wind_speed_10m": [5, 15],
                    "weather_code": [0, 61],
                }
            }

    monkeypatch.setattr(weather.requests, "get", lambda *args, **kwargs: MockResponse())
    result = weather.get_hourly_forecast_for_date(35.0, -80.0, date.today())

    assert result["available"]
    assert result["hours"][0]["condition"] == "Clear"
    assert result["hours"][1]["precipitation_probability"] == 70
    assert result["hours"][1]["condition"] == "Rain"


def test_hourly_forecast_outside_window_is_not_fabricated():
    result = weather.get_hourly_forecast_for_date(
        35.0,
        -80.0,
        date.today() + timedelta(days=30),
    )

    assert not result["available"]
    assert "not available yet" in result["reason"]
