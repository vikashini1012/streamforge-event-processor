# StreamForge — Reliable Event Processing System

StreamForge is a backend engineering project demonstrating asynchronous event ingestion and reliable worker processing. It is an educational, single-node implementation intended to make queue semantics, retries, idempotency, and operational visibility easy to inspect.

## Goals
- Accept events through a validated HTTP API.
- Persist queued events so work survives process restarts.
- Process events with configurable concurrent workers.
- Retry transient failures with bounded exponential backoff.
- Move exhausted messages to a dead-letter queue for inspection and replay.
- Prevent duplicate processing using event identifiers and database constraints.
- Expose health and queue metrics for basic observability.

## Planned stack
- Python 3.12, FastAPI, Pydantic
- PostgreSQL 16, SQLAlchemy 2, Alembic
- pytest, HTTPX
- Docker Compose and GitHub Actions

## Delivery semantics
The service aims for **at-least-once delivery**. A worker may retry an event after an interruption, so handlers must be idempotent. The database records event state and processing attempts; no claim of distributed exactly-once delivery is made.

## Status
Initial repository scaffold. Features and verification status will be documented as implementation commits land.

## Run (target)
```bash
docker compose up --build
```

API documentation will be available at `/docs` when the service is running. See `docs/` for architecture and event lifecycle details.

## Disclaimer
This is a portfolio learning project, not a managed message broker or a production-grade distributed queue.