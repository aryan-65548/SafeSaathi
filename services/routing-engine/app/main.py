import asyncio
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
from app.live_risk import UPDATES_CHANNEL, follow_risk_updates
from app.risk_lookup import RiskIndex, load_risk_lookup
from app.routing import (
    path_geometry, path_stats, build_steps, k_diverse_routes,
    build_simple_graph, safest_single_route, calibrate_risk_ceiling,
)
from app.schemas import RouteRequest, RouteResponse, RouteVariant, IncidentReport
from app.time_buckets import TIME_BUCKETS, current_bucket
from app.token_verify import get_current_user

graph_state = {}
engine = create_engine(settings.database_url)


@asynccontextmanager
async def lifespan(app: FastAPI):
    print("Loading road graph and risk scores into memory...")
    G = load_surat_graph()
    risk_index = RiskIndex(G)
    risk_index.load(load_risk_lookup(engine))
    graph_state["G"] = G

    print("Building simplified graph for k-shortest-paths search...")
    graph_state["G_simple"] = build_simple_graph(G)

    print("Calibrating absolute safety-score reference ceilings...")
    graph_state["risk_ceiling"] = calibrate_risk_ceiling(G, graph_state["G_simple"], TIME_BUCKETS)
    print(f"Risk ceilings: {graph_state['risk_ceiling']}")

    follower = asyncio.create_task(
        follow_risk_updates(risk_index, settings.redis_url, lambda: load_risk_lookup(engine))
    )

    print("Graph ready.")
    yield
    follower.cancel()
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
    G_simple = graph_state["G_simple"]
    bucket = req.time_bucket or current_bucket()
    if bucket not in TIME_BUCKETS:
        raise HTTPException(400, f"time_bucket must be one of {TIME_BUCKETS}")

    orig_node = ox.distance.nearest_nodes(G, X=req.origin_lon, Y=req.origin_lat)
    dest_node = ox.distance.nearest_nodes(G, X=req.dest_lon, Y=req.dest_lat)

    candidates = k_diverse_routes(G, G_simple, orig_node, dest_node, bucket, k=8)

    extra_safe = safest_single_route(G, orig_node, dest_node, bucket, beta=1500.0)
    if extra_safe:
        existing_paths = {tuple(c["path"]) for c in candidates}
        if tuple(extra_safe["path"]) not in existing_paths:
            candidates.append(extra_safe)

    if not candidates:
        raise HTTPException(404, "No route found between these points")

    fastest = min(candidates, key=lambda c: c["distance_m"])

    # Bound how much extra distance each tier may trade for lower risk —
    # robust regardless of trip length or how risk happens to be
    # distributed, unlike a fixed beta constant which previously produced
    # absurd 50km+ detours on longer trips through dense risk zones.
    BALANCED_MAX_RATIO = 1.4
    SAFEST_MAX_RATIO = 2.0

    balanced_pool = [c for c in candidates if c["distance_m"] <= fastest["distance_m"] * BALANCED_MAX_RATIO]
    safest_pool = [c for c in candidates if c["distance_m"] <= fastest["distance_m"] * SAFEST_MAX_RATIO]

    balanced = min(balanced_pool, key=lambda c: c["risk_score"])
    safest = min(safest_pool, key=lambda c: c["risk_score"])

    chosen = {"fastest": fastest, "balanced": balanced, "safest": safest}
    ceiling = graph_state["risk_ceiling"].get(bucket, 1.0) or 1.0

    variants = []
    for label, c in chosen.items():
        risk_per_km = c["risk_score"] / max(c["distance_m"] / 1000, 0.1)
        safety_pct = round((1 - risk_per_km / ceiling) * 100, 1)
        variants.append(RouteVariant(
            label=label,
            distance_m=round(c["distance_m"]),
            eta_minutes=round(c["time_s"] / 60, 1),
            risk_score=round(c["risk_score"], 2),
            safety_pct=max(0.0, min(safety_pct, 100.0)),
            path=path_geometry(G, c["path"]),
            steps=build_steps(G, c["path"], bucket),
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
def report_incident(incident: IncidentReport, user: dict = Depends(get_current_user)):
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

    async def forward_updates():
        await pubsub.subscribe(UPDATES_CHANNEL)
        async for message in pubsub.listen():
            if message["type"] == "message":
                await websocket.send_text(message["data"])

    async def wait_for_disconnect():
        while (await websocket.receive())["type"] != "websocket.disconnect":
            pass

    # Forwarding alone only notices a closed tab when the next update is sent,
    # so watch for the disconnect too and stop on whichever ends first.
    tasks = [asyncio.create_task(forward_updates()), asyncio.create_task(wait_for_disconnect())]
    try:
        await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
    finally:
        for task in tasks:
            task.cancel()
        for result in await asyncio.gather(*tasks, return_exceptions=True):
            if isinstance(result, Exception) and not isinstance(result, WebSocketDisconnect):
                print(f"Heatmap socket closed after error: {result!r}")
        await pubsub.aclose()
        await r.aclose()
