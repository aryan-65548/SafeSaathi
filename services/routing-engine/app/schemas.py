from typing import Annotated, Literal, Optional

from pydantic import BaseModel, Field, model_validator

Latitude = Annotated[float, Field(ge=-90, le=90, allow_inf_nan=False)]
Longitude = Annotated[float, Field(ge=-180, le=180, allow_inf_nan=False)]
NotNegative = Annotated[float, Field(ge=0, allow_inf_nan=False)]


class RouteRequest(BaseModel):
    origin_lat: Latitude
    origin_lon: Longitude
    dest_lat: Latitude
    dest_lon: Longitude
    time_bucket: Optional[str] = None


class RouteStep(BaseModel):
    street: str
    turn: Literal["start", "straight", "left", "right", "uturn", "arrive"]
    bearing: int  # degrees clockwise from north, leaving this point
    distance_m: int
    duration_s: float  # at typical speeds for the type of road; there is no live traffic
    path_index: int  # where this step begins in the route's `path`
    risk: float
    risk_label: str
    lat: float
    lon: float


class RouteVariant(BaseModel):
    label: str
    distance_m: float
    eta_minutes: float
    risk_score: float
    safety_pct: float
    path: list[tuple[float, float]]
    steps: list[RouteStep]


class RouteResponse(BaseModel):
    variants: list[RouteVariant]


class GpsFix(BaseModel):
    """One reading from the browser. Used to answer the request, then dropped: never stored or logged."""
    lat: Latitude
    lon: Longitude
    accuracy_m: NotNegative
    age_s: NotNegative  # an age, not a time, as the device's clock may differ from ours


class ProgressStep(BaseModel):
    path_index: int = Field(ge=0)
    duration_s: NotNegative


class ProgressRequest(BaseModel):
    """`path` and `steps` are copied from the chosen RouteVariant, so nothing about a trip is kept here."""
    path: list[tuple[Latitude, Longitude]] = Field(min_length=2, max_length=20_000)
    steps: list[ProgressStep] = Field(min_length=2, max_length=5_000)
    fixes: list[GpsFix] = Field(min_length=1, max_length=5)  # oldest first
    along_m: Optional[NotNegative] = None  # from the previous response; null at first

    @model_validator(mode="after")
    def steps_must_span_the_path(self):
        starts = [step.path_index for step in self.steps]
        if starts[0] != 0 or starts[-1] != len(self.path) - 1 or starts != sorted(starts):
            raise ValueError("steps must run in order from the start of the path to its end")
        return self


class ProgressResponse(BaseModel):
    """
    on_route: progress is up to date.
    checking: the latest fix is off the route, but one fix isn't enough to say so.
    weak_gps: no fix was recent and accurate enough to use.
    off_route: two fixes in a row were away from the route.
    arrived: two fixes in a row were at its end.

    Progress only changes when on_route or arrived; otherwise it repeats the last known.
    """
    status: Literal["on_route", "checking", "weak_gps", "off_route", "arrived"]
    step_index: int  # the next step to take
    distance_to_step_m: int
    remaining_m: int
    remaining_s: int
    bearing: int  # the route's direction here, in degrees clockwise from north
    off_route_m: Optional[int] = None  # distance to the route, when off_route
    along_m: Optional[float] = None  # send this back with the next request


class IncidentReport(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)
    category: str = Field("unspecified", max_length=50)
    severity_weight: float = Field(1.0, gt=0, le=5)

