from typing import List, Tuple, Optional
from pydantic import BaseModel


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
    lat: float
    lon: float
    category: str = "unspecified"
    severity_weight: float = 1.0

