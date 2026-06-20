import json
import time
from contextlib import asynccontextmanager
from typing import Literal

import networkx as nx
import osmnx as ox
import redis as redis_lib
import redis.asyncio as aioredis
from fastapi import FastAPI, Query, Depends, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import create_engine, text

from app.config import settings
from app.graph_loader import load_surat_graph
from app.heatmap import get_heatmap_geojson
from app.risk_lookup import attach_risk_to_graph, load_risk_lookup
from app.routing import make_weight_fn, path_geometry, path_stats, build_steps
from app.schemas import RouteRequest, RouteResponse, RouteVariant, IncidentReport
from app.time_buckets import TIME_BUCKETS, current_bucket
from app.token_verify import get_current_user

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

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "Authorization"],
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
    r = redis_lib.from_url(settings.redis_url)
    r.ping()
    return {"status": "ok", "dependency": "redis"}


@app.get("/me")
def get_me(user: dict = Depends(get_current_user)):
    return {"user_id": user["user_id"], "role": user["role"]}


@app.post("/route", response_model=RouteResponse)
def get_route(req: RouteRequest):
    G = graph_state["G"]
    bucket = req.time_bucket or current_bucket()
    if bucket not in TIME_BUCKETS:
        raise HTTPException(400, f"time_bucket must be one of {TIME_BUCKETS}")

    orig_node = ox.distance.nearest_nodes(G, X=req.origin_lon, Y=req.origin_lat)
    dest_node = ox.distance.nearest_nodes(G, X=req.dest_lon, Y=req.dest_lat)

    raw_variants = []
    for label, (alpha, beta) in ROUTE_PRESETS.items():
        weight_fn = make_weight_fn(alpha, beta, bucket)
        path = nx.shortest_path(G, orig_node, dest_node, weight=weight_fn)
        distance_m, risk_score, time_s = path_stats(G, path, bucket)
        steps = build_steps(G, path, bucket)
        raw_variants.append({
            "label": label, "distance_m": distance_m, "eta_minutes": time_s / 60,
            "risk_score": risk_score, "path": path_geometry(G, path), "steps": steps,
        })

    # safety_pct is relative to the riskiest of the three variants in THIS
    # request — raw KDE sums have no fixed upper bound, so comparing the
    # offered routes against each other is the meaningful signal.
    max_risk = max(v["risk_score"] for v in raw_variants) or 1.0

    variants = []
    for v in raw_variants:
        safety_pct = round((1 - v["risk_score"] / max_risk) * 100, 1)
        variants.append(RouteVariant(
            label=v["label"], distance_m=round(v["distance_m"]),
            eta_minutes=round(v["eta_minutes"], 1), risk_score=round(v["risk_score"], 2),
            safety_pct=max(0.0, min(safety_pct, 100.0)),
            path=v["path"], steps=v["steps"],
        ))

    return RouteResponse(variants=variants)


@app.get("/heatmap")
def get_heatmap(
    min_lat: float = Query(..., ge=-90, le=90),
    min_lon: float = Query(..., ge=-180, le=180),
    max_lat: float = Query(..., ge=-90, le=90),
    max_lon: float = Query(..., ge=-180, le=180),
    resolution: int = Query(8, ge=7, le=8),
    time_bucket: str = Query(None),
):
    if time_bucket and time_bucket not in TIME_BUCKETS:
        raise HTTPException(400, f"time_bucket must be one of {TIME_BUCKETS}")
    return get_heatmap_geojson(engine, min_lat, min_lon, max_lat, max_lon, resolution, time_bucket)


@app.get("/geocode")
async def geocode(q: str = Query(..., min_length=2)):
    import httpx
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


@app.post("/incidents/report")
def report_incident(incident: IncidentReport):
    r = redis_lib.from_url(settings.redis_url)
    r.xadd("incident_reports", {
        "lat": incident.lat,
        "lon": incident.lon,
        "category": incident.category,
        "severity_weight": incident.severity_weight,
        "submitted_at": time.time(),
    })
    return {"status": "queued"}


@app.websocket("/ws/heatmap")
async def heatmap_ws(websocket: WebSocket):
    await websocket.accept()
    r = aioredis.from_url(settings.redis_url, decode_responses=True)
    pubsub = r.pubsub()
    await pubsub.subscribe("heatmap_updates")
    try:
        async for message in pubsub.listen():
            if message["type"] != "message":
                continue
            await websocket.send_text(message["data"])
    except WebSocketDisconnect:
        pass
    finally:
        await pubsub.unsubscribe("heatmap_updates")
        await r.close()
