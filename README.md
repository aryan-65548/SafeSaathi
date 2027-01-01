<div align="center">

# SafeSaathi

**An AI-powered safety companion that helps you get where you're going — the safe way.**

Risk-aware routing · Incident reporting · Legal aid chatbot · Live safety heatmaps

[![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](#)
[![FastAPI](https://img.shields.io/badge/FastAPI-microservices-009688?logo=fastapi&logoColor=white)](#)
[![Next.js](https://img.shields.io/badge/Next.js-16-000000?logo=nextdotjs&logoColor=white)](#)
[![PostGIS](https://img.shields.io/badge/PostGIS-16-336791?logo=postgresql&logoColor=white)](#)
[![Redis](https://img.shields.io/badge/Redis-7-DC382D?logo=redis&logoColor=white)](#)

</div>

![The map page comparing three routes through Surat: the safest has less risk but is longer than the shortest](docs/screenshots/map.webp)

---

## What is this?

Most map apps answer one question: *what's the fastest way there?*

SafeSaathi asks a second one: *what's the way there that won't get you hurt?*

It's a safety-first platform built around **independent services**, each doing one job well — plotting risk-aware routes, letting people report incidents anonymously, answering legal questions about personal safety, and visualizing danger zones on a live map.

> Currently calibrated for **Surat, Gujarat** (the routing graph is a real OSM road network of the city), but the architecture is city-agnostic.

> **The incident data is synthetic.** `seed_incidents.py` generates it around hand-picked hotspots, because no public street-level dataset was available. Safety ratings show how the system behaves, not how safe real streets are. Please don't use it to make real safety decisions.

---

## Core Features

| Feature | What it actually does |
|---|---|
| **Risk-aware routing** | Returns up to 3 routes — *Shortest*, *In between*, *Safest* — from a live risk-scored road graph, and only shows the ones that genuinely differ |
| **Incident reporting** | Citizens report what happened, where and when. Phone numbers, emails, plates and common name/address phrases are redacted, and others only see a rough place and hour. One vote per person |
| **Trust scoring** | One person can't fake a danger zone: reports count more when independent people confirm them, and less when they are repeated, disputed or from brand-new accounts |
| **Vidhi, the legal assistant** | Named after the word for "law" in Hindi and Gujarati. Finds the Indian laws that fit a situation, explains them in plain words and shows the exact wording. Urgent messages get helpline numbers first |
| **Live risk heatmap** | City-wide danger zones scored on an H3 hexagon grid, pushed to the frontend in real time over WebSockets |
| **SOS** | One tap to call 112 or open a WhatsApp message to your guardian with your location. It doesn't contact anyone automatically |
| **Auth** | JWT auth with rotating refresh tokens, password reset by emailed OTP, account lockout, and rate limiting on auth endpoints |

---

## Screenshots

| Dashboard | Legal help |
|---|---|
| ![Dashboard with a route planner, emergency contact and latest reports](docs/screenshots/dashboard.webp) | ![A question about stalking, answered with the laws that may apply](docs/screenshots/legal.webp) |

<p align="center">
  <img src="docs/screenshots/map-phone.webp" width="300" alt="Route comparison on a phone">
  &nbsp;&nbsp;
  <img src="docs/screenshots/sos-phone.webp" width="300" alt="SOS screen on a phone, with Call 112 first">
</p>

Every person, report and incident shown is made up.

---

## System Architecture

```mermaid
flowchart TB
    subgraph Client["Client"]
        FE["Next.js Frontend<br/>(MapLibre maps, live heatmap, route UI)"]
    end

    subgraph Services["Microservices (FastAPI)"]
        GW["api-gateway<br/>login · JWT · OTP · rate limiting"]
        RE["routing-engine<br/>risk-aware pathfinding"]
        RS["reporting-service<br/>incidents + PII redaction"]
        LA["legal-ai-service<br/>RAG legal chatbot"]
        HD["harassment-detection<br/>text classifier, in progress"]
    end

    subgraph Data["Data layer"]
        PG[("PostgreSQL + PostGIS<br/>users, incidents, risk cells")]
        RD[("Redis<br/>incident stream · pub/sub · rate-limit counters")]
        GRAPH[["surat_drive.graphml<br/>in-memory road network"]]
    end

    subgraph Async["Background"]
        WORKER["incident_worker.py<br/>saves reports, updates nearby risk"]
    end

    FE -->|log in, get JWT| GW
    FE -->|routes, no login needed| RE
    FE -->|requests with JWT| RS
    FE -->|requests with JWT| LA

    GW --> PG
    GW -->|rate-limit counters| RD

    RE -->|loads once at startup| GRAPH
    RE -->|risk_cells table| PG
    RE <-->|/ws/heatmap live updates| FE
    RE -->|xadd incident_reports| RD

    RS --> PG
    RS -->|publishes new incidents| RD
    LA -->|rate-limit counters| RD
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

Despite its name, `api-gateway` only handles accounts and login today. The browser calls each service directly, and each one checks the JWT itself wherever a login is required. Routes and the heatmap are public; incident reports and the legal assistant need a login.

`harassment-detection` is still in progress: it runs on its own, but the app has no page for it yet.

**The loop that makes this "live":** someone reports an incident → it lands in a Redis stream → a background worker recomputes risk scores nearby → the new scores are pushed back out over `/ws/heatmap` → every user's map updates without a refresh, and the *next* route request already reflects the new danger zone.

**Reports can't get lost on the way.** Each report is saved together with an outbox message in one transaction, then sent to Redis. If Redis is down, the message waits in Postgres and is retried.

The worker is safe to crash: failed messages are retried, a retried report is never counted twice, and reports that can't be processed move to the `incident_reports_dead` stream. The routing engine reloads all scores whenever its Redis connection comes back, so it doesn't stay out of date after a dropped connection.

---

## The Routing Engine — How It Actually Thinks

Here's the thing about "avoid the dangerous street" — it's not a single number you can just minimize. Distance and safety pull in opposite directions, and there's no one "correct" trade-off between them. So instead of computing *one* clever route, SafeSaathi computes a whole **spread of routes** and then picks the best of each type.

### The plain-English version

Imagine you send out **10 scouts** to find a way across the city, and you give each one a different personality:

- **Scout #1** doesn't care about danger at all — just find the shortest way.
- **Scout #2** is a little cautious — will take a small detour to dodge an obviously bad street.
- **Scouts #3 through #9** get progressively more careful, willing to trade more and more distance for less and less risk.
- **Scout #10** is really scared — will go a long way around if it shaves off real danger.

Each scout finds the *best possible* route for its own personality. Often several come back with the same one, which is useful to know: it means there's no better trade-off to be had there.

From what they bring back, SafeSaathi shows you one to three routes:

| Route shown | How it's chosen |
|---|---|
| **Fastest** | The shortest route |
| **Balanced** | The best value: the most safety gained for the least detour, adding no more than **40% extra distance** |
| **Safest** | The least risky route that adds no more than **100% extra distance** (i.e. up to double) |

Those distance caps matter — without them, "safest" could mean a 45-minute detour to shave off one dark alley. Capping by a *ratio* of the fastest route (not a fixed number of km) keeps this sane whether the trip is 500m or 15km.

Balanced and Safest only appear when they cut risk by a meaningful amount (at least 5% of the Fastest route's risk). If nothing is meaningfully safer, you see one route and the app says so, instead of showing the same route under three names.

### The technical version, for the curious

| Step | Where | What happens |
|---|---|---|
| 1. Prepare the graph | `RouteSearch` | At startup, the road network becomes a SciPy sparse matrix, plus a k-d tree for finding the nearest junction. Roads cut off from the main network are never used as a start or end point |
| 2. Generate candidates | `find_routes()` | Runs Dijkstra 10 times with edge cost `length × (1 + w · risk)`, where `w` climbs from 0 to 300. Current risk scores are read on every request, so live updates need no rebuild |
| 3. Measure each candidate | `path_stats()` | Sums distance, travel time (from an assumed speed per road type), and **risk exposure**: risk × kilometres |
| 4. Choose what to show | `choose_routes()` | The rules in the table above |
| 5. Convert risk → a % you understand | `safety_percent()` | 100% means no known risk; 0% means maximum-risk road the whole way |

**Why risk × distance?** OpenStreetMap splits a road at every junction, so a 1 km street might be one segment or twenty. The first version added up risk *per segment*, which quietly turned "safest" into "fewest junctions": on 22 of 50 benchmark trips, its Safest route carried more risk than its Fastest.

### Benchmark

`scripts/benchmark_routes.py` compares the current search with that first version on the same 50 random trips across Surat (92,311 junctions, 221,119 road segments, 3,000 synthetic incidents):

| | Original | Now |
|---|---|---|
| Time per request, median | 2.19 s | **0.24 s** |
| Time per request, 95th percentile | 4.52 s | **0.29 s** |
| Risk avoided by Safest vs Fastest | 12% | **58%** |
| Extra distance for Safest | 40% | **21%** |
| Safest riskier than Fastest | 22 of 50 | **0 of 50** |
| Trips showing the same route twice | 43 of 50 | **0 of 50** |

Times were measured on an Apple Silicon Mac and leave out network time. To run it yourself (no database needed, takes a few minutes):

```bash
cd services/routing-engine
python scripts/benchmark_routes.py
```

### Where risk scores come from

A separate offline job (`score_risk_kde.py`) runs a **kernel-density estimate** over historical incident reports: each incident contributes a Gaussian bump (500m bandwidth) to nearby H3 hex cells, weighted by severity and decayed with a 180-day half-life so old incidents fade out. Incidents are also time-bucketed (`day` / `evening` / `night`), with a bucket still picking up 40% weight from incidents reported in the *other* buckets — so a single well-lit street at 3pm isn't scored as if it's equally safe at 11pm.

### Why one person can't fake a danger zone

Every live report's severity is multiplied by a trust score from 0 to 1 (`app/trust.py`):

| Signal | Effect |
|---|---|
| One unconfirmed report | Counts half; a quarter from an account under 3 days old |
| Another established person reports within 500 m and 14 days | Halves the remaining doubt, for both reports |
| The same person reports the same place again | Each repeat counts a quarter of the one before |
| Votes from established accounts | Upvotes add a little trust; downvotes remove some, but never more than three quarters, so a group can't silence a real report |

Thirty reports of one spot by one person used to count as 30. Now they count as 0.67. To notice repeats, the worker keeps a keyed hash of the reporter's ID and erases it after 30 days. SOS alerts go through the same scoring.

### Scaling

Scores are then scaled from 0 to 1, where 1 is the 95th percentile of cells with meaningful risk. The road network reaches far beyond the city, so near-zero countryside cells are left out: counting them once pushed about a third of the city's roads to maximum risk.

```mermaid
sequenceDiagram
    participant U as User
    participant FE as Frontend
    participant RE as routing-engine
    participant G as Road Graph (in memory)

    U->>FE: "Get me from A to B"
    FE->>RE: POST /route
    RE->>G: find nearest junctions
    RE->>G: run 10× Dijkstra (rising risk weight)
    RE->>RE: drop duplicates, measure distance and risk exposure
    RE->>RE: choose the routes that genuinely differ
    RE-->>FE: 1 to 3 routes + turn-by-turn risk labels
    FE-->>U: shows them on the map
```

### Following a route

The browser owns the GPS: it asks for permission, only once you find routes from "My location" or tap "Get started", and shows your position. The server can't reach a device's GPS, so the browser posts its last few readings to `/route/progress` with the route and the progress confirmed so far. The routing engine matches them to the route and answers with the next turn and what is left.

- **One bad reading changes nothing.** Passing a turn, leaving the route and arriving all need two readings that agree. Readings over 30 seconds old or less accurate than 60 m are ignored.
- **Positions aren't kept.** They are never stored or logged, and are sent without the login token.
- **It works without GPS.** You can step through the same directions by hand.
- **What it doesn't do:** live traffic, voice guidance or automatic rerouting. If you leave the route, a button finds a new one from where you are. Browsers only share a location with `https` pages or `localhost`.

---

## How Vidhi, the legal assistant, avoids making things up

- **The laws are quotes.** The 26 sections in `app/laws.py` were checked against the published Acts, and use the 2023 criminal codes with the old IPC numbers alongside.
- **Urgent messages skip the AI.** Fixed rules spot danger and self-harm, and answer at once with 112, 181 or 14416.
- **It can say "I don't know".** Unrelated questions get no law instead of the least bad match.
- **AI answers are checked.** If a reply names a section it wasn't given, or Groq is down, a plain answer built from the law itself is used.

Measured on 19 questions written after the search was designed (`tests/questions.py`):

| | Before | Now |
|---|---|---|
| Right law in the top 3 | 6 of 13 | 12 of 13 |
| Unrelated questions refused | 0 of 6 | 6 of 6 |

One of the 12 was fixed after this test exposed a parsing bug. It is a small set written by the developers, so treat it as a regression check rather than proof of accuracy. The assistant gives general information, not legal advice.

---

## Tech Stack

| Layer | Technology |
|---|---|
| Frontend | Next.js 16, React 19, Tailwind CSS, MapLibre GL with OpenFreeMap vector tiles, H3 risk map |
| Backend services | FastAPI (Python), SQLAlchemy, Alembic migrations |
| Routing / graph | SciPy sparse-graph Dijkstra, `osmnx`, real OSM graph (`surat_drive.graphml`) |
| Spatial indexing | Uber H3 hexagonal grid (resolutions 7 & 8) |
| Risk modeling | NumPy-based kernel density estimation |
| Legal RAG | `sentence-transformers` (MiniLM), hybrid dense + sparse retrieval |
| Harassment NLP | Groq-hosted LLM (`GROQ_MODEL`), with an offline regex fallback |
| Database | PostgreSQL + PostGIS |
| Cache / streams | Redis (Streams for incident ingestion, Pub/Sub for live heatmap pushes) |
| Auth | JWT access + rotating refresh tokens, OTP password reset by email |

---

## Project Structure

```
SafeSaathi/
├── frontend/                    # Next.js app — maps, routing UI, dashboard
├── infra/
│   └── docker-compose.yml       # Postgres (PostGIS) + Redis
└── services/
    ├── api-gateway/             # Accounts, login, JWT, OTP, rate limiting
    ├── routing-engine/          # Risk-aware pathfinding (core service)
    │   ├── app/                 # FastAPI app: routing.py, risk_lookup.py, heatmap.py
    │   ├── scripts/             # OSM ingestion, KDE risk scoring, incident worker, benchmark
    │   ├── tests/               # Route search and live-update tests
    │   └── data/                # surat_drive.graphml (city road network)
    ├── reporting-service/       # Incident reports, PII redaction, voting, outbox, PDF export
    ├── legal-ai-service/        # Hybrid-retrieval legal chatbot
    └── harassment-detection/    # Text classifier for harassment (in progress)
```

---

## API Reference (high level)

| Service | Endpoint | Purpose |
|---|---|---|
| api-gateway | `POST /auth/signup`, `/auth/login`, `/auth/refresh` | Account creation & JWT issuance |
| api-gateway | `GET /auth/me`, `PUT /auth/profile` | Profile and guardian details |
| api-gateway | `POST /auth/forgot-password`, `/auth/reset-password` | Password recovery with hashed, attempt-limited codes |
| routing-engine | `POST /route` | Get one to three routes: Fastest, Balanced, Safest |
| routing-engine | `POST /route/progress` | Next turn and distance left on a chosen route, from the browser's GPS. Stores nothing |
| routing-engine | `GET /heatmap` | H3-hexagon risk GeoJSON for a bounding box |
| routing-engine | `WS /ws/heatmap` | Live-push risk updates |
| routing-engine | `POST /incidents/report` | Queue an incident for risk rescoring (login required) |
| reporting-service | `POST /incidents/report`, `GET /incidents` | Submit reports; list them with `limit`, `before` and `category` |
| reporting-service | `POST /incidents/{id}/upvote`, `/downvote` | Community voting, one vote per person |
| reporting-service | `GET /incidents/{id}/pdf` | Export an incident report as PDF |
| legal-ai-service | `POST /legal/chat` | Ask a safety-law question |
| harassment-detection | `POST /harassment/analyze` | Classify a message for harassment/toxicity |

---

## Getting Started

**1. Configure.** All services share one `.env` in the project root:

```bash
cp .env.example .env
```

Set `DATABASE_URL=postgresql://safesaathi:localdevpassword@localhost:5433/safesaathi`, `REDIS_URL=redis://localhost:6380`, and a long random `JWT_SECRET` (`openssl rand -base64 48`). A Groq API key is optional: without one, the legal assistant and harassment detection use simpler offline fallbacks.

Without `SMTP_USER` and `SMTP_PASSWORD`, password reset codes are printed in the gateway's terminal while `ENV=development`. When deploying, set `ENV=production` and put your website's address in `CORS_ORIGINS`.

**2. Start Postgres and Redis:**

```bash
docker compose -f infra/docker-compose.yml up -d --wait   # returns once both are ready
```

**3. Set up the routing engine** (once):

```bash
cd services/routing-engine
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
python scripts/ingest_osm.py       # load Surat's roads from OpenStreetMap
python scripts/seed_incidents.py   # generate synthetic incidents
python scripts/score_risk_kde.py   # turn them into risk scores
```

**4. Run it,** with the worker in a second terminal (same folder and venv):

```bash
uvicorn app.main:app --reload --port 8001
python scripts/incident_worker.py   # applies new reports to the live risk map
```

**5. Start the other services.** Each needs its own venv and `pip install -r requirements.txt`, then `uvicorn app.main:app --reload --port <port>` from its folder:

| Service | Port | First run |
|---|---|---|
| api-gateway | 8002 | `alembic upgrade head` |
| reporting-service | 8003 | `alembic upgrade head` |
| legal-ai-service | 8004 | — |
| harassment-detection | 8005 | — |

**6. Start the frontend** at http://localhost:3000:

```bash
cd frontend
npm ci
npm run dev
```

### Running the tests

The api-gateway tests, the reporting service's API tests and the routing engine's live-update tests need a Postgres and a Redis. The legal assistant's tests need neither, apart from one rate limit test that needs Redis. They work in a temporary schema and only touch their own Redis keys.

```bash
cd services/routing-engine   # or services/api-gateway, services/reporting-service, services/legal-ai-service
pip install -r requirements-dev.txt
TEST_DATABASE_URL=postgresql://user:password@localhost:5432/dbname TEST_REDIS_URL=redis://localhost:6379 pytest
```

Without those two variables, the tests that need a database are skipped and the route search tests still run.

---

## Roadmap

- [ ] Push routing-engine's graph loader beyond a single hardcoded city
- [ ] Move `incident_worker.py` from a manual script to a supervised background process
- [x] Add automated tests around the live risk-update pipeline
- [x] Measure risk by distance and benchmark the route search
- [ ] Replace synthetic incidents with real signals (street lighting, open shops, public crime data)
- [ ] Walking routes (the current road network is for driving)
- [ ] NGO-facing dashboard for aggregated incident trends

---

## Contributing

Issues and PRs welcome. If you're touching `routing-engine`, read `app/routing.py` first — the risk weights and route-choice rules are the heart of the whole product, and small changes there have outsized effects on route quality. Run `scripts/benchmark_routes.py` before and after.
