from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException

from modules.routing import (
    build_route_alternatives,
    build_route_through_stops,
    sample_route_points,
)
from modules.travel_stops import find_route_travel_services
from backend.schemas.trips import RouteRequest
from backend.services.trips import (
    get_trip_or_404,
    resolve_location,
    route_for_trip,
)


router = APIRouter(tags=["routes"])


@router.post("/api/routes/calculate")
def calculate_route(payload: RouteRequest):
    origin = resolve_location(payload.origin)
    destination = resolve_location(payload.destination)
    stops = [resolve_location(stop) for stop in payload.stops]
    route = build_route_through_stops(origin, stops, destination)
    if route is None:
        raise HTTPException(
            status_code=502,
            detail="The routing services could not find a road route.",
        )
    return route


@router.post("/api/routes/alternatives")
def calculate_alternatives(payload: RouteRequest):
    if payload.stops:
        raise HTTPException(
            status_code=422,
            detail="Alternative routes are currently available for direct trips only.",
        )
    origin = resolve_location(payload.origin)
    destination = resolve_location(payload.destination)
    alternatives = build_route_alternatives(origin, destination)
    if alternatives is None:
        raise HTTPException(
            status_code=502,
            detail="The routing service could not provide alternatives.",
        )
    return {"alternatives": alternatives}


@router.get("/api/trips/{trip_id}/route")
def saved_trip_route(trip_id: int):
    route = route_for_trip(get_trip_or_404(trip_id))
    return {**route, "samples": sample_route_points(route["points"])}


@router.get("/api/trips/{trip_id}/route/alternatives")
def saved_trip_alternatives(trip_id: int):
    trip = get_trip_or_404(trip_id)
    if trip["stops"]:
        raise HTTPException(
            status_code=422,
            detail="Alternative routes are currently available for direct trips only.",
        )
    alternatives = build_route_alternatives(
        {
            "name": trip["origin_name"],
            "lat": trip["origin_lat"],
            "lon": trip["origin_lon"],
        },
        {
            "name": trip["destination_name"],
            "lat": trip["destination_lat"],
            "lon": trip["destination_lon"],
        },
    )
    if alternatives is None:
        raise HTTPException(
            status_code=502,
            detail="The routing service could not provide alternatives.",
        )
    return {"alternatives": alternatives}


@router.get("/api/trips/{trip_id}/services")
def saved_trip_services(trip_id: int):
    trip = get_trip_or_404(trip_id)
    route = route_for_trip(trip)
    services = find_route_travel_services(route["points"])
    if services is None:
        raise HTTPException(
            status_code=503,
            detail="Route services are temporarily unavailable.",
        )
    return {
        "services": services,
        "radius_m": 15000,
        "source": "OpenStreetMap",
        "checked_at": datetime.now(timezone.utc).isoformat(),
    }
