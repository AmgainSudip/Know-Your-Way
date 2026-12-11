# Know Your Way

**A road-trip planner that brings routes, stops, trip costs, weather, and travel conditions together.**

Plan and save trips, organize a day-by-day itinerary, find services along the way, and review forecasts and official weather alerts for your route.

- **Live app:** [know-your-way.onrender.com](https://know-your-way.onrender.com/)
- **Stack:** Python, FastAPI, Jinja2, vanilla JavaScript, and SQLite

## What you can do

- Plan routes with ordered stops, directions, alternatives, and an interactive map.
- Save trips and organize daily itinerary stops, notes, and trip progress.
- Set a budget and track expenses, then export an itinerary as a calendar file or PDF.
- Find nearby fuel, restaurants, hotels, restrooms, and attractions.
- Check weather forecasts along a route and view official National Weather Service alerts.
- Search community-listed stations with Road Trip Radio and play streams in the browser.
- Optionally check North Carolina road events when a DriveNC API key is configured.

## Architecture

The browser UI is rendered with Jinja2 and enhanced with JavaScript. FastAPI serves pages and JSON endpoints, coordinates external services, and stores trips and expenses in SQLite.

[![Know Your Way architecture](docs/architecture.svg)](docs/architecture.svg)

The editable diagram is [docs/architecture.mmd](docs/architecture.mmd).

## Run locally

Requires Python 3.11 or newer.

```powershell
python -m pip install -r requirements.txt
python -m uvicorn app:app --reload
```

Open <http://127.0.0.1:8000>.

The database is initialized automatically at `data/trips.sqlite3`. To use another location:

```powershell
$env:KNOW_YOUR_WAY_DB_PATH = "D:\app-data\know-your-way.sqlite3"
python -m uvicorn app:app --reload
```

Road-event checks are optional and require a DriveNC API key:

```powershell
$env:DRIVENC_API_KEY = "your-key"
python -m uvicorn app:app --reload
```

## Tests

Run the test suite from the repository root:

```powershell
python -m pytest -q
```

Tests use isolated SQLite databases and mock external services where appropriate.

## Data and limitations

The app uses OpenStreetMap services, OSRM, Open-Meteo, the National Weather Service API, Radio Browser, and optionally DriveNC. Availability and coverage depend on these providers; route estimates do not include live traffic, and radio streams may be offline or unsupported by a browser.

There is currently no authentication or per-user authorization. Do not expose the app or its saved trip data to an untrusted public network. When deploying to a host with ephemeral storage, configure a persistent SQLite database path.
