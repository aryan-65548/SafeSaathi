<div align="center">

# SafeSaathi

**An AI-powered safety companion that helps you get where you're going — the safe way.**

Risk-aware routing · Incident reporting · Legal aid chatbot · Harassment detection · Live safety heatmaps

[![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](#)
[![FastAPI](https://img.shields.io/badge/FastAPI-microservices-009688?logo=fastapi&logoColor=white)](#)
[![Next.js](https://img.shields.io/badge/Next.js-16-000000?logo=nextdotjs&logoColor=white)](#)
[![PostGIS](https://img.shields.io/badge/PostGIS-16-336791?logo=postgresql&logoColor=white)](#)
[![Redis](https://img.shields.io/badge/Redis-7-DC382D?logo=redis&logoColor=white)](#)

</div>

---

## What is this?

Most map apps answer one question: *what's the fastest way there?*

SafeSaathi asks a second one: *what's the way there that won't get you hurt?*

It's a safety-first platform built around **five independent services**, each doing one job well — plotting risk-aware routes, letting people report incidents anonymously, answering legal questions about personal safety, flagging harassment in messages, and visualizing danger zones on a live map.

> Currently calibrated for **Surat, Gujarat** (the routing graph is a real OSM road network of the city), but the architecture is city-agnostic.

---

## Core Features

| Feature | What it actually does |
|---|---|
| **Risk-aware routing** | Returns 3 routes — *Fastest*, *Balanced*, *Safest* — computed against a live risk-scored road graph, not just distance |
| **Incident reporting** | Citizens report incidents (with PII auto-redaction); reports are geo-tagged, categorized, and upvoted/downvoted by the community |
| **Legal aid assistant** | A RAG-based chatbot that retrieves relevant legal provisions (hybrid dense + keyword search) and answers safety-law questions |
| **Harassment detection** | Classifies chat/text messages for sexual harassment, threats, stalking, doxxing — via LLM with a regex-based offline fallback |
| **Live risk heatmap** | City-wide danger zones rendered as H3 hexagons, pushed to the frontend in real time over WebSockets |
| **Auth & gateway** | JWT-based auth, OTP email verification, password reset, and per-route rate limiting sit in front of everything |

---

## System Architecture

```mermaid
flowchart TB
    subgraph Client["Client"]
        FE["Next.js Frontend<br/>(Leaflet maps, live heatmap, route UI)"]
    end

    subgraph Gateway["Edge"]
        GW["api-gateway<br/>JWT auth · OTP · rate limiting"]
    end

    subgraph Services["Microservices (FastAPI)"]
        RE["routing-engine<br/>risk-aware pathfinding"]
        RS["reporting-service<br/>incidents + PII redaction"]
        LA["legal-ai-service<br/>RAG legal chatbot"]
        HD["harassment-detection<br/>text classifier"]
    end

    subgraph Data["Data layer"]
        PG[("PostgreSQL + PostGIS<br/>users, incidents, risk cells, legal docs")]
        RD[("Redis<br/>incident stream · pub/sub · rate-limit counters")]
        GRAPH[["surat_drive.graphml<br/>in-memory road network"]]
    end

    subgraph Async["Background"]
        WORKER["incident_worker.py<br/>saves reports, updates nearby risk"]
    end

    FE -->|HTTPS| GW
    GW --> RE
    GW --> RS
    GW --> LA
    GW --> HD

    RE -->|loads once at startup| GRAPH
    RE -->|risk_cells table| PG
    RE <-->|/ws/heatmap live updates| FE
    RE -->|xadd incident_reports| RD

    RS --> PG
    RS -->|publishes new incidents| RD
    LA --> PG
    HD -->|LLM call, or local regex fallback| HD

    RD -->|xreadgroup| WORKER
    WORKER -->|incident + risk scores, one transaction| PG
    WORKER -->|publish heatmap_updates| RD
    RD -->|pubsub| RE

    style RE fill:#fee2e2,stroke:#dc2626
    style GW fill:#dbeafe,stroke:#2563eb
    style PG fill:#e0e7ff,stroke:#4f46e5
    style RD fill:#fee2e2,stroke:#dc2626
```

**The loop that makes this "live":** someone reports an incident → it lands in a Redis stream → a background worker recomputes risk scores nearby → the new scores are pushed back out over `/ws/heatmap` → every user's map updates without a refresh, and the *next* route request already reflects the new danger zone.

The worker is safe to crash: failed messages are retried, a retried report is never counted twice, and reports that can't be processed move to the `incident_reports_dead` stream. The routing engine reloads all scores whenever its Redis connection comes back, so it doesn't stay out of date after a dropped connection.

---

## The Routing Engine — How It Actually Thinks

Here's the thing about "avoid the dangerous street" — it's not a single number you can just minimize. Distance and safety pull in opposite directions, and there's no one "correct" trade-off between them. So instead of computing *one* clever route, SafeSaathi computes a whole **spread of routes** and then picks the best of each type.

### The plain-English version

Imagine you send out **8 scouts** to find a way across the city, and you give each one a different personality:

- **Scout #1** doesn't care about danger at all — just find the fastest way.
- **Scout #2** is a little cautious — will take a small detour to dodge an obviously bad street.
- **Scout #3 through #7** get progressively more paranoid, willing to trade more and more distance for less and less risk.
- **Scout #8** is borderline scared — will go a long way around if it shaves off real danger.

Every time a scout finds a route, SafeSaathi "burns the bridge" a little — it makes the streets that route used slightly less attractive for the next scout. That way scout #4 doesn't just repeat scout #3's path with a tiny tweak; it's forced to actually explore a *different* part of the map. After all 8 scouts report back (plus one extra specialist sent purely to hunt for the single safest path, in case none of the 8 stumbled on it), SafeSaathi has a pool of genuinely different routes — not near-duplicates.

From that pool, it picks three to actually show you:

| Route shown | How it's chosen |
|---|---|
| **Fastest** | The shortest-distance route in the pool, full stop |
| **Balanced** | The *safest* route among those that add no more than **40% extra distance** over Fastest |
| **Safest** | The *safest* route among those that add no more than **100% extra distance** (i.e. up to double) over Fastest |

Those distance caps matter — without them, "safest" could mean a 45-minute detour to shave off one dark alley. Capping by a *ratio* of the fastest route (not a fixed number of km) keeps this sane whether the trip is 500m or 15km.

### The technical version, for the curious

| Step | Function | What happens |
|---|---|---|
| 1. Collapse the graph | `build_simple_graph()` | The OSM road graph has parallel edges (divided highways etc.); collapsed to a simple graph so `networkx` pathfinding can run |
| 2. Generate candidates | `k_diverse_routes()` | Runs Dijkstra 8 times with edge weight `length + β · risk`, where β climbs `[0, 200, 500, 1000, 2000, 4000, 8000, 15000]`. After each run, edges used get a **3× weight penalty** for the next run, forcing spatial diversity |
| 3. Guarantee a true safe route | `safest_single_route()` | One dedicated run at a fixed high β, added to the pool if it isn't already there — insurance against the diversified search missing the genuinely safest path |
| 4. Score each candidate | `path_stats()` | Sums real distance, real travel time (from OSM road-class speed limits), and cumulative risk along the path |
| 5. Select 3 tiers | ratio-capped `min()` over `risk_score` | As described above — 1.4× and 2.0× distance caps for Balanced/Safest |
| 6. Convert risk → a % you understand | `calibrate_risk_ceiling()` | At startup, samples 150 random trips city-wide, takes their risk-per-km, and uses the **85th percentile** as a reference ceiling. Every route's `risk-per-km / ceiling` becomes a 0–100% "safety score" that means the same thing regardless of trip length |

**Where does "risk" itself come from?** A separate offline job (`score_risk_kde.py`) runs a **kernel-density estimate** over historical incident reports: each incident contributes a Gaussian bump (500m bandwidth) to nearby H3 hex cells, weighted by severity and decayed with a 180-day half-life so old incidents fade out. Incidents are also time-bucketed (`day` / `evening` / `night`), with a bucket still picking up 40% weight from incidents reported in the *other* buckets — so a single well-lit street at 3pm isn't scored as if it's equally safe at 11pm.

```mermaid
sequenceDiagram
    participant U as User
    participant FE as Frontend
    participant RE as routing-engine
    participant G as Road Graph (in memory)

    U->>FE: "Get me from A to B"
    FE->>RE: POST /route
    RE->>G: run 8× Dijkstra (rising risk-aversion β)
    RE->>G: run 1× dedicated "safest" search
    RE->>RE: dedupe + score candidates
    RE->>RE: pick Fastest / Balanced / Safest (ratio-capped)
    RE-->>FE: 3 route variants + turn-by-turn risk labels
    FE-->>U: shows all 3 on the map
```

---

## Tech Stack

| Layer | Technology |
|---|---|
| Frontend | Next.js 16, React 19, Tailwind CSS, Leaflet / react-leaflet, `leaflet.heat` |
| Backend services | FastAPI (Python), SQLAlchemy, Alembic migrations |
| Routing / graph | `networkx`, `osmnx`, real OSM graph (`surat_drive.graphml`) |
| Spatial indexing | Uber H3 hexagonal grid (resolutions 7 & 8) |
| Risk modeling | NumPy-based kernel density estimation |
| Legal RAG | `sentence-transformers` (MiniLM), hybrid dense + sparse retrieval |
| Harassment NLP | Groq-hosted LLaMA 3.3-70B, with an offline regex fallback |
| Database | PostgreSQL + PostGIS |
| Cache / streams | Redis (Streams for incident ingestion, Pub/Sub for live heatmap pushes) |
| Auth | JWT access + refresh tokens, OTP email verification |

---

## Project Structure

```
SafeSaathi/
├── frontend/                    # Next.js app — maps, routing UI, dashboard
├── infra/
│   └── docker-compose.yml       # Postgres (PostGIS) + Redis
└── services/
    ├── api-gateway/             # Auth, OTP, JWT, rate limiting — the front door
    ├── routing-engine/          # Risk-aware pathfinding (core service)
    │   ├── app/                 # FastAPI app: routing.py, risk_lookup.py, heatmap.py
    │   ├── scripts/             # OSM ingestion, KDE risk scoring, incident worker
    │   └── data/                # surat_drive.graphml (city road network)
    ├── reporting-service/       # Incident reports, PII redaction, upvotes, PDF export
    ├── legal-ai-service/        # Hybrid-retrieval legal chatbot
    └── harassment-detection/    # Text classifier for harassment/toxicity
```

---

## API Reference (high level)

| Service | Endpoint | Purpose |
|---|---|---|
| api-gateway | `POST /signup`, `/login`, `/refresh` | Account creation & JWT issuance |
| api-gateway | `POST /forgot-password`, `/reset-password` | Rate-limited password recovery |
| routing-engine | `POST /route` | Get Fastest / Balanced / Safest routes |
| routing-engine | `GET /heatmap` | H3-hexagon risk GeoJSON for a bounding box |
| routing-engine | `WS /ws/heatmap` | Live-push risk updates |
| routing-engine | `POST /incidents/report` | Queue an incident for risk rescoring |
| reporting-service | `POST /incidents/report`, `GET /incidents` | Full incident CRUD + community voting |
| reporting-service | `GET /incidents/{id}/pdf` | Export an incident report as PDF |
| legal-ai-service | `POST /legal/chat` | Ask a safety-law question |
| harassment-detection | `POST /harassment/analyze` | Classify a message for harassment/toxicity |

---

## Getting Started

```bash
# 1. Spin up Postgres + Redis
docker compose -f infra/docker-compose.yml up -d

# 2. Start the routing engine
cd services/routing-engine
source .venv/bin/activate
alembic upgrade head
uvicorn app.main:app --reload --port 8001

# In a second terminal (same folder and venv): apply new reports to the live risk map
python scripts/incident_worker.py

# 3. (repeat similarly for api-gateway, reporting-service, legal-ai-service, harassment-detection)

# 4. Start the frontend
cd frontend
npm install
npm run dev
```

Copy `.env.example` to `.env` in each service and fill in your database URL, Redis URL, and (for harassment-detection) a Groq API key.

### Running the tests

The live-loop tests need a Postgres and a Redis. They work in a temporary schema and uniquely named Redis keys.

```bash
cd services/routing-engine
pip install -r requirements-dev.txt
TEST_DATABASE_URL=postgresql://user:password@localhost:5432/dbname TEST_REDIS_URL=redis://localhost:6379 pytest
```

---

## Roadmap

- [ ] Push routing-engine's graph loader beyond a single hardcoded city
- [ ] Move `incident_worker.py` from a manual script to a supervised background process
- [x] Add automated tests around the live risk-update pipeline
- [ ] NGO-facing dashboard for aggregated incident trends

---

## Contributing

Issues and PRs welcome. If you're touching `routing-engine`, read `app/routing.py` first — the β-progression and ratio-capping logic is the heart of the whole product, and small changes there have outsized effects on route quality.
