# Docker Guide

## Services
1. **`mongodb` (`mongo:7.0`)**:
   - Persistent named volume: `expense_manager_mongo_data` (`/data/db`).
   - Not exposed on host ports (`expose: 27017` only on internal `expense_network`).
   - Healthcheck runs `mongosh` `ping` with admin credentials.
2. **`backend` (`./backend/Dockerfile`)**:
   - Multi-stage `python:3.12-slim` image running as non-root `appuser`.
   - Waits for `mongodb` `service_healthy`.
   - Healthcheck polls `GET http://localhost:8000/health/database`.
3. **`frontend` (`./frontend/Dockerfile`)**:
   - Multi-stage `node:22-alpine` standalone Next.js build running as non-root `nextjs`.
   - Waits for `backend` `service_healthy`.

## Common Commands

```bash
# Start full stack
docker compose up --build -d

# Check container status & health
docker compose ps

# View logs
docker compose logs -f backend
docker compose logs -f frontend
docker compose logs -f mongodb

# Stop containers (keep data)
docker compose down

# Stop containers AND delete database volume (destructive)
docker compose down -v
```
