from typing import List, Tuple, Optional
from pydantic import BaseModel, Field


class RouteRequest(BaseModel):
    origin_lat: float
    origin_lon: float
    dest_lat: float
    dest_lon: float
    time_bucket: Optional[str] = None


class RouteStep(BaseModel):
    street: str
    distance_m: int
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
    path: List[Tuple[float, float]]
    steps: List[RouteStep]


class RouteResponse(BaseModel):
    variants: List[RouteVariant]

class IncidentReport(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)
    category: str = Field("unspecified", max_length=50)
    severity_weight: float = Field(1.0, gt=0, le=5)

