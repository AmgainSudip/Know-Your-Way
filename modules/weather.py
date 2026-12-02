import requests
from datetime import date, timedelta


FORECAST_DAYS = 16


def get_weather(lat, lon):
    params = {
        "latitude": lat,
        "longitude": lon,
        "current": "temperature_2m,precipitation,wind_speed_10m,weather_code",
        "temperature_unit": "fahrenheit",
        "wind_speed_unit": "mph",
        "precipitation_unit": "inch",
        "timezone": "auto",
    }
    try:
        response = requests.get(
            "https://api.open-meteo.com/v1/forecast",
            params=params,
            timeout=8,
            headers={"User-Agent": "Know-Your-Way prototype"},
        )
        response.raise_for_status()
        current = response.json()["current"]
        return {
            "temperature": float(current.get("temperature_2m", 0)),
            "precipitation": float(current.get("precipitation", 0)),
            "wind": float(current.get("wind_speed_10m", 0)),
            "condition": _weather_condition(current.get("weather_code")),
        }
    except (requests.RequestException, KeyError, TypeError, ValueError):
        return None


def _weather_condition(code):
    code = int(code or 0)
    if code == 0:
        return "Clear"
    if code in (1, 2):
        return "Mostly clear"
    if code == 3:
        return "Overcast"
    if code in (45, 48):
        return "Fog"
    if code in (51, 53, 55, 61, 63, 65, 80, 81, 82):
        return "Rain"
    if code in (71, 73, 75, 77, 85, 86):
        return "Snow"
    if code in (95, 96, 99):
        return "Thunderstorm"
    return "Cloudy"


def get_forecast_for_date(lat, lon, travel_date):
    if not isinstance(travel_date, date):
        travel_date = date.fromisoformat(str(travel_date))
    today = date.today()
    if travel_date < today:
        return {"available": False, "reason": "This travel date is in the past."}
    if travel_date > today + timedelta(days=FORECAST_DAYS):
        return {
            "available": False,
            "reason": (
                "Reliable forecasts are not available yet. Open-Meteo forecast "
                f"coverage currently extends only to {(today + timedelta(days=FORECAST_DAYS)).isoformat()}."
            ),
        }
    params = {
        "latitude": lat,
        "longitude": lon,
        "daily": (
            "temperature_2m_max,temperature_2m_min,"
            "precipitation_probability_max,rain_sum,wind_speed_10m_max,weather_code"
        ),
        "start_date": travel_date.isoformat(),
        "end_date": travel_date.isoformat(),
        "temperature_unit": "fahrenheit",
        "wind_speed_unit": "mph",
        "precipitation_unit": "inch",
        "timezone": "auto",
    }
    try:
        response = requests.get(
            "https://api.open-meteo.com/v1/forecast",
            params=params,
            timeout=8,
            headers={"User-Agent": "Know-Your-Way prototype"},
        )
        response.raise_for_status()
        daily = response.json()["daily"]
        if not daily.get("time"):
            raise KeyError("time")
        return {
            "available": True,
            "date": daily["time"][0],
            "temperature_max": float(daily["temperature_2m_max"][0]),
            "temperature_min": float(daily["temperature_2m_min"][0]),
            "precipitation_probability": (
                None
                if daily["precipitation_probability_max"][0] is None
                else float(daily["precipitation_probability_max"][0])
            ),
            "rain": (
                None
                if daily["rain_sum"][0] is None
                else float(daily["rain_sum"][0])
            ),
            "wind": float(daily["wind_speed_10m_max"][0]),
            "condition": _weather_condition(daily["weather_code"][0]),
        }
    except (requests.RequestException, KeyError, TypeError, ValueError, IndexError):
        return {
            "available": False,
            "reason": "Weather forecast data could not be retrieved. Try again later.",
        }


def get_hourly_forecast_for_date(lat, lon, travel_date):
    if not isinstance(travel_date, date):
        travel_date = date.fromisoformat(str(travel_date))
    today = date.today()
    if travel_date < today:
        return {"available": False, "reason": "This travel date is in the past."}
    if travel_date > today + timedelta(days=FORECAST_DAYS):
        return {
            "available": False,
            "reason": (
                "Hourly forecasts are not available yet. Open-Meteo coverage "
                f"currently extends only to {(today + timedelta(days=FORECAST_DAYS)).isoformat()}."
            ),
        }

    params = {
        "latitude": lat,
        "longitude": lon,
        "hourly": (
            "temperature_2m,precipitation_probability,precipitation,"
            "wind_speed_10m,weather_code"
        ),
        "start_date": travel_date.isoformat(),
        "end_date": travel_date.isoformat(),
        "temperature_unit": "fahrenheit",
        "wind_speed_unit": "mph",
        "precipitation_unit": "inch",
        "timezone": "auto",
    }
    try:
        response = requests.get(
            "https://api.open-meteo.com/v1/forecast",
            params=params,
            timeout=8,
            headers={"User-Agent": "Know-Your-Way/1.0 (travel planning)"},
        )
        response.raise_for_status()
        hourly = response.json()["hourly"]
        times = hourly.get("time", [])
        if not times:
            raise KeyError("time")
        forecasts = []
        for index, timestamp in enumerate(times):
            weather_code = _hourly_value(hourly, "weather_code", index)
            forecasts.append(
                {
                    "time": timestamp,
                    "temperature": _hourly_value(hourly, "temperature_2m", index),
                    "precipitation_probability": _hourly_value(
                        hourly, "precipitation_probability", index
                    ),
                    "precipitation": _hourly_value(
                        hourly, "precipitation", index
                    ),
                    "wind": _hourly_value(hourly, "wind_speed_10m", index),
                    "condition": (
                        None
                        if weather_code is None
                        else _weather_condition(weather_code)
                    ),
                }
            )
        return {
            "available": True,
            "date": travel_date.isoformat(),
            "hours": forecasts,
        }
    except (requests.RequestException, KeyError, TypeError, ValueError, IndexError):
        return {
            "available": False,
            "reason": "Hourly weather data could not be retrieved. Try again later.",
        }


def _hourly_value(hourly, key, index):
    values = hourly.get(key)
    if values is None or index >= len(values) or values[index] is None:
        return None
    return float(values[index])
