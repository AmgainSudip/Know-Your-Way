from datetime import date

from fastapi import APIRouter, Query

from modules.weather import (
    get_forecast_for_date,
    get_hourly_forecast_for_date,
    get_weather,
)
from modules.trip_analysis import get_route_weather
from backend.services.trips import get_trip_or_404, route_for_trip
from backend.schemas.trips import RouteWeatherRequest


router = APIRouter(prefix="/api", tags=["weather"])


@router.get("/weather")
def location_weather(
    lat: float = Query(ge=-90, le=90),
    lon: float = Query(ge=-180, le=180),
    travel_date: date | None = None,
):
    result = {"current": get_weather(lat, lon)}
    if travel_date:
        result["forecast"] = get_forecast_for_date(lat, lon, travel_date)
        result["hourly"] = get_hourly_forecast_for_date(lat, lon, travel_date)
    return result


@router.get("/trips/{trip_id}/weather")
def trip_weather(trip_id: int, travel_date: date | None = None):
    trip = get_trip_or_404(trip_id)
    route = route_for_trip(trip)
    forecast_date = travel_date or date.fromisoformat(trip["travel_date"])
    result = get_route_weather(route["points"], forecast_date)
    result["travel_date"] = forecast_date.isoformat()
    result["route"] = {
        "distance_km": route["distance_km"],
        "duration_minutes": route["duration_minutes"],
        "method": route["method"],
        "points": route["points"],
    }
    return result


@router.post("/routes/weather")
def route_weather(payload: RouteWeatherRequest):
    points = [(point.lat, point.lon) for point in payload.points]
    return get_route_weather(points, payload.travel_date)
