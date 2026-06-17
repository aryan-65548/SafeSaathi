# SafeSaathi

AI-assisted personal safety platform — risk-aware routing, incident reporting,
legal aid assistant, harassment detection, NGO dashboard.

## Services
- `services/routing-engine` — risk-aware pathfinding (active)
- `services/reporting-service` — incident reporting + NLP (planned)
- `services/legal-ai-service` — legal aid RAG assistant (planned)
- `services/harassment-detection` — workplace/online harassment classifier (planned)
- `services/api-gateway` — auth, rate limiting, routing (planned)

## Local dev
docker compose -f infra/docker-compose.yml up -d
cd services/routing-engine && source .venv/bin/activate && uvicorn app.main:app --reload --port 8001