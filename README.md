# Expense Manager

A modern, minimal, and secure personal expense management application built with **Next.js (App Router)**, **FastAPI**, and **MongoDB**.

> **Current Status:** Phase 2 (Project Initialization & Infrastructure) complete. Core runtime, Docker Compose stack, health endpoints, and development tooling are configured.

---

## Prerequisites

- **Node.js** 22+ and **npm** 10+
- **Python** 3.12+
- **Docker** & **Docker Compose** v2+ (recommended for full-stack local execution)

---

## Installation & Environment Configuration

1. **Root Docker Environment**
   ```bash
   cp .env.example .env
   ```
   Update `MONGO_ROOT_PASSWORD` in `.env` with a strong password before starting Docker Compose.

2. **Frontend Environment (for non-Docker local runs)**
   ```bash
   cp frontend/.env.example frontend/.env.local
   ```

3. **Backend Environment (for non-Docker local runs)**
   ```bash
   cp backend/.env.example backend/.env
   ```

---

## Running with Docker Compose (Recommended)

Build and start MongoDB, FastAPI backend, and Next.js frontend:

```bash
docker compose up --build -d
```

Verify running services and health:
- Frontend: http://localhost:3000
- Backend API Docs (dev): http://localhost:8000/docs
- Backend Liveness: `curl http://localhost:8000/health`
- Database Readiness: `curl http://localhost:8000/health/database`

Stop services (preserving MongoDB volume):
```bash
docker compose down
```

---

## Local Development (Without Docker for App Processes)

### Running Frontend
```bash
cd frontend
npm ci
npm run dev
```

### Running Backend
```bash
cd backend
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -e ".[dev]"
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

---

## Running Tests & Quality Checks

### Frontend
```bash
cd frontend
npx tsc --noEmit
npm run lint
npm run build
```

### Backend
```bash
cd backend
ruff check .
ruff format --check .
mypy app
pytest
```

---

## Troubleshooting

- **MongoDB health check failing in Docker:** Ensure `.env` exists at the repository root with `MONGO_ROOT_USERNAME` and `MONGO_ROOT_PASSWORD` set, then run `docker compose logs mongodb`.
- **PowerShell `npm` script execution error on Windows:** Run `npm.cmd` instead of `npm`, or configure PowerShell execution policy for `CurrentUser`.
- **Port 3000 or 8000 already in use:** Stop conflicting local processes before running `docker compose up`.

---

## Documentation

- [Project Setup](documentation/PROJECT_SETUP.md)
- [Environment Variables](documentation/ENVIRONMENT_VARIABLES.md)
- [Docker Guide](documentation/DOCKER_GUIDE.md)
- [Development Guide](documentation/DEVELOPMENT_GUIDE.md)
