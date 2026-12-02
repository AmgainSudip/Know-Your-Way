from datetime import date, timedelta

from modules.routing import sample_route_points
from modules.trip_analysis import (
    build_travel_impact_summary,
    classify_weather_concerns,
    get_route_weather,
)


def forecast(condition="Clear", precipitation_probability=10, wind=5):
    return {
        "available": True,
        "temperature_max": 70,
        "temperature_min": 50,
        "precipitation_probability": precipitation_probability,
        "rain": 0.1,
        "wind": wind,
        "condition": condition,
    }


def test_route_weather_fetches_multiple_locations_in_route_order():
    requested = []

    def provider(lat, lon, travel_date):
        requested.append((lat, lon, travel_date))
        return forecast()

    result = get_route_weather(
        [(35.0, -80.0), (37.0, -78.0), (39.0, -76.0)],
        date.today(),
        forecast_provider=provider,
    )

    assert result["available"]
    assert len(result["points"]) == len(requested)
    assert len(result["points"]) > 2
    assert [point["label"] for point in result["points"]][0] == "Start"
    assert [point["label"] for point in result["points"]][-1] == "Destination"
    assert all(item[2] == date.today() for item in requested)


def test_route_weather_does_not_request_out_of_window_forecasts():
    def provider(*args):
        raise AssertionError("Forecast provider should not be called")

    result = get_route_weather(
        [(35.0, -80.0), (36.0, -79.0)],
        date.today() + timedelta(days=30),
        forecast_provider=provider,
    )

    assert not result["available"]
    assert "not available yet" in result["reason"]
    assert not result["points"]


def test_sample_route_points_follow_distance_along_the_route():
    samples = sample_route_points(
        [(35.0, -80.0), (35.0, -79.0), (36.0, -79.0)]
    )

    assert samples[0]["label"] == "Start"
    assert samples[-1]["label"] == "Destination"
    assert samples[0]["distance_km"] == 0
    assert samples[-1]["distance_km"] > samples[0]["distance_km"]
    assert all(
        first["distance_km"] < second["distance_km"]
        for first, second in zip(samples, samples[1:])
    )


def test_weather_concerns_are_explained_without_a_safety_score():
    concerns = classify_weather_concerns(
        forecast("Thunderstorm", precipitation_probability=80, wind=35)
    )

    assert "Thunderstorm conditions" in concerns
    assert "High precipitation probability (80%)" in concerns
    assert "Strong winds (35 mph)" in concerns


def test_impact_summary_separates_official_alerts_from_forecast_concerns():
    summary = build_travel_impact_summary(
        {
            "available": True,
            "updated_at": "2026-11-30T12:00:00+00:00",
            "points": [
                {
                    "label": "50% along route",
                    "concerns": ["Strong winds (35 mph)"],
                }
            ],
        },
        [{"location": "50% along route", "title": "Flood Warning"}],
    )

    assert summary["status"] == "Significant weather alerts identified"
    assert summary["official_alerts"][0]["title"] == "Flood Warning"
    assert summary["weather_concerns"][0]["concerns"] == [
        "Strong winds (35 mph)"
    ]


def test_partial_forecast_coverage_is_not_reported_as_no_concerns():
    summary = build_travel_impact_summary(
        {
            "available": True,
            "partial": True,
            "points": [],
        },
        [],
    )

    assert summary["status"] == "Weather forecast coverage is incomplete"
    assert "some, but not all" in summary["explanation"]
