# Advanced Backend API

Task Management REST API built with **FastAPI + PostgreSQL + Redis** — a reference project covering every major advanced backend concept.

## Advanced Concepts Covered

| Concept | Where |
|---------|-------|
| **Async FastAPI** | `app/main.py`, all routers |
| **JWT auth + token rotation** | `app/core/security.py`, `app/routers/auth.py` |
| **RBAC** (Admin vs User) | `app/core/dependencies.py`, `app/routers/tasks.py` |
| **Async SQLAlchemy 2.0** | `app/database.py`, all models |
| **Alembic migrations** | `alembic/versions/001_initial_schema.py` |
| **Redis caching + invalidation** | `app/services/cache.py`, `app/routers/tasks.py` |
| **Celery background tasks** | `app/tasks/worker.py` |
| **Rate limiting** (slowapi) | `app/main.py` |
| **Custom middleware** (request ID + logging) | `app/middleware/logging.py` |
| **WebSocket** (real-time updates) | `app/routers/websocket.py` |
| **File upload** (type + size validation) | `app/routers/tasks.py` → `/upload` |
| **Pagination + filtering + search** | `app/routers/tasks.py` → `GET /tasks/` |
| **Soft deletes** | `app/models/task.py` → `deleted_at` column |
| **Global exception handlers** | `app/core/exceptions.py` |
| **Pydantic v2 validators** | `app/schemas/user.py` |
| **API versioning** (`/api/v1/`) | `app/main.py` |
| **Health check** | `GET /health` |
| **Docker + Compose** | `Dockerfile`, `docker-compose.yml` |
| **pytest async tests** | `tests/` |
| **DB override in tests** | `tests/conftest.py` |

## Project Structure

```
advanced-backend/
├── app/
│   ├── config.py            ← Pydantic Settings (all env vars)
│   ├── database.py          ← Async SQLAlchemy engine + session
│   ├── redis_client.py      ← Shared async Redis client
│   ├── main.py              ← FastAPI app, middleware, routers
│   ├── models/
│   │   ├── base.py          ← TimestampMixin (created_at, updated_at)
│   │   ├── user.py          ← User model with role enum
│   │   └── task.py          ← Task model with soft-delete column
│   ├── schemas/
│   │   ├── token.py         ← JWT token schemas
│   │   ├── user.py          ← UserCreate / UserResponse with validators
│   │   └── task.py          ← TaskCreate / TaskUpdate / TaskResponse
│   ├── core/
│   │   ├── security.py      ← bcrypt hashing, JWT encode/decode
│   │   ├── dependencies.py  ← get_current_user, require_admin
│   │   ├── pagination.py    ← PaginatedResponse generic model
│   │   └── exceptions.py    ← Global exception handlers
│   ├── services/
│   │   ├── auth.py          ← Register, login, refresh logic
│   │   └── cache.py         ← Redis get/set/delete with error resilience
│   ├── routers/
│   │   ├── auth.py          ← POST /register, /login, /refresh
│   │   ├── users.py         ← GET/PATCH /me, admin user list
│   │   ├── tasks.py         ← Full CRUD + upload + soft delete
│   │   └── websocket.py     ← WS /ws/{user_id}
│   ├── middleware/
│   │   └── logging.py       ← Request ID + latency logging
│   └── tasks/
│       └── worker.py        ← Celery tasks (email notifications)
├── alembic/
│   ├── env.py
│   └── versions/001_initial_schema.py
├── tests/
│   ├── conftest.py          ← DB override fixture
│   ├── test_auth.py
│   └── test_tasks.py
├── Dockerfile
├── docker-compose.yml       ← API + PostgreSQL + Redis + Celery
├── alembic.ini
├── pytest.ini
└── requirements.txt
```

## Quick Start

### With Docker (recommended)

```bash
cp .env.example .env
docker compose up --build
```

API → `http://localhost:8000`  
Docs → `http://localhost:8000/docs`

### Without Docker

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Copy and fill in env vars
cp .env.example .env

# 3. Run migrations
alembic upgrade head

# 4. Start API
uvicorn app.main:app --reload

# 5. (Optional) Start Celery worker
celery -A app.tasks.worker.celery_app worker --loglevel=info
```

## API Endpoints

### Auth
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/auth/register` | Register user |
| POST | `/api/v1/auth/login` | Login → tokens |
| POST | `/api/v1/auth/refresh` | Rotate token pair |

### Tasks
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/v1/tasks/` | List (paginated, filterable, searchable) |
| POST | `/api/v1/tasks/` | Create task |
| GET | `/api/v1/tasks/{id}` | Get task |
| PATCH | `/api/v1/tasks/{id}` | Update task |
| DELETE | `/api/v1/tasks/{id}` | Soft delete |
| POST | `/api/v1/tasks/{id}/upload` | Attach file |

### Filter params for `GET /api/v1/tasks/`
```
?page=1&per_page=20&status=todo&priority=high&search=groceries
```

### WebSocket
```
ws://localhost:8000/ws/{user_id}
```
The server sends JSON events: `{"event": "task_created", "task_id": 42}`

## Running Tests

```bash
pytest
```

Tests use an in-memory SQLite database — no PostgreSQL or Redis needed.
