import requests

from modules.routing import haversine_km, sample_route_points


OVERPASS_URLS = (
    "https://overpass.openstreetmap.fr/api/interpreter",
    "https://overpass-api.de/api/interpreter",
)


def find_nearby_travel_stops(lat, lon, radius_m=5000, limit=30):
    return _find_travel_stops([(float(lat), float(lon))], radius_m, limit)


def find_route_travel_services(route_points, radius_m=15000, limit=120):
    samples = sample_route_points(
        route_points,
        max_points=64,
        spacing_km=30,
    )
    centers = [(point["lat"], point["lon"]) for point in samples]
    return _find_travel_stops(centers, radius_m, limit)


def find_lunch_stops(centers, radius_m=7000, limit=6):
    return _find_travel_stops(centers, radius_m, limit, lunch_only=True)


def _find_travel_stops(centers, radius_m, limit, *, lunch_only=False):
    if not centers:
        return []
    selections = []
    for lat, lon in centers:
        if lunch_only:
            selections.append(
                f'nwr(around:{radius_m},{lat},{lon})'
                '["amenity"~"^(restaurant|fast_food|cafe)$"]["name"];'
            )
            continue
        selections.extend(
            [
                f'nwr(around:{radius_m},{lat},{lon})["amenity"~"fuel|restaurant|fast_food|cafe|bar|pub|toilets|parking|charging_station"];',
                f'nwr(around:{radius_m},{lat},{lon})["tourism"~"hotel|motel|attraction|museum|viewpoint|camp_site"];',
                f'nwr(around:{radius_m},{lat},{lon})["leisure"~"park|nature_reserve"];',
            ]
        )
    query = f"""
    [out:json][timeout:15];
    (
      {"".join(selections)}
    );
    out center tags;
    """
    elements = None
    for endpoint in OVERPASS_URLS:
        try:
            response = requests.post(
                endpoint,
                data=query,
                timeout=(3, 18),
                headers={
                    "Accept": "application/json",
                    "User-Agent": "Know-Your-Way/1.0 (travel planning)",
                },
            )
            response.raise_for_status()
            payload = response.json()
        except (
            requests.RequestException,
            AttributeError,
            TypeError,
            ValueError,
        ):
            continue
        if isinstance(payload, dict) and isinstance(payload.get("elements"), list):
            elements = payload["elements"]
            break
    if elements is None:
        return None

    stops = []
    seen = set()
    for element in elements:
        if not isinstance(element, dict):
            continue
        tags = element.get("tags", {})
        if not isinstance(tags, dict):
            continue
        center = element.get("center", element)
        try:
            stop_lat = float(center["lat"])
            stop_lon = float(center["lon"])
        except (KeyError, TypeError, ValueError):
            continue
        amenity = str(tags.get("amenity", "")).lower()
        tourism = str(tags.get("tourism", "")).lower()
        leisure = str(tags.get("leisure", "")).lower()
        category = _category(amenity, tourism, leisure)
        if not category or (lunch_only and category not in {"Restaurant", "Cafe"}):
            continue
        identity = (
            element.get("type"),
            element.get("id"),
            round(stop_lat, 5),
            round(stop_lon, 5),
        )
        if identity in seen:
            continue
        seen.add(identity)
        stops.append(
            {
                "name": tags.get("name") or _default_name(category),
                "category": category,
                "lat": stop_lat,
                "lon": stop_lon,
                "distance_km": min(
                    haversine_km(center, (stop_lat, stop_lon))
                    for center in centers
                ),
                "address": _address(tags),
                "opening_hours": tags.get("opening_hours", ""),
                "osm_url": _osm_url(element.get("type"), element.get("id")),
            }
        )
    stops.sort(key=lambda stop: stop["distance_km"])
    return stops[:limit]


def _category(amenity, tourism, leisure=""):
    return {
        "fuel": "Gas station",
        "restaurant": "Restaurant",
        "fast_food": "Restaurant",
        "toilets": "Restroom",
        "parking": "Parking",
        "charging_station": "EV charging",
        "cafe": "Cafe",
        "bar": "Food & drink",
        "pub": "Food & drink",
    }.get(amenity) or {
        "hotel": "Hotel",
        "motel": "Hotel",
        "attraction": "Attraction",
        "museum": "Attraction",
        "viewpoint": "Attraction",
        "camp_site": "Campground",
    }.get(tourism) or {
        "park": "Outdoor",
        "nature_reserve": "Outdoor",
    }.get(leisure, "")


def _default_name(category):
    return category


def _address(tags):
    return ", ".join(
        value
        for value in (
            " ".join(
                part
                for part in (
                    tags.get("addr:housenumber"),
                    tags.get("addr:street"),
                )
                if part
            ),
            tags.get("addr:city"),
        )
        if value
    )


def _osm_url(element_type, element_id):
    if not element_type or not element_id:
        return ""
    return f"https://www.openstreetmap.org/{element_type}/{element_id}"
