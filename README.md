# CIS 3400 – Advanced Programming

## Project 2: Python Application Development

**Student Name:** Sudip Amgain

**Project Title:** Know Your Way

**Course:** CIS 3400 – Advanced Programming

**Project Option:** 4 – API-Integrated Web Application

**Final Presentation:** December 8, 2026

---

## 1. Project Overview

**Application Name:** Know Your Way

**Project Option:** API-Integrated Web Application

### Problem Statement

Travelers need a clear way to understand weather conditions, official alerts, routes, travel stops, and trip costs before and during a road trip. Weather forecasts and road information often appear in separate services, while travelers must manually combine that information with trip details and stop planning.

Know Your Way addresses this problem by combining location search, route planning, weather forecasts, National Weather Service alerts, nearby travel services, saved trips, expense tracking, and itinerary exports in one web application.

### Intended Users

The application is intended for individual travelers who want to plan road trips, find intermediate stops, compare route conditions, and save useful trip details. It can also help people traveling through areas affected by severe weather by presenting official alerts and forecast information alongside their planned route.

### Unique Features

- Combines route planning, weather forecasts, official alerts, nearby services, and saved trips in one interface.
- Calculates route alternatives and summarizes distance and estimated travel time.
- Displays weather forecasts at route points and compares forecast conditions along the journey.
- Saves trips, ordered stops, notes, return dates, and recorded expenses.
- Searches nearby fuel stations, restaurants, hotels, restrooms, and attractions.
- Provides optional North Carolina road-event checks and exports trips as calendar or PDF itineraries.
- Includes Road Trip Radio, a station search interface powered by Radio Browser.

## 2. Application Features

**Feature 1: Trip Planning** – Search for an origin and destination, add ordered intermediate stops, set departure and return dates, and save an optional trip note.

**Feature 2: Route Planning** – Explore the planned route on an embedded map, review a compact distance and duration summary, and find directions and alternative routes in Route details.

**Feature 3: Weather and Official Alerts** – Retrieve Open-Meteo forecasts and location-specific National Weather Service alerts. Weather can be viewed globally or sampled along a planned route.

**Feature 4: Nearby Travel Services** – Search nearby fuel stations, restaurants, hotels, restrooms, and attractions using OpenStreetMap/Nominatim and Overpass data.

**Feature 5: Trip Management** – Create, view, update, duplicate, and delete saved trips. The application stores ordered stops and expenses in SQLite.

**Feature 6: Itinerary and Expenses** – Organize stops in a day-by-day timeline, manage a trip budget and expense ledger, and export trips as ICS calendar files or PDF itineraries.

**Feature 7: Road Trip Radio** – Search the Radio Browser station directory and open a selected station stream.

## 3. Technologies Used

| Technology | Purpose |
|---|---|
| Python | Main application and API implementation |
| FastAPI | HTTP routes, JSON APIs, and application lifecycle |
| Jinja2 | Server-rendered HTML templates |
| HTML, CSS, and JavaScript | Responsive user interface and client-side interactions |
| Leaflet | Interactive route map on Trip Details |
| SQLite | Local persistence for trips, stops, notes, dates, and expenses |
| Nominatim | Address and place geocoding |
| OSRM | Route and alternative-route calculation |
| Overpass API | Nearby travel-service search |
| OpenStreetMap | Location and nearby-service information |
| Open-Meteo | Weather forecasts and route-weather sampling |
| National Weather Service API | Official location-based weather alerts |
| Radio Browser | Public radio station directory |
| DriveNC API | Optional North Carolina road-event checks |
| ReportLab | PDF itinerary generation |

## 4. Data, Model, and API Plan

The application does not train a machine learning model. It primarily combines external API results with local SQLite trip data.

### Weather Data

**Open-Meteo API**

The application retrieves hourly and daily weather forecasts for selected locations and route points.

**Provider documentation:** [Open-Meteo Weather Forecast API](https://open-meteo.com/en/docs)

### Official Emergency Alerts

**National Weather Service (NWS) API**

The application requests official alerts for selected coordinates and route locations. Alert information includes title, severity, effective and expiration times, area, description, and official instructions.

**Provider documentation:** [National Weather Service API](https://www.weather.gov/documentation/services-web-api)

### Location and Nearby-Service Data

**Nominatim**

Nominatim converts place names, addresses, and ZIP codes into geographic coordinates.

**Provider documentation:** [OpenStreetMap Nominatim](https://nominatim.org/release-docs/latest/api/Overview/)

**OSRM and Overpass**

OSRM calculates routes and alternatives. Overpass retrieves nearby services and points of interest from OpenStreetMap data.

**Provider documentation:**

- [OSRM](https://project-osrm.org/)
- [Overpass API](https://wiki.openstreetmap.org/wiki/Overpass_API)

### Road Events

Optional DriveNC event data can be enabled with `DRIVENC_API_KEY`. It is intended for North Carolina route-area event checks and does not replace current transportation department road-condition information.

### Data Processing and Route Planning

FastAPI endpoints validate requested locations and trip values, call the appropriate external services, and return JSON or rendered HTML. Routing modules calculate route geometry, distance, duration, and directions. Trip Details uses Leaflet and OpenStreetMap tiles for its Explore map; other pages remain map-free. SQLite stores trips, ordered stops, cost assumptions, budgets, and expenses locally.

## 5. Application Architecture

The application uses a browser-based frontend, a FastAPI backend, local SQLite storage, trip service modules, and external API providers.

### Data Flow

1. The browser requests pages or submits trip and location data.
2. Jinja2 templates render the HTML interface, while JavaScript calls same-origin JSON endpoints.
3. FastAPI validates requests and coordinates routing, weather, alerts, nearby services, radio, and exports.
4. Trip modules read and write trip details, stops, expenses, and itinerary data in SQLite.
5. External providers return route, forecast, alert, road-event, nearby-service, and radio information for display in the interface.

### Architecture Diagram

[![Know Your Way - FastAPI Architecture](docs/architecture.svg)](docs/architecture.svg)

The editable Mermaid source is available in [docs/architecture.mmd](docs/architecture.mmd), and the SVG version is available in [docs/architecture.svg](docs/architecture.svg).

## 6. Current Project Structure

```text
Know-Your-Way/
├── app.py
├── requirements.txt
├── backend/
│   ├── main.py
│   ├── templating.py
│   ├── routers/
│   │   ├── pages.py
│   │   ├── trips.py
│   │   ├── routes.py
│   │   ├── locations.py
│   │   ├── weather.py
│   │   ├── alerts.py
│   │   ├── exports.py
│   │   └── radio.py
│   └── schemas/
│       └── trips.py
├── frontend/
│   ├── templates/
│   └── static/
│       ├── css/
│       └── js/
├── modules/
│   ├── routing.py
│   ├── trip_storage.py
│   ├── trip_analysis.py
│   ├── weather.py
│   ├── alerts.py
│   ├── travel_stops.py
│   ├── geocoding.py
│   └── radio_browser.py
├── docs/
│   ├── Architecture.png
│   ├── architecture.mmd
│   └── architecture.svg
├── tests/
└── data/
    └── trips.sqlite3
```

## 7. Anticipated Challenges

**Challenge 1: External API Integration**

APIs can use different response formats and may experience rate limits, outages, or incomplete information. The application requires defensive parsing and clear unavailable-data states.

**Challenge 2: Route Accuracy**

Calculated routes and distance estimates depend on routing-provider data and do not guarantee that a route is safe or currently open.

**Challenge 3: Location-Based Alerts**

Emergency alerts may cover counties, polygons, or regions rather than a precise address. Alert matching must avoid overstating the relevance of a warning.

**Challenge 4: External-Service Reliability**

Weather, geocoding, routing, NWS alerts, nearby-service data, and radio streams can change or become unavailable. The application should present limitations and official-source reminders.

## 8. AI-Assisted Development Disclosure

**AI Tools Used:** GitHub Copilot and ChatGPT

### How AI Was Used

AI assistance was used for project planning, understanding external APIs, generating and reviewing Python code, debugging implementation issues, designing test cases, and improving documentation.

### Student Contributions

I am responsible for designing the application, selecting and integrating APIs, implementing the FastAPI and Jinja2 interface, adding routing and trip logic, creating SQLite persistence, developing tests, and reviewing generated code.

**Student statement:** I reviewed, tested, and can explain the code and technologies used in this application, including code developed with AI assistance.

## 9. Project Links

**Repository:** [AmgainSudip/Know-Your-Way](https://github.com/AmgainSudip/Know-Your-Way)

**Live Application:** [https://know-your-way.onrender.com/](https://know-your-way.onrender.com/)

**Run locally:** The application is designed to run as a local FastAPI web application.

## 10. Deliverable Status

### Completed and Working

- Working FastAPI, Jinja2, HTML/CSS, and JavaScript web application.
- Location search and geocoding.
- Route map and summary in Explore, with directions and alternatives under Route details.
- Ordered intermediate stops and saved trip management.
- Open-Meteo forecast and route-weather integration.
- National Weather Service alert retrieval and trip-impact views.
- Nearby restaurant, hotel, restroom, attraction, and fuel searches.
- SQLite persistence for trips, stops, notes, return dates, and expenses.
- Optional North Carolina road-event checks with `DRIVENC_API_KEY`.
- ICS calendar and PDF itinerary exports.
- Radio Browser station search and stream-selection support.
- Automated tests for routing, weather, alerts, locations, trip storage, radio, and FastAPI flows.

### Core Interaction Demonstrated

1. Enter an origin and destination and open the trip planner.
2. Set trip dates, add stops and notes, and save the trip.
3. View the route summary, alternatives, distance, and estimated duration.
4. Review forecast conditions and official weather alerts.
5. Search for nearby travel services.
6. Record and review actual trip expenses.
7. Export the itinerary or listen to a radio station.

### Development Timeline

**Deliverable 1 – November 16:** Project proposal, planned features, technologies, and preliminary architecture.

**Deliverable 2 – November 23:** Working API-integrated prototype, repository, core interactions, and implementation status.

**Final Deliverable – December 8:** Complete application, SQLite persistence, automated tests, documentation, and final presentation.

## Running the Application

Use Python 3.11 or newer.

```powershell
python -m pip install -r requirements.txt
python -m uvicorn app:app --reload
```

Open <http://127.0.0.1:8000>.

The SQLite database is initialized automatically at `data/trips.sqlite3`. To use another persistent database file, set `KNOW_YOUR_WAY_DB_PATH`:

```powershell
$env:KNOW_YOUR_WAY_DB_PATH = "D:\app-data\know-your-way.sqlite3"
python -m uvicorn app:app --reload
```

Optional:

```powershell
$env:DRIVENC_API_KEY = "your-key"
```

## Find a Lunch Stop

Open **Trip overview → Find a lunch stop that fits** on a saved trip that has no
intermediate stops. Enter a departure time, preferred lunch time, lunch duration,
and an optional arrival deadline. The planner searches restaurants near
the likely lunch segment, compares road travel times, and shows up to three
options that fit the entered times.

This feature is limited to same-day outbound drives in one time zone. It uses
road-routing estimates and does not include live traffic or verify restaurant
hours. Searching does not change the saved trip. **Add to trip** saves only the
selected location.

## Use a Trip as a Travel Companion

Open a saved trip and use its **Explore**, **Itinerary**, **Expenses**, and
**Conditions** sections to manage the trip before, during, and after travel:

- Add and edit daily stops, reorder them, and mark completion. Add a stop also
  contains lunch suggestions and nearby-service search. Recorded delays adjust
  later same-day ETAs; the schedule does not recalculate live traffic or route
  legs.
- Set a trip budget and record, edit, or delete expenses by date and category.
  Optional fuel and toll assumptions are kept collapsed under Cost assumptions.
- Start or complete a trip to keep local progress history. The PDF itinerary
  includes the daily schedule and recorded expense totals.

The route map is shown in Explore, while directions and alternatives are tucked
into Route details. Weather, official alerts, and road events appear under
Conditions. The mobile trip sections stay available in a fixed bottom
navigation bar. Forecast
and nearby-service coverage varies; restaurant hours and prices are not
verified, live traffic is not included in schedule ETAs, and the app does not
send background notifications.

## Tests

Run the automated test suite from the repository root:

```powershell
python -m pytest -q
```

**Latest test run:** December 7, 2026 — `66 passed in 15.23s`.

Tests use isolated SQLite files and mock external services where appropriate.
The itinerary and expense tests cover persistence, delay propagation, ordering,
editing, deletion, split totals, budgets, and trip progress.

**Error and edge-case evidence:**

- An invalid fuel-efficiency value of `0` is rejected by the trip-cost API with
  HTTP `422` rather than being accepted (`tests/test_fastapi_app.py`).
- A return date earlier than the departure date is rejected with a
  `ValueError` (`tests/test_trip_storage.py`).

## Deployment and Privacy

This application currently has no authentication or per-user authorization. It should be kept on a private machine or network and should not expose saved travel data or its API to an untrusted public network.

Use persistent storage for the SQLite file when deploying on a host with an ephemeral filesystem. External weather, geocoding, routing, nearby-service, alert, radio, and road-event services may have their own availability and usage policies.
