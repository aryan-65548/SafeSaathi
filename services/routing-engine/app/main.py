import asyncio
import math
import time
from contextlib import asynccontextmanager

import redis as redis_lib
import redis.asyncio as aioredis
from fastapi import (
    Depends,
    FastAPI,
    HTTPException,
    Query,
    WebSocket,
    WebSocketDisconnect,
)
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import create_engine, text

from app.config import settings
from app.graph_loader import load_surat_graph
from app.heatmap import get_heatmap_geojson
from app.live_risk import UPDATES_CHANNEL, follow_risk_updates
from app.progress import route_progress
from app.reporter import reporter_fields
from app.risk_lookup import RiskIndex, load_risk_lookup
from app.routing import (
    RouteSearch,
    build_steps,
    choose_routes,
    metres_from,
    path_geometry,
    safety_percent,
)
from app.schemas import (
    IncidentReport,
    ProgressRequest,
    ProgressResponse,
    RouteRequest,
    RouteResponse,
    RouteVariant,
)
from app.time_buckets import TIME_BUCKETS, current_bucket
from app.token_verify import get_current_user

MAX_SNAP_M = 2000  # country junctions are far apart, but further than this is another town

graph_state = {}
engine = create_engine(settings.database_url)


@asynccontextmanager
async def lifespan(app: FastAPI):
    print("Loading road graph and risk scores into memory...")
    G = load_surat_graph()
    risk_index = RiskIndex(G)
    risk_index.load(load_risk_lookup(engine))
    graph_state["G"] = G

    print("Building route search...")
    graph_state["search"] = RouteSearch(G)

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
    allow_origins=[origin.strip() for origin in settings.cors_origins.split(",") if origin.strip()],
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


def nearest_junction(lat, lon, which):
    node = graph_state["search"].nearest_node(lat, lon)
    at = graph_state["G"].nodes[node]
    if math.hypot(*metres_from(lat, lon, at["y"], at["x"])) > MAX_SNAP_M:
        raise HTTPException(422, f"Your {which} is outside the area we cover. SafeSaathi only has roads in and around Surat.")
    return node


@app.post("/route", response_model=RouteResponse)
def get_route(req: RouteRequest):
    G = graph_state["G"]
    search = graph_state["search"]
    bucket = req.time_bucket or current_bucket()
    if bucket not in TIME_BUCKETS:
        raise HTTPException(400, f"time_bucket must be one of {TIME_BUCKETS}")

    orig_node = nearest_junction(req.origin_lat, req.origin_lon, "start")
    dest_node = nearest_junction(req.dest_lat, req.dest_lon, "destination")

    candidates = search.find_routes(orig_node, dest_node, bucket)
    if not candidates:
        raise HTTPException(404, "No route found between these points")

    # One to three routes: only those that genuinely differ in risk
    variants = [
        RouteVariant(
            label=label,
            distance_m=round(c["distance_m"]),
            eta_minutes=round(c["time_s"] / 60, 1),
            risk_score=round(c["risk_score"], 2),
            safety_pct=safety_percent(c["distance_m"], c["risk_score"]),
            path=path_geometry(G, c["path"]),
            steps=build_steps(G, c["path"], bucket),
        )
        for label, c in choose_routes(candidates).items()
    ]

    return RouteResponse(variants=variants)


@app.post("/route/progress", response_model=ProgressResponse)
def get_progress(req: ProgressRequest):
    """
    Where someone is along a route from POST /route. Public, like /route, so a
    position never has to arrive with an identity. A POST, so it stays out of
    the access log.
    """
    return route_progress(req.path, req.steps, req.fixes, req.along_m)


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
        **reporter_fields(user),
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
