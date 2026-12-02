from fastapi import APIRouter, HTTPException, Query

from backend.schemas.trips import LocationInput
from backend.services.trips import resolve_location
from modules.geocoding import search_locations
from modules.travel_stops import find_nearby_travel_stops


router = APIRouter(prefix="/api/locations", tags=["locations"])


@router.get("/search")
def location_search(
    q: str = Query(min_length=2, max_length=250),
    limit: int = Query(default=5, ge=1, le=10),
):
    results = search_locations(q, limit)
    if results is None:
        raise HTTPException(
            status_code=503,
            detail="Location search is temporarily unavailable.",
        )
    return results


@router.post("/nearby")
def nearby_locations(location: LocationInput):
    resolved = resolve_location(location)
    services = find_nearby_travel_stops(resolved["lat"], resolved["lon"])
    if services is None:
        raise HTTPException(
            status_code=503,
            detail="Nearby map listings are temporarily unavailable.",
        )
    return {
        "location": resolved,
        "services": services,
        "radius_m": 5000,
        "source": "OpenStreetMap",
    }
