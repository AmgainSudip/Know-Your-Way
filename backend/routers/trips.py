import sqlite3

from fastapi import APIRouter, HTTPException, Query, Response, status

from modules import trip_storage
from modules.travel_stops import find_nearby_travel_stops
from backend.schemas.trips import (
    LocationInput,
    TripCostPreferences,
    TripCreate,
    TripUpdate,
)
from backend.services.trips import (
    get_trip_or_404,
    resolve_location,
    resolve_trip_locations,
    serialize_trip,
)


router = APIRouter(prefix="/api/trips", tags=["trips"])


@router.get("")
def list_trips():
    try:
        summaries = trip_storage.list_trips()
        return [
            serialize_trip(trip_storage.get_trip(summary["id"]))
            for summary in summaries
        ]
    except (sqlite3.Error, OSError) as error:
        raise HTTPException(
            status_code=503,
            detail="Could not read saved trips.",
        ) from error


@router.post("", status_code=status.HTTP_201_CREATED)
def create_trip(payload: TripCreate):
    origin, destination, stops = resolve_trip_locations(payload)
    try:
        trip_id = trip_storage.create_trip(
            payload.name,
            origin,
            destination,
            payload.departure_date,
            return_date=payload.return_date,
            stops=stops,
            note=payload.note,
        )
        return serialize_trip(trip_storage.get_trip(trip_id))
    except HTTPException:
        raise
    except (sqlite3.Error, OSError, ValueError, KeyError) as error:
        raise HTTPException(
            status_code=503,
            detail=f"Could not save this trip: {error}",
        ) from error


@router.get("/{trip_id}")
def get_trip(trip_id: int):
    try:
        return serialize_trip(get_trip_or_404(trip_id))
    except (sqlite3.Error, OSError) as error:
        raise HTTPException(
            status_code=503,
            detail="Could not read trip details.",
        ) from error


@router.put("/{trip_id}")
def update_trip(trip_id: int, payload: TripUpdate):
    origin, destination, stops = resolve_trip_locations(payload)
    try:
        get_trip_or_404(trip_id)
        trip_storage.update_trip(
            trip_id,
            payload.name,
            origin,
            destination,
            payload.departure_date,
            return_date=payload.return_date,
            stops=stops,
            note=payload.note,
        )
        return serialize_trip(get_trip_or_404(trip_id))
    except HTTPException:
        raise
    except (sqlite3.Error, OSError, ValueError, KeyError) as error:
        raise HTTPException(
            status_code=503,
            detail=f"Could not update this trip: {error}",
        ) from error


@router.post("/{trip_id}/duplicate", status_code=status.HTTP_201_CREATED)
def duplicate_trip(trip_id: int):
    try:
        duplicate_id = trip_storage.duplicate_trip(trip_id)
        return serialize_trip(get_trip_or_404(duplicate_id))
    except KeyError as error:
        raise HTTPException(status_code=404, detail="Trip not found.") from error
    except (sqlite3.Error, OSError) as error:
        raise HTTPException(
            status_code=503,
            detail="Could not duplicate the trip.",
        ) from error


@router.delete("/{trip_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_trip(trip_id: int):
    try:
        if not trip_storage.delete_trip(trip_id):
            raise HTTPException(status_code=404, detail="Trip not found.")
    except sqlite3.Error as error:
        raise HTTPException(
            status_code=503,
            detail="Could not delete the trip.",
        ) from error
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{trip_id}/stops", status_code=status.HTTP_201_CREATED)
def add_trip_stop(trip_id: int, location: LocationInput):
    stop = resolve_location(location)
    try:
        trip_storage.add_stop(trip_id, stop)
        return serialize_trip(get_trip_or_404(trip_id))
    except KeyError as error:
        raise HTTPException(status_code=404, detail="Trip not found.") from error
    except (sqlite3.Error, OSError, ValueError) as error:
        raise HTTPException(
            status_code=503,
            detail=f"Could not add the stop: {error}",
        ) from error


@router.delete("/{trip_id}/stops/{stop_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_trip_stop(trip_id: int, stop_id: int):
    try:
        if not trip_storage.remove_stop(trip_id, stop_id):
            raise HTTPException(status_code=404, detail="Trip or stop not found.")
    except sqlite3.Error as error:
        raise HTTPException(
            status_code=503,
            detail="Could not remove the stop.",
        ) from error
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{trip_id}/costs")
def get_trip_costs(trip_id: int):
    get_trip_or_404(trip_id)
    return trip_storage.get_trip_cost_preferences(trip_id)


@router.put("/{trip_id}/costs")
def update_trip_costs(trip_id: int, preferences: TripCostPreferences):
    try:
        get_trip_or_404(trip_id)
        return trip_storage.save_trip_cost_preferences(
            trip_id,
            preferences.model_dump(),
        )
    except KeyError as error:
        raise HTTPException(status_code=404, detail="Trip not found.") from error
    except (sqlite3.Error, OSError, ValueError) as error:
        raise HTTPException(
            status_code=503,
            detail="Could not save trip cost assumptions.",
        ) from error


@router.get("/{trip_id}/nearby-stops")
def nearby_trip_stops(
    trip_id: int,
    lat: float = Query(ge=-90, le=90),
    lon: float = Query(ge=-180, le=180),
    radius_m: int = Query(default=5000, ge=250, le=15000),
):
    get_trip_or_404(trip_id)
    stops = find_nearby_travel_stops(lat, lon, radius_m)
    if stops is None:
        raise HTTPException(
            status_code=503,
            detail="Nearby map data is temporarily unavailable.",
        )
    return {"stops": stops}


