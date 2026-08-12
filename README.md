# 🎓 StudyBuddy — Asynchronous FastAPI AI Assistant API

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
* **Automated CI/CD**: GitHub Actions workflow testing on Python 3.11 with SQLite/Redis and publishing production builds to Docker Hub.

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
│   └── ci.yml             # CI/CD pipeline (Pytest + Docker Hub push)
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