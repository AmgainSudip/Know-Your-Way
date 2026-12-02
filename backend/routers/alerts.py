from datetime import date, datetime, timezone
import os

from fastapi import APIRouter, HTTPException

from modules import trip_storage
from modules.alerts import get_nws_alerts, is_significant_alert
from modules.road_closures import (
    describe_route_event,
    events_near_route,
    get_drivenc_events,
)
from modules.routing import sample_route_points
from modules.trip_analysis import build_travel_impact_summary, get_route_weather
from backend.services.trips import get_trip_or_404, route_for_trip


router = APIRouter(prefix="/api", tags=["alerts"])


@router.get("/alerts")
def saved_trip_alerts():
    trips = trip_storage.list_trips()
    upcoming = [
        item
        for item in trips
        if date.fromisoformat(item["return_date"] or item["travel_date"])
        >= date.today()
    ]
    return {
        "trips": [
            {"trip": _trip_title(item), **_alerts_for_trip(item["id"])}
            for item in upcoming
        ],
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/trips/{trip_id}/alerts")
def saved_trip_alerts_by_id(trip_id: int):
    get_trip_or_404(trip_id)
    return _alerts_for_trip(trip_id)


@router.get("/trips/{trip_id}/impact")
def trip_impact(trip_id: int):
    trip = get_trip_or_404(trip_id)
    route = route_for_trip(trip)
    route_weather = get_route_weather(route["points"], date.fromisoformat(trip["travel_date"]))
    alert_data = _alerts_for_trip(trip_id, route)
    significant_alerts = [
        item
        for item in alert_data["alerts"]
        if is_significant_alert(item)
    ]
    api_key = os.getenv("DRIVENC_API_KEY", "").strip()
    road_events = get_drivenc_events(api_key) if api_key else None
    route_events = (
        events_near_route(road_events, route["points"])
        if road_events is not None
        else None
    )
    road_status = (
        "Live road events are unavailable: the North Carolina DriveNC feed requires DRIVENC_API_KEY."
        if road_events is None
        else (
            f"DriveNC reports {len(route_events)} current event(s) near this route. This feed covers North Carolina only; verify conditions with the relevant state DOT."
            if route_events
            else "No current DriveNC events were found near this route. This feed covers North Carolina only and does not verify other states; conditions may change."
        )
    )
    summary = build_travel_impact_summary(
        route_weather,
        significant_alerts,
        alert_data["unavailable_locations"],
        road_status,
    )
    return {
        "summary": summary,
        "alerts": alert_data["alerts"],
        "route": route,
        "route_events": (
            [describe_route_event(event) for event in route_events]
            if route_events is not None
            else None
        ),
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }


def _alerts_for_trip(trip_id, route=None):
    trip = get_trip_or_404(trip_id)
    if route is None:
        try:
            route = route_for_trip(trip)
        except HTTPException as error:
            if error.status_code not in {422, 502}:
                raise

    if route:
        points = route["points"]
        samples = sample_route_points(points)
    else:
        samples = [
            {
                "label": name,
                "lat": latitude,
                "lon": longitude,
            }
            for name, latitude, longitude in _trip_locations(trip)
        ]

    grouped = {}
    unavailable = []
    for point in samples:
        alerts = get_nws_alerts(point["lat"], point["lon"])
        if alerts is None:
            unavailable.append(point["label"])
            continue
        for alert in alerts:
            key = (
                alert.get("url"),
                alert.get("title"),
                alert.get("effective"),
            )
            item = grouped.setdefault(
                key,
                {"alert": alert, "locations": []},
            )
            item["locations"].append(point["label"])
    return {
        "alerts": [
            {
                **item["alert"],
                "locations": list(dict.fromkeys(item["locations"])),
            }
            for item in grouped.values()
        ],
        "unavailable_locations": unavailable,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }


def _trip_title(summary):
    return {
        "id": summary["id"],
        "name": summary["name"],
        "origin": summary["origin_name"],
        "destination": summary["destination_name"],
        "departure_date": summary["travel_date"],
    }


def _trip_locations(trip):
    locations = [(trip["origin_name"], trip["origin_lat"], trip["origin_lon"])]
    locations.extend(
        (stop["name"], stop["lat"], stop["lon"])
        for stop in trip["stops"]
    )
    if trip["destination_name"]:
        locations.append(
            (
                trip["destination_name"],
                trip["destination_lat"],
                trip["destination_lon"],
            )
        )
    return locations
