from datetime import date, datetime, time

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
    trip_budget: float | None = Field(default=None, ge=0, le=10000000)
    round_trip: bool = False
    currency: str = Field(default="USD", pattern=r"^[A-Za-z]{3}$")


class ItineraryStopInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(min_length=1, max_length=160)
    category: str = Field(default="custom", pattern=r"^(breakfast|lunch|dinner|rest|fuel|attraction|lodging|custom)$")
    stop_date: date
    arrival_time: time
    duration_minutes: int = Field(default=30, strict=True, ge=0, le=1440)
    actual_arrival: datetime | None = None
    completed_at: datetime | None = None
    note: str = Field(default="", max_length=1000)
    lat: float | None = Field(default=None, ge=-90, le=90)
    lon: float | None = Field(default=None, ge=-180, le=180)

    @model_validator(mode="after")
    def validate_coordinate_pair(self):
        if (self.lat is None) != (self.lon is None):
            raise ValueError("Provide both coordinates or neither.")
        return self


class ItineraryOrder(BaseModel):
    model_config = ConfigDict(extra="forbid")
    stop_ids: list[int] = Field(max_length=100)


class ExpenseInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(min_length=1, max_length=160)
    category: str = Field(pattern=r"^(fuel|food|lodging|tolls|activities|parking|other)$")
    amount: float = Field(ge=0, le=10000000, allow_inf_nan=False)
    currency: str = Field(default="USD", pattern=r"^[A-Za-z]{3}$")
    expense_date: date
    split_count: int = Field(default=1, strict=True, ge=1, le=1000)
    note: str = Field(default="", max_length=1000)


class ProgressAction(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: str = Field(pattern=r"^(start|complete|reopen)$")


class LunchStopRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    leave_at: time
    lunch_at: time
    stop_minutes: int = Field(default=30, strict=True, ge=5, le=180)
    arrive_by: time | None = None

    @field_validator("leave_at", "lunch_at", "arrive_by", mode="before")
    @classmethod
    def require_clock_time(cls, value):
        if value is not None and (
            not isinstance(value, str)
            or len(value) != 5
            or value[2] != ":"
            or not value[:2].isdigit()
            or not value[3:].isdigit()
        ):
            raise ValueError("Use a local time in HH:MM format.")
        return value

    @model_validator(mode="after")
    def validate_times(self):
        if self.lunch_at <= self.leave_at:
            raise ValueError("Lunch time must be after departure.")
        if self.arrive_by is not None and self.arrive_by <= self.leave_at:
            raise ValueError("The arrival deadline must be after departure.")
        return self


