# Environment Variables Reference

> **Security Rule:** Never commit `.env`, `.env.local`, or any file containing real credentials. Only `.env.example` templates are tracked in Git.

## Root (`docker-compose.yml`)

| Variable | Required | Default | Description |
| :--- | :--- | :--- | :--- |
| `MONGO_ROOT_USERNAME` | Yes | — | MongoDB root admin username |
| `MONGO_ROOT_PASSWORD` | Yes | — | MongoDB root admin password |
| `MONGO_DATABASE` | No | `expense_manager` | Dedicated application database name |
| `APP_ENV` | No | `development` | `development`, `staging`, `production`, or `test` |
| `APP_NAME` | No | `Expense Manager API` | FastAPI service display name |
| `API_V1_PREFIX` | No | `/api/v1` | Versioned API route prefix |
| `LOG_LEVEL` | No | `INFO` | `DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL` |
| `CORS_ORIGINS` | No | `http://localhost:3000` | Comma-separated allowed origins (no `*` in production) |
| `NEXT_PUBLIC_API_BASE_URL` | No | `http://localhost:8000` | Public API URL used by browser client |

## Frontend (`frontend/.env.example`)

| Variable | Description |
| :--- | :--- |
| `NEXT_PUBLIC_API_BASE_URL` | Public URL of the FastAPI backend. Never place backend secrets in `NEXT_PUBLIC_*` variables. |

## Backend (`backend/.env.example`)

| Variable | Description |
| :--- | :--- |
| `MONGODB_URI` | Full MongoDB connection string (`mongodb://...` or `mongodb+srv://...`) |
| `MONGODB_DATABASE` | Target MongoDB database name |
| `MONGODB_CONNECT_TIMEOUT_MS` | TCP connection timeout in milliseconds (`5000`) |
| `MONGODB_SERVER_SELECTION_TIMEOUT_MS` | Server selection timeout in milliseconds (`5000`) |
