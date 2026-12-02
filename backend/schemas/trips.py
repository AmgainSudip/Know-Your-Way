from datetime import date

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class LocationInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=250)
    lat: float | None = Field(default=None, ge=-90, le=90)
    lon: float | None = Field(default=None, ge=-180, le=180)
    state: str | None = Field(default=None, max_length=100)

    @field_validator("name")
    @classmethod
    def trim_name(cls, value):
        value = value.strip()
        if not value:
            raise ValueError("Location name cannot be blank.")
        return value

    @model_validator(mode="after")
    def validate_coordinates(self):
        if (self.lat is None) != (self.lon is None):
            raise ValueError("Provide both coordinates or neither.")
        return self


class TripFields(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(default="", max_length=120)
    note: str = Field(default="", max_length=4000)
    origin: LocationInput
    destination: LocationInput
    departure_date: date
    return_date: date | None = None
    stops: list[LocationInput] = Field(default_factory=list, max_length=10)

    @field_validator("name")
    @classmethod
    def trim_trip_name(cls, value):
        return value.strip()

    @field_validator("note")
    @classmethod
    def trim_note(cls, value):
        return value.strip()

    @model_validator(mode="after")
    def validate_date_range(self):
        if self.return_date and self.return_date < self.departure_date:
            raise ValueError("Return date cannot be before departure.")
        if not self.name:
            self.name = f"{self.origin.name} to {self.destination.name}"
        return self


class TripCreate(TripFields):
    pass


class TripUpdate(TripFields):
    pass


class RouteRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    origin: LocationInput
    destination: LocationInput
    stops: list[LocationInput] = Field(default_factory=list, max_length=10)


class RoutePoint(BaseModel):
    model_config = ConfigDict(extra="forbid")

    label: str = Field(min_length=1, max_length=120)
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)


class RouteWeatherRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    points: list[RoutePoint] = Field(min_length=2, max_length=10000)
    travel_date: date


class TripCostPreferences(BaseModel):
    model_config = ConfigDict(extra="forbid")

    fuel_efficiency_mpg: float | None = Field(default=None, gt=0, le=200)
    fuel_price_per_gallon: float | None = Field(default=None, ge=0, le=20)
    toll_budget: float | None = Field(default=None, ge=0, le=10000)
    round_trip: bool = False


