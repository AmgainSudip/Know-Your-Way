"""Find a meal stop without silently changing the saved trip."""
from concurrent.futures import ThreadPoolExecutor
from datetime import time
from math import isfinite

import requests

from modules.routing import sample_route_points
from modules.travel_stops import find_lunch_stops


class StopSearchUnavailable(Exception):
    """A provider failed, so no reliable comparison is available."""


def _minutes(clock):
    return clock.hour * 60 + clock.minute + clock.second / 60


def _clock(minutes):
    whole_minutes = round(minutes)
    return f"{whole_minutes // 60:02d}:{whole_minutes % 60:02d}"


def _route(coordinates, geometry=False):
    points = ";".join(f"{lon},{lat}" for lat, lon in coordinates)
    try:
        response = requests.get(
            f"https://router.project-osrm.org/route/v1/driving/{points}",
            params={
                "overview": "full" if geometry else "false",
                "geometries": "geojson",
            },
            headers={"User-Agent": "Know-Your-Way/1.0 (meal stop planner)"},
            timeout=(2, 5),
        )
        payload = response.json()
        if payload.get("code") == "NoRoute":
            return None
        response.raise_for_status()
        route = payload["routes"][0]
        legs = [float(leg["duration"]) / 60 for leg in route["legs"]]
        if len(legs) != len(coordinates) - 1 or any(
            not isfinite(value) or value < 0 for value in legs
        ):
            raise ValueError("Invalid road travel time")
        shape = [
            (lat, lon)
            for lon, lat in route["geometry"]["coordinates"]
        ] if geometry else []
        if geometry and not shape:
            raise ValueError("Missing route geometry")
        return legs, shape
    except (
        requests.RequestException,
        AttributeError,
        IndexError,
        KeyError,
        TypeError,
        ValueError,
    ) as error:
        raise StopSearchUnavailable(
            "Routing estimates are temporarily unavailable."
        ) from error


def _suggestion(stop, legs, direct, leave, lunch, stay, deadline):
    at_stop = leave + legs[0]
    arrival = leave + sum(legs) + stay
    if abs(at_stop - lunch) > 30 or round(arrival) >= 24 * 60:
        return None
    if deadline is not None and arrival > deadline:
        return None
    extra_driving = sum(legs) - direct
    return {
        "location": {key: stop[key] for key in ("name", "lat", "lon")},
        "address": stop["address"],
        "osm_url": stop["osm_url"],
        "stop_eta": _clock(at_stop),
        "destination_eta": _clock(arrival),
        "extra_driving_minutes": round(extra_driving),
        "stop_minutes": stay,
        "deadline_buffer_minutes": (
            round(deadline - arrival) if deadline is not None else None
        ),
    }, (extra_driving, abs(at_stop - lunch), stop["name"].casefold())


def suggest_lunch_stops(
    origin,
    destination,
    leave_at: time,
    lunch_at: time,
    stay,
    arrive_by=None,
):
    leave = _minutes(leave_at)
    lunch = _minutes(lunch_at)
    deadline = _minutes(arrive_by) if arrive_by is not None else None
    baseline = _route([origin, destination], geometry=True)
    if baseline is None:
        return {"suggestions": [], "reason": "no_route", "partial": False}
    (direct,), shape = baseline

    samples = sample_route_points(
        shape,
        max_points=48,
        spacing_km=12,
    )
    ranked_samples = sorted(
        samples,
        key=lambda point: abs(leave + point["fraction"] * direct - lunch),
    )
    centers = [
        (point["lat"], point["lon"])
        for point in ranked_samples[:7]
    ]
    stops = find_lunch_stops(centers)
    if stops is None:
        raise StopSearchUnavailable(
            "Restaurant listings are temporarily unavailable."
        )

    results = []
    failures = 0

    def route_to_stop(stop):
        return _route(
            [origin, (stop["lat"], stop["lon"]), destination]
        )

    with ThreadPoolExecutor(max_workers=2) as executor:
        pending = [
            (stop, executor.submit(route_to_stop, stop))
            for stop in stops[:6]
        ]
        for stop, future in pending:
            try:
                via = future.result()
            except StopSearchUnavailable:
                failures += 1
                continue
            if via is not None:
                result = _suggestion(
                    stop,
                    via[0],
                    direct,
                    leave,
                    lunch,
                    stay,
                    deadline,
                )
                if result is not None:
                    results.append(result)
    if stops and failures == min(len(stops), 6):
        raise StopSearchUnavailable(
            "Routing estimates for the shortlisted stops are temporarily unavailable."
        )
    results.sort(key=lambda item: item[1])
    return {
        "suggestions": [item[0] for item in results[:3]],
        "reason": None if results else "no_match",
        "partial": failures > 0,
    }
