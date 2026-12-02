import re

import requests


NOMINATIM_SEARCH_URL = "https://nominatim.openstreetmap.org/search"
USER_AGENT = "Know-Your-Way/1.0 (travel planning)"
US_STATE_CODES = frozenset(
    "AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN "
    "MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA "
    "WA WV WI WY DC".split()
)


def _has_us_state_hint(query):
    state_abbreviation = re.search(
        r",\s*([A-Za-z]{2})(?=\s*(?:,|$))",
        query,
    )
    return bool(
        state_abbreviation
        and state_abbreviation.group(1).upper() in US_STATE_CODES
    )


def _is_us_postal_code_only(query):
    return bool(re.fullmatch(r"\d{5}(?:-\d{4})?", query))


def search_locations(query, limit=5):
    normalized_query = str(query or "").strip()
    if not normalized_query:
        return []
    us_location_hint = _has_us_state_hint(normalized_query)
    us_postal_code_only = _is_us_postal_code_only(normalized_query)
    params = {
        "q": normalized_query,
        "format": "jsonv2",
        "limit": min(max(int(limit), 1), 10),
        "addressdetails": 1,
    }
    if us_location_hint or us_postal_code_only:
        params["countrycodes"] = "us"
    try:
        response = requests.get(
            NOMINATIM_SEARCH_URL,
            params=params,
            timeout=8,
            headers={"User-Agent": USER_AGENT},
        )
        response.raise_for_status()
        results = response.json()
    except (
        requests.RequestException,
        AttributeError,
        TypeError,
        ValueError,
    ):
        return None
    if not isinstance(results, list):
        return None
    locations = []
    for result in results:
        if not isinstance(result, dict):
            continue
        address = result.get("address") or {}
        country_code = str(address.get("country_code", "")).casefold()
        if (us_location_hint or us_postal_code_only) and country_code != "us":
            continue
        try:
            latitude = float(result["lat"])
            longitude = float(result["lon"])
        except (KeyError, TypeError, ValueError):
            continue
        locations.append(
            {
                "name": result.get("display_name", normalized_query),
                "lat": latitude,
                "lon": longitude,
                "state": (
                    address.get("state")
                    if country_code == "us"
                    else None
                ),
            }
        )
    return locations


def geocode_location(query):
    results = search_locations(query, limit=1)
    if results:
        return results[0]
    return None
