from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from backend.routers import (
    alerts,
    exports,
    locations,
    pages,
    radio,
    routes,
    trips,
    weather,
)
from modules import trip_storage
from backend.templating import FRONTEND_ROOT


@asynccontextmanager
async def lifespan(_app):
    trip_storage.initialize_database()
    yield


app = FastAPI(
    title="Know Your Way",
    description="A weather-aware road trip planner.",
    version="1.0.0",
    lifespan=lifespan,
)
app.mount(
    "/static",
    StaticFiles(directory=str(FRONTEND_ROOT / "static")),
    name="static",
)

app.include_router(pages.router)
app.include_router(trips.router)
app.include_router(routes.router)
app.include_router(locations.router)
app.include_router(weather.router)
app.include_router(alerts.router)
app.include_router(exports.router)
app.include_router(radio.router)
