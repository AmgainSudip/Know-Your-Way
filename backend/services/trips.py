from datetime import date
from functools import lru_cache

from fastapi import HTTPException

from modules import trip_storage
from modules.geocoding import search_locations
from modules.routing import build_route_through_stops
from backend.schemas.trips import LocationInput


def resolve_location(location: LocationInput):
    if location.lat is not None and location.lon is not None:
        return {
            "name": location.name,
            "lat": location.lat,
            "lon": location.lon,
            "state": location.state,
        }
    matches = search_locations(location.name, limit=1)
    if matches is None:
        raise HTTPException(
            status_code=503,
            detail="Location search is temporarily unavailable.",
        )
    if not matches:
        raise HTTPException(
            status_code=422,
            detail=f"No location matched '{location.name}'.",
        )
    return matches[0]


def get_trip_or_404(trip_id):
    trip = trip_storage.get_trip(trip_id)
    if trip is None:
        raise HTTPException(status_code=404, detail="Trip not found.")
    return trip


def route_for_trip(trip):
    if not trip["destination_name"]:
        raise HTTPException(
            status_code=422,
            detail="A destination is required to calculate this route.",
        )
    origin = {
        "name": trip["origin_name"],
        "lat": trip["origin_lat"],
        "lon": trip["origin_lon"],
    }
    destination = {
        "name": trip["destination_name"],
        "lat": trip["destination_lat"],
        "lon": trip["destination_lon"],
    }
    route = _cached_route(
        (
            origin["name"],
            float(origin["lat"]),
            float(origin["lon"]),
        ),
        tuple(
            (stop["name"], float(stop["lat"]), float(stop["lon"]))
            for stop in trip["stops"]
        ),
        (
            destination["name"],
            float(destination["lat"]),
            float(destination["lon"]),
        ),
    )
    if route is None:
        raise HTTPException(
            status_code=502,
            detail="The routing services could not find a road route.",
        )
    return route


@lru_cache(maxsize=256)
def _cached_route(origin, stops, destination):
    return build_route_through_stops(
        {"name": origin[0], "lat": origin[1], "lon": origin[2]},
        [
            {"name": stop[0], "lat": stop[1], "lon": stop[2]}
            for stop in stops
        ],
        {"name": destination[0], "lat": destination[1], "lon": destination[2]},
    )


def serialize_trip(trip):
    if trip is None:
        return None
    status_date = date.fromisoformat(trip["return_date"] or trip["travel_date"])
    return {
        "id": trip["id"],
        "name": trip["name"],
        "origin": {
            "name": trip["origin_name"],
            "lat": trip["origin_lat"],
            "lon": trip["origin_lon"],
        },
        "destination": (
            {
                "name": trip["destination_name"],
                "lat": trip["destination_lat"],
                "lon": trip["destination_lon"],
            }
            if trip["destination_name"]
            else None
        ),
        "departure_date": trip["travel_date"],
        "return_date": trip["return_date"],
        "note": trip.get("note", ""),
        "status": "upcoming" if status_date >= date.today() else "completed",
        "stops": [
            {
                "id": stop["id"],
                "position": stop["position"],
                "name": stop["name"],
                "lat": stop["lat"],
                "lon": stop["lon"],
            }
            for stop in trip["stops"]
        ],
        "updated_at": trip["updated_at"],
    }


def resolve_trip_locations(payload):
    return (
        resolve_location(payload.origin),
        resolve_location(payload.destination),
        [resolve_location(stop) for stop in payload.stops],
    )


def summarize_expenses(expenses, budget=None, currency="USD"):
    from decimal import Decimal, ROUND_HALF_UP

    cents = Decimal("0.01")
    totals = {}
    for expense in expenses:
        code = str(expense["currency"]).upper()
        item = totals.setdefault(code, {"actual": Decimal(0), "per_person": Decimal(0), "count": 0})
        amount = Decimal(str(expense["amount"]))
        item["actual"] += amount
        item["per_person"] += amount / int(expense["split_count"])
        item["count"] += 1
    totals = {
        code: {
            "actual": float(item["actual"].quantize(cents, rounding=ROUND_HALF_UP)),
            "per_person": float(item["per_person"].quantize(cents, rounding=ROUND_HALF_UP)),
            "count": item["count"],
        }
        for code, item in totals.items()
    }
    code = str(currency or "USD").upper()
    actual = Decimal(str(totals.get(code, {}).get("actual", 0.0)))
    remaining = (
        float((Decimal(str(budget)) - actual).quantize(cents, rounding=ROUND_HALF_UP))
        if budget is not None
        else None
    )
    return {
        "totals": totals,
        "budget": budget,
        "currency": code,
        "remaining": remaining,
    }
