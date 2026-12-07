import re
from datetime import date, datetime, timedelta, timezone
from io import BytesIO

from fastapi import APIRouter, HTTPException
from fastapi.responses import Response
from reportlab.lib.pagesizes import letter
from reportlab.lib.utils import simpleSplit
from reportlab.pdfgen import canvas

from backend.services.trips import get_trip_or_404, route_for_trip
from modules import trip_storage


router = APIRouter(prefix="/api/trips", tags=["exports"])


@router.get("/{trip_id}/export/ics")
def export_trip_ics(trip_id: int):
    trip = get_trip_or_404(trip_id)
    departure = date.fromisoformat(trip["travel_date"])
    return_date = date.fromisoformat(trip["return_date"]) if trip["return_date"] else departure
    title = _ics_escape(trip["name"])
    location = _ics_escape(
        f'{trip["origin_name"]} to {trip["destination_name"] or "Saved locations"}'
    )
    stops = ", ".join(stop["name"] for stop in trip["stops"])
    description = _ics_escape(f"Intermediate stops: {stops}" if stops else "Road trip itinerary")
    now = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    content = "\r\n".join(
        [
            "BEGIN:VCALENDAR",
            "VERSION:2.0",
            "PRODID:-//Know Your Way//Travel Itinerary//EN",
            "CALSCALE:GREGORIAN",
            "BEGIN:VEVENT",
            f"UID:trip-{trip_id}@know-your-way",
            f"DTSTAMP:{now}",
            f"DTSTART;VALUE=DATE:{departure:%Y%m%d}",
            f"DTEND;VALUE=DATE:{return_date + timedelta(days=1):%Y%m%d}",
            f"SUMMARY:{title}",
            f"LOCATION:{location}",
            f"DESCRIPTION:{description}",
            "END:VEVENT",
            "END:VCALENDAR",
            "",
        ]
    )
    return Response(
        content=content.encode("utf-8"),
        media_type="text/calendar; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="trip-{trip_id}.ics"'
        },
    )


@router.get("/{trip_id}/export/pdf")
def export_trip_pdf(trip_id: int):
    trip = get_trip_or_404(trip_id)
    route = None
    try:
        route = route_for_trip(trip)
    except HTTPException as error:
        if error.status_code not in {422, 502}:
            raise

    buffer = BytesIO()
    document = canvas.Canvas(buffer, pagesize=letter)
    page_width, page_height = letter
    x = 54
    y = page_height - 58
    lines = [
        ("Know Your Way · Trip Itinerary", 18),
        (trip["name"], 15),
        (f'From: {trip["origin_name"]}', 11),
        (
            f'To: {trip["destination_name"] or "Not specified"}',
            11,
        ),
        (
            f'Departure: {trip["travel_date"]}'
            + (f' · Return: {trip["return_date"]}' if trip["return_date"] else ""),
            11,
        ),
    ]
    if route:
        lines.extend(
            [
                (f'Distance: {route["distance_km"]:.1f} km', 11),
                (
                    "Estimated duration: "
                    + (
                        f'{route["duration_minutes"] / 60:.1f} hours'
                        if route["duration_minutes"] is not None
                        else "Unavailable"
                    ),
                    11,
                ),
            ]
        )
    lines.append(("Intermediate stops", 12))
    lines.extend(
        (f'{index}. {stop["name"]}', 11)
        for index, stop in enumerate(trip["stops"], start=1)
    )
    if not trip["stops"]:
        lines.append(("None", 11))
    scheduled = trip_storage.list_itinerary_stops(trip_id)
    lines.append(("Daily schedule", 12))
    lines.extend(
        (f'{stop["stop_date"]} {stop["arrival_time"]} · {stop["category"].title()}: {stop["title"]} ({stop["duration_minutes"]} min)', 10)
        for stop in scheduled
    )
    if not scheduled:
        lines.append(("No scheduled stops", 10))
    preferences = trip_storage.get_trip_cost_preferences(trip_id)
    expenses = trip_storage.list_trip_expenses(trip_id)
    totals = {}
    for expense in expenses:
        totals[expense["currency"]] = totals.get(expense["currency"], 0) + expense["amount"]
    lines.append(("Trip expenses", 12))
    lines.extend((f'{currency}: {amount:.2f} actual', 10) for currency, amount in sorted(totals.items()))
    if not totals:
        lines.append(("No expenses recorded", 10))
    if preferences.get("trip_budget") is not None:
        lines.append((f'Estimated budget: {preferences["currency"]} {preferences["trip_budget"]:.2f}', 10))
    lines.append(
        (
            "Forecasts and route estimates may be incomplete and are not "
            "guarantees of road safety.",
            9,
        )
    )

    for text, font_size in lines:
        wrapped = simpleSplit(_pdf_safe(text), "Helvetica", font_size, page_width - 2 * x)
        for line in wrapped:
            if y < 58:
                document.showPage()
                y = page_height - 58
            document.setFont("Helvetica", font_size)
            document.drawString(x, y, line)
            y -= font_size + 9
    document.save()
    filename = _filename(trip["name"])
    return Response(
        content=buffer.getvalue(),
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}.pdf"'
        },
    )


def _ics_escape(value):
    return (
        str(value or "")
        .replace("\\", "\\\\")
        .replace("\r\n", "\\n")
        .replace("\n", "\\n")
        .replace(",", "\\,")
        .replace(";", "\\;")
    )


def _pdf_safe(value):
    return str(value).encode("cp1252", "replace").decode("cp1252")


def _filename(value):
    normalized = re.sub(r"[^a-zA-Z0-9-]+", "-", str(value).strip()).strip("-")
    return normalized[:60] or "know-your-way-trip"
