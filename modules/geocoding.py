import logging
import re

import requests


logger = logging.getLogger(__name__)
NOMINATIM_SEARCH_URL = "https://nominatim.openstreetmap.org/search"
REQUEST_TIMEOUT_SECONDS = 8
RESPONSE_LOG_LIMIT = 1000
USER_AGENT = "Know-Your-Way/1.0 (travel planning)"
US_STATE_CODES = frozenset(
    "AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN "
    "MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA "
    "WA WV WI WY DC".split()
)


def _log_response_failure(message, response):
    headers = response.headers
    logger.error(
        "%s (status=%s, content_type=%r, retry_after=%r, body=%r)",
        message,
        response.status_code,
        headers.get("Content-Type"),
        headers.get("Retry-After"),
        response.text[:RESPONSE_LOG_LIMIT],
    )


def _exception_detail(error):
    return re.sub(r"([?&]q=)[^&\s)]+", r"\1<redacted>", str(error), flags=re.I)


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
            timeout=REQUEST_TIMEOUT_SECONDS,
            headers={"User-Agent": USER_AGENT},
        )
        response.raise_for_status()
    except requests.HTTPError as error:
        if error.response is not None:
            _log_response_failure("Nominatim returned an HTTP error", error.response)
        else:
            logger.error("Nominatim returned an HTTP error: %s", _exception_detail(error))
        return None
    except requests.Timeout as error:
        logger.error(
            "Nominatim request timed out after %s seconds: %s",
            REQUEST_TIMEOUT_SECONDS,
            _exception_detail(error),
        )
        return None
    except requests.ConnectionError as error:
        logger.error("Could not connect to Nominatim: %s", _exception_detail(error))
        return None
    except requests.RequestException as error:
        logger.error(
            "Nominatim request failed (%s): %s",
            type(error).__name__,
            _exception_detail(error),
        )
        return None
    except (AttributeError, TypeError) as error:
        logger.error(
            "Could not make Nominatim request (%s): %s",
            type(error).__name__,
            _exception_detail(error),
        )
        return None
    try:
        results = response.json()
    except (AttributeError, TypeError, ValueError) as error:
        _log_response_failure(
            "Could not decode Nominatim response (%s: %s)"
            % (type(error).__name__, _exception_detail(error)),
            response,
        )
        return None
    if not isinstance(results, list):
        _log_response_failure(
            "Nominatim returned an unexpected response type (%s)"
            % type(results).__name__,
            response,
        )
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
