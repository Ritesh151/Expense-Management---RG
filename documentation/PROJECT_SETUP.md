# Project Setup Guide

## Architecture Overview
The repository is organized into independent `frontend/`, `backend/`, `infrastructure/`, and `documentation/` directories orchestrated at the root by `docker-compose.yml`.

## Initial Setup Steps

### 1. Clone and Prepare Environment Files
```bash
cp .env.example .env
cp frontend/.env.example frontend/.env.local
cp backend/.env.example backend/.env
```

### 2. Frontend Dependencies
```bash
cd frontend
npm ci
```

### 3. Backend Virtual Environment
```bash
cd backend
python -m venv .venv
# Activate the virtual environment, then:
pip install -e ".[dev]"
```

### 4. Verify Tooling
- **TypeScript:** `npx tsc --noEmit` in `frontend/`
- **ESLint:** `npm run lint` in `frontend/`
- **Ruff:** `ruff check .` in `backend/`
- **Mypy:** `mypy app` in `backend/`
- **Pytest:** `pytest` in `backend/`
