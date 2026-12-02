from datetime import date, datetime, timedelta, timezone

from modules.routing import sample_route_points
from modules.weather import FORECAST_DAYS, get_forecast_for_date


def get_route_weather(route_points, travel_date, forecast_provider=None):
    if not isinstance(travel_date, date):
        travel_date = date.fromisoformat(str(travel_date))
    today = date.today()
    if travel_date < today:
        return {
            "available": False,
            "reason": "This travel date is in the past.",
            "points": [],
            "updated_at": None,
        }
    if travel_date > today + timedelta(days=FORECAST_DAYS):
        last_forecast_date = today + timedelta(days=FORECAST_DAYS)
        return {
            "available": False,
            "reason": (
                "Forecasts are not available yet for this date. Open-Meteo "
                f"currently covers through {last_forecast_date.isoformat()}."
            ),
            "points": [],
            "updated_at": None,
        }

    forecast_provider = forecast_provider or get_forecast_for_date
    route_samples = sample_route_points(route_points)
    forecast_points = []
    for sample in route_samples:
        forecast = forecast_provider(
            sample["lat"],
            sample["lon"],
            travel_date,
        )
        forecast_points.append(
            {
                **sample,
                "forecast": forecast,
                "concerns": classify_weather_concerns(forecast),
            }
        )

    has_forecast = any(
        point["forecast"].get("available")
        for point in forecast_points
        if point["forecast"]
    )
    failed_points = [
        point for point in forecast_points
        if not point["forecast"] or not point["forecast"].get("available")
    ]
    return {
        "available": has_forecast,
        "reason": (
            None
            if has_forecast
            else "Weather forecasts could not be retrieved for the route."
        ),
        "partial": has_forecast and bool(failed_points),
        "points": forecast_points,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }


def classify_weather_concerns(forecast):
    if not forecast or not forecast.get("available"):
        return []

    concerns = []
    condition = str(forecast.get("condition", "")).lower()
    precipitation_probability = forecast.get("precipitation_probability")
    wind = forecast.get("wind")

    if condition in {"thunderstorm", "snow", "fog"}:
        concerns.append(f"{forecast.get('condition', 'Severe weather')} conditions")
    if (
        precipitation_probability is not None
        and float(precipitation_probability) >= 60
    ):
        concerns.append(
            f"High precipitation probability ({float(precipitation_probability):.0f}%)"
        )
    if wind is not None and float(wind) >= 30:
        concerns.append(f"Strong winds ({float(wind):.0f} mph)")
    return concerns


def build_travel_impact_summary(
    route_weather,
    route_alerts,
    unavailable_alert_locations=(),
    road_status=None,
):
    significant_alerts = list(route_alerts or [])
    weather_concerns = [
        {
            "location": point["label"],
            "concerns": point["concerns"],
        }
        for point in (route_weather or {}).get("points", [])
        if point.get("concerns")
    ]
    forecasts_available = bool((route_weather or {}).get("available"))
    forecast_partial = bool((route_weather or {}).get("partial"))

    if significant_alerts:
        status = "Significant weather alerts identified"
        explanation = "Official NWS alerts affect one or more sampled route locations."
    elif weather_concerns:
        status = "Weather conditions to monitor"
        explanation = "Forecast conditions along the route may affect travel."
        if forecast_partial:
            explanation += " Forecast data is incomplete at some sampled locations."
    elif unavailable_alert_locations and not forecasts_available:
        status = "Travel conditions could not be fully assessed"
        explanation = "Weather forecasts and some official alert checks are unavailable."
    elif unavailable_alert_locations:
        status = "Official alert information is incomplete"
        explanation = "Some route locations could not be checked for NWS alerts."
    elif not forecasts_available:
        status = "Forecast unavailable for this travel date"
        explanation = (route_weather or {}).get(
            "reason",
            "Forecast data is not currently available.",
        )
    elif forecast_partial:
        status = "Weather forecast coverage is incomplete"
        explanation = (
            "Forecasts are available at some, but not all, sampled route locations."
        )
    else:
        status = "No significant concerns currently identified"
        explanation = (
            "No significant NWS alerts or flagged weather conditions were found "
            "at the sampled route points."
        )

    return {
        "status": status,
        "explanation": explanation,
        "official_alerts": significant_alerts,
        "weather_concerns": weather_concerns,
        "unavailable_alert_locations": list(unavailable_alert_locations),
        "forecast_available": forecasts_available,
        "forecast_partial": forecast_partial,
        "road_status": road_status,
        "updated_at": (route_weather or {}).get("updated_at"),
    }
