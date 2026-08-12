# 🎓 StudyBuddy — Asynchronous FastAPI AI Assistant API

![Python](https://img.shields.io/badge/python-3.11-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688)
![License](https://img.shields.io/badge/license-MIT-green)
![Tests](https://img.shields.io/badge/tests-12%20passing-brightgreen)
![Docker](https://img.shields.io/badge/docker-mrexam%2Fstudybuddy--api-2496ED)

A high-performance, asynchronous REST & WebSocket API built with **FastAPI**, **Groq (Llama-3.3-70b)**, **PostgreSQL**, **Redis**, and **Celery**. Designed for real-time streaming AI chat, asynchronous export tasks, rate limiting, and automated pipeline monitoring.

---

## 🏗️ Architecture & Features

* **Async REST & Streaming WebSockets**: Endpoint for traditional REST responses and token-by-token real-time streaming (`WS /chat/ws/{session_id}`).
* **JWT Authentication & Security**: Password hashing (`bcrypt`) and token-based protection on routes.
* **Asynchronous Background Processing**: Celery workers powered by Redis to handle background JSON chat exports without blocking web workers.
* **Task Monitoring**: Live worker monitoring dashboard integrated via **Flower**.
* **Sliding Window Rate Limiting**: Redis-backed rate limiter enforcing request bounds per user.
* **Structured Logging & Metrics**: `structlog` setup providing structured JSON output and user-level usage analytics (`GET /stats/me`).
* **Containerized Stack**: Multi-service `docker-compose` setup hosting app, PostgreSQL, Redis, Celery worker, and Flower.
* **Automated CI**: GitHub Actions workflow runs the full pytest suite on every push/PR against an isolated SQLite test database (Python 3.11, matching the production Docker image). Docker image publishing is a deliberate manual step (`docker build` + `docker push`), kept separate from CI so nothing untested reaches Docker Hub automatically.

---

## 🛠️ Tech Stack

* **Framework**: FastAPI (Python 3.11)
* **Database & ORM**: PostgreSQL, SQLAlchemy 2.0 (AsyncIO), Alembic migrations
* **LLM Integration**: Groq API (`llama-3.3-70b-versatile`) via `httpx.AsyncClient`
* **Caching & Broker**: Redis
* **Task Queue & Monitoring**: Celery, Flower
* **Testing**: Pytest, Pytest-AsyncIO, `aiosqlite`
* **Containerization**: Docker, Docker Compose

---

## 📁 Repository Structure

```text
StudyBuddy/
├── .github/workflows/
│   └── ci.yml             # CI pipeline (pytest suite on every push/PR)
├── app/
│   ├── core/              # Config, Security, Celery app, Rate Limiter, WS Manager
│   ├── models/            # SQLAlchemy async data models
│   ├── repositories/      # Database access abstraction layers
│   ├── routers/           # API Endpoints (Auth, Sessions, Chat, Export, Stats)
│   ├── schemas/           # Pydantic request/response schemas
│   ├── services/          # Groq LLM integration & Background tasks
│   ├── tasks/             # Celery background execution tasks
│   ├── database.py        # Async engine & session factories
│   └── main.py            # FastAPI application factory
├── tests/                 # Integration and unit test suite
├── Dockerfile             # Multi-stage production build
├── docker-compose.yml     # Multi-container orchestration
├── requirements.txt       # Frozen Python dependencies
└── README.md
```

---

## 🚀 Quickstart (local development)

```bash
# 1. Clone
git clone https://github.com/HamzaHaider-DS/StudyBuddy.git
cd StudyBuddy

# 2. Virtual environment
python -m venv myenv
myenv\Scripts\activate        # Windows
# source myenv/bin/activate   # macOS/Linux

# 3. Install dependencies
pip install -r requirements.txt

# 4. Configure environment
cp .env.example .env
# Fill in DATABASE_URL (Neon Postgres), JWT_SECRET, GROQ_API_KEY — see table below

# 5. Start Redis (required for rate limiting on every /chat call — the API
#    will 500 on chat requests without it if running outside Docker Compose)
docker run -d --name studybuddy-redis -p 6379:6379 redis:7-alpine

# 6. Run migrations
alembic upgrade head

# 7. Start the API
uvicorn app.main:app --reload
```

Open **http://127.0.0.1:8000/docs** for interactive Swagger UI.

### Run the full stack with Docker Compose

```bash
docker compose up --build -d
```

This starts 5 containers: `app` (FastAPI, port 8000), `postgres`, `redis`, `celery_worker`, and `flower` (monitoring dashboard, port 5555).

---

## 🔑 Environment Variables

| Variable | Description | Example |
|---|---|---|
| `DATABASE_URL` | Async Postgres connection string (asyncpg driver) | `postgresql+asyncpg://user:pass@host/db?ssl=require` |
| `JWT_SECRET` | Secret key for signing JWTs | random 64-char hex string |
| `JWT_ALGORITHM` | JWT signing algorithm | `HS256` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Token lifetime in minutes | `1440` |
| `GROQ_API_KEY` | Free API key from [console.groq.com](https://console.groq.com) | `gsk_...` |
| `GROQ_MODEL` | Groq model name | `llama-3.3-70b-versatile` |
| `REDIS_URL` | Redis connection string (rate limiting) | `redis://localhost:6379/0` |
| `CELERY_BROKER_URL` / `CELERY_RESULT_BACKEND` | Redis DBs for Celery | `redis://localhost:6379/1` / `/2` |
| `RATE_LIMIT_MESSAGES_PER_HOUR` | Per-user chat rate limit | `30` |

Full list with defaults is in `.env.example`.

> **Note:** use `redis://localhost:6379/0` when running the API directly with `uvicorn`. Use `redis://redis:6379/0` only inside `docker-compose.yml` — that hostname resolves within Docker's internal network, not on your host machine.

---

## 📡 API Reference

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/auth/register` | Create a new user account |
| `POST` | `/auth/login` | Log in, returns JWT access token |
| `GET` | `/auth/me` | Get current authenticated user |
| `POST` | `/sessions` | Create a new chat session |
| `GET` | `/sessions` | List all sessions for the current user |
| `GET` | `/sessions/{session_id}` | Get a session with full message history |
| `DELETE` | `/sessions/{session_id}` | Delete a session |
| `POST` | `/chat/{session_id}` | Send a message, get full LLM reply (REST) |
| `WS` | `/chat/ws/{session_id}?token=...` | Send a message, stream the LLM reply token-by-token |
| `POST` | `/export/{session_id}` | Queue an async JSON export of a session |
| `GET` | `/export/status/{task_id}` | Check export task status / retrieve result |
| `GET` | `/stats/me` | Usage analytics: sessions, messages, tokens, avg response time |
| `GET` | `/health` | Health check |

Full interactive docs (with request/response schemas) are always available at `/docs` once the server is running.

---

## 🧪 Testing

```bash
pytest -v
```

12 integration tests covering auth, session ownership isolation, chat, rate limiting, exports, and stats — run against an isolated in-memory SQLite database with all external services (Groq, Celery, Redis) mocked. No real network calls or database writes happen during test runs.

---

## 🐳 Docker Hub

Production image: [`mrexam/studybuddy-api`](https://hub.docker.com/r/mrexam/studybuddy-api)

```bash
docker pull mrexam/studybuddy-api:latest
```

---

## 📄 License

MIT — see [LICENSE](./LICENSE)