import sqlite3

from fastapi import APIRouter, HTTPException, Request

from backend.templating import TEMPLATES
from backend.services.trips import get_trip_or_404


router = APIRouter()


def _render(request, template, active_page, **context):
    return TEMPLATES.TemplateResponse(
        request=request,
        name=template,
        context={"active_page": active_page, **context},
    )


@router.get("/")
def home(request: Request):
    return _render(request, "home.html", "home")


@router.get("/plan")
def plan_trip(request: Request):
    return _render(request, "plan_trip.html", "plan")


@router.get("/trips")
def my_trips(request: Request):
    return _render(request, "my_trips.html", "trips")


@router.get("/stops")
def stops_and_fuel(request: Request):
    return _render(request, "stops_fuel.html", "stops")


@router.get("/trips/{trip_id}")
def trip_details(request: Request, trip_id: int):
    try:
        trip = get_trip_or_404(trip_id)
    except sqlite3.Error as error:
        raise HTTPException(status_code=503, detail="Trip storage is unavailable.") from error
    return _render(
        request,
        "trip_details.html",
        "trips",
        trip_id=trip_id,
        trip_name=trip["name"],
        map_required=True,
    )


@router.get("/weather")
def weather(request: Request):
    return _render(
        request,
        "weather.html",
        "weather",
        map_required=True,
    )


@router.get("/alerts")
def alerts(request: Request):
    return _render(request, "alerts.html", "alerts")


@router.get("/about")
def about(request: Request):
    return _render(request, "about.html", "about")


@router.get("/radio")
def road_trip_radio(request: Request):
    return _render(request, "radio.html", "radio")

