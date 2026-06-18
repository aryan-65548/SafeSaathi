from typing import List, Tuple
from pydantic import BaseModel


class RouteRequest(BaseModel):
    origin_lat: float
    origin_lon: float
    dest_lat: float
    dest_lon: float


class RouteVariant(BaseModel):
    label: str
    distance_m: float
    risk_score: float
    path: List[Tuple[float, float]]


class RouteResponse(BaseModel):
    variants: List[RouteVariant]