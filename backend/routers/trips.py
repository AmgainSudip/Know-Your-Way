import sqlite3

from fastapi import APIRouter, HTTPException, Query, Response, status

from modules import trip_storage
from modules.travel_stops import find_nearby_travel_stops
from backend.schemas.trips import (
    LocationInput,
    TripCostPreferences,
    TripCreate,
    TripUpdate,
    ItineraryStopInput,
    ItineraryOrder,
    ExpenseInput,
    ProgressAction,
)
from backend.services.trips import (
    get_trip_or_404,
    resolve_location,
    resolve_trip_locations,
    serialize_trip,
    summarize_expenses,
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


@router.get("/{trip_id}/itinerary")
def get_itinerary(trip_id: int):
    get_trip_or_404(trip_id)
    return {"stops": trip_storage.list_itinerary_stops(trip_id)}


@router.post("/{trip_id}/itinerary", status_code=status.HTTP_201_CREATED)
def create_itinerary_stop(trip_id: int, stop: ItineraryStopInput):
    trip = get_trip_or_404(trip_id)
    if not trip["travel_date"] <= stop.stop_date.isoformat() <= (trip["return_date"] or trip["travel_date"]):
        raise HTTPException(status_code=422, detail="Scheduled stop date must fall within the trip dates.")
    try:
        stop_id = trip_storage.add_itinerary_stop(trip_id, stop.model_dump(mode="json"))
        return next(item for item in trip_storage.list_itinerary_stops(trip_id) if item["id"] == stop_id)
    except (ValueError, sqlite3.Error, OSError) as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.put("/{trip_id}/itinerary/order")
def reorder_itinerary(trip_id: int, order: ItineraryOrder):
    get_trip_or_404(trip_id)
    try:
        return {"stops": trip_storage.reorder_itinerary_stops(trip_id, order.stop_ids)}
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.put("/{trip_id}/itinerary/{stop_id}")
def edit_itinerary_stop(trip_id: int, stop_id: int, stop: ItineraryStopInput):
    trip = get_trip_or_404(trip_id)
    if not trip["travel_date"] <= stop.stop_date.isoformat() <= (trip["return_date"] or trip["travel_date"]):
        raise HTTPException(status_code=422, detail="Scheduled stop date must fall within the trip dates.")
    if not trip_storage.update_itinerary_stop(trip_id, stop_id, stop.model_dump(mode="json")):
        raise HTTPException(status_code=404, detail="Trip or itinerary stop not found.")
    return next(item for item in trip_storage.list_itinerary_stops(trip_id) if item["id"] == stop_id)


@router.delete("/{trip_id}/itinerary/{stop_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_itinerary_stop(trip_id: int, stop_id: int):
    get_trip_or_404(trip_id)
    if not trip_storage.delete_itinerary_stop(trip_id, stop_id):
        raise HTTPException(status_code=404, detail="Trip or itinerary stop not found.")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{trip_id}/expenses")
def get_expenses(trip_id: int):
    get_trip_or_404(trip_id)
    expenses = trip_storage.list_trip_expenses(trip_id)
    budget = trip_storage.get_trip_cost_preferences(trip_id)
    currency = budget.get("currency", "USD")
    trip_budget = budget.get("trip_budget")
    return {"expenses": expenses, **summarize_expenses(expenses, trip_budget, currency)}


@router.post("/{trip_id}/expenses", status_code=status.HTTP_201_CREATED)
def create_expense(trip_id: int, expense: ExpenseInput):
    get_trip_or_404(trip_id)
    try:
        return trip_storage.save_trip_expense(trip_id, expense.model_dump(mode="json"))
    except (ValueError, sqlite3.Error, OSError) as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.put("/{trip_id}/expenses/{expense_id}")
def edit_expense(trip_id: int, expense_id: int, expense: ExpenseInput):
    get_trip_or_404(trip_id)
    result = trip_storage.save_trip_expense(trip_id, expense.model_dump(mode="json"), expense_id=expense_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Trip or expense not found.")
    return result


@router.delete("/{trip_id}/expenses/{expense_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_expense(trip_id: int, expense_id: int):
    get_trip_or_404(trip_id)
    if not trip_storage.delete_trip_expense(trip_id, expense_id):
        raise HTTPException(status_code=404, detail="Trip or expense not found.")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{trip_id}/progress")
def get_trip_progress(trip_id: int):
    trip = get_trip_or_404(trip_id)
    progress = trip_storage.get_trip_progress(trip_id)
    expenses = trip_storage.list_trip_expenses(trip_id)
    progress["status"] = "completed" if progress["completed_at"] else ("in_progress" if progress["started_at"] else "planned")
    progress["expense_count"] = len(expenses)
    progress["expense_totals"] = {}
    for expense in expenses:
        progress["expense_totals"][expense["currency"]] = round(progress["expense_totals"].get(expense["currency"], 0) + expense["amount"], 2)
    return progress


@router.put("/{trip_id}/progress")
def update_trip_progress(trip_id: int, payload: ProgressAction):
    get_trip_or_404(trip_id)
    return trip_storage.set_trip_progress(trip_id, payload.action)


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


