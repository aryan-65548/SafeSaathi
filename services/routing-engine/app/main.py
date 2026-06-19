from contextlib import asynccontextmanager
from typing import Literal

import networkx as nx
import osmnx as ox
import redis
from fastapi import FastAPI, Query, HTTPException, Depends
from app.token_verify import get_current_user
from sqlalchemy import create_engine, text
import httpx
from app.routing import make_weight_fn, path_geometry, path_stats, build_steps

from app.config import settings
from app.graph_loader import load_surat_graph
from app.heatmap import get_heatmap_geojson
from app.risk_lookup import attach_risk_to_graph, load_risk_lookup
from app.routing import make_weight_fn, path_geometry, path_stats, build_steps
from app.schemas import RouteRequest, RouteResponse, RouteVariant

graph_state = {}
engine = create_engine(settings.database_url)

ROUTE_PRESETS = {
    "fastest": (1.0, 0.0),
    "balanced": (1.0, 50.0),
    "safest": (1.0, 500.0),
}


@asynccontextmanager
async def lifespan(app: FastAPI):
    print("Loading road graph and risk scores into memory...")
    G = load_surat_graph()
    risk_lookup = load_risk_lookup()
    attach_risk_to_graph(G, risk_lookup)
    graph_state["G"] = G
    print("Graph ready.")
    yield
    graph_state.clear()


app = FastAPI(title="SafeSaathi Routing Engine", lifespan=lifespan)
from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)

@app.get("/healthz")
def healthz():
    return {"status": "ok", "service": "routing-engine"}


@app.get("/healthz/db")
def healthz_db():
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    return {"status": "ok", "dependency": "postgres"}


@app.get("/healthz/redis")
def healthz_redis():
    r = redis.from_url(settings.redis_url)
    r.ping()
    return {"status": "ok", "dependency": "redis"}


@app.post("/route", response_model=RouteResponse)
def get_route(req: RouteRequest):
    G = graph_state["G"]
    orig_node = ox.distance.nearest_nodes(G, X=req.origin_lon, Y=req.origin_lat)
    dest_node = ox.distance.nearest_nodes(G, X=req.dest_lon, Y=req.dest_lat)

    variants = []
    for label, (alpha, beta) in ROUTE_PRESETS.items():
        weight_fn = make_weight_fn(alpha, beta)
        path = nx.shortest_path(G, orig_node, dest_node, weight=weight_fn)
        distance_m, risk_score, time_s = path_stats(G, path)
        steps = build_steps(G, path)
        max_possible_risk = distance_m / 100
        safety_pct = max(0.0, round((1 - risk_score / max(max_possible_risk, 1)) * 100, 1))
        variants.append(RouteVariant(
            label=label,
            distance_m=round(distance_m),
            eta_minutes=round(time_s / 60, 1),
            risk_score=round(risk_score, 2),
            safety_pct=min(safety_pct, 100.0),
            path=path_geometry(G, path),
            steps=steps,
        ))

    return RouteResponse(variants=variants)


@app.get("/heatmap")
def get_heatmap(
    min_lat: float = Query(..., ge=-90, le=90),
    min_lon: float = Query(..., ge=-180, le=180),
    max_lat: float = Query(..., ge=-90, le=90),
    max_lon: float = Query(..., ge=-180, le=180),
    resolution: int = Query(8, ge=7, le=8),
):
    return get_heatmap_geojson(engine, min_lat, min_lon, max_lat, max_lon, resolution)

@app.get("/geocode")
async def geocode(q: str = Query(..., min_length=2)):
    async with httpx.AsyncClient() as client:
        resp = await client.get(
            "https://nominatim.openstreetmap.org/search",
            params={"q": f"{q}, Surat, Gujarat, India", "format": "json", "limit": 5},
            headers={"User-Agent": "SafeSaathi/1.0"},
            timeout=5.0,
        )
    results = resp.json()
    return [
        {"name": r["display_name"].split(",")[0], "lat": float(r["lat"]), "lon": float(r["lon"])}
        for r in results
    ]

@app.get("/me")
def get_me(user: dict = Depends(get_current_user)):
    return {"user_id": user["user_id"], "role": user["role"]}