from functools import lru_cache
import random
import socket
from urllib.parse import urlsplit
from uuid import UUID

import requests


USER_AGENT = "Know-Your-Way/1.1 (road trip planning)"
FALLBACK_SERVERS = ("de1.api.radio-browser.info",)


@lru_cache(maxsize=1)
def _servers():
    discovered = set()
    try:
        addresses = {
            entry[4][0]
            for entry in socket.getaddrinfo(
                "all.api.radio-browser.info",
                443,
                type=socket.SOCK_STREAM,
            )
        }
    except OSError:
        addresses = set()

    for address in addresses:
        try:
            hostname = socket.gethostbyaddr(address)[0].rstrip(".").lower()
        except OSError:
            continue
        if hostname.endswith(".api.radio-browser.info"):
            discovered.add(hostname)

    servers = list(discovered or FALLBACK_SERVERS)
    random.SystemRandom().shuffle(servers)
    return tuple(servers)


def search_stations(name=None, tag=None, limit=20):
    normalized_limit = min(max(int(limit), 1), 30)
    endpoint = (
        f"stations/topclick/{normalized_limit}"
        if not name and not tag
        else "stations/search"
    )
    params = {}
    if name:
        params["name"] = name.strip()
    if tag:
        params["tag"] = tag.strip()
    if endpoint == "stations/search":
        params.update(
            {
                "limit": normalized_limit,
                "hidebroken": "true",
                "order": "clickcount",
                "reverse": "true",
            }
        )

    for server in _servers():
        try:
            response = requests.get(
                f"https://{server}/json/{endpoint}",
                params=params,
                timeout=(3, 10),
                headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
            )
            response.raise_for_status()
            payload = response.json()
            if not isinstance(payload, list):
                raise ValueError("Radio Browser returned an invalid station list.")
            return [
                station
                for item in payload
                if (station := _normalize_station(item)) is not None
            ]
        except (
            requests.RequestException,
            AttributeError,
            TypeError,
            ValueError,
        ):
            continue
    return None


def report_station_click(station_uuid):
    try:
        normalized_uuid = str(UUID(station_uuid))
    except (AttributeError, TypeError, ValueError):
        return False

    for server in _servers():
        try:
            response = requests.get(
                f"https://{server}/json/url/{normalized_uuid}",
                timeout=(3, 8),
                headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
            )
            response.raise_for_status()
            return True
        except requests.RequestException:
            continue
    return False


def _normalize_station(item):
    if not isinstance(item, dict):
        return None
    station_uuid = item.get("stationuuid")
    stream_url = item.get("url_resolved") or item.get("url")
    if not station_uuid or not _is_http_url(stream_url):
        return None
    return {
        "stationuuid": str(station_uuid),
        "name": _text(item.get("name")) or "Unnamed station",
        "stream_url": stream_url,
        "homepage": item.get("homepage") if _is_http_url(item.get("homepage")) else "",
        "country": _text(item.get("country")),
        "countrycode": _text(item.get("countrycode")),
        "tags": _text(item.get("tags")),
        "codec": _text(item.get("codec")),
        "bitrate": item.get("bitrate") if isinstance(item.get("bitrate"), int) else None,
        "lastcheckok": bool(item.get("lastcheckok")),
        "lastcheckoktime": _text(item.get("lastcheckoktime_iso8601")),
    }


def _is_http_url(value):
    if not isinstance(value, str) or not value:
        return False
    try:
        parsed = urlsplit(value)
    except ValueError:
        return False
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def _text(value):
    return value.strip() if isinstance(value, str) else ""
