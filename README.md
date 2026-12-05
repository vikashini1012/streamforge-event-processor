# StreamForge — Reliable Event Processing System

StreamForge is a Python backend portfolio project demonstrating persistent event ingestion, concurrent worker processing, bounded retries, and dead-letter handling. PostgreSQL is the intended runtime database; SQLite is used for fast isolated tests.

> **Educational project.** Delivery is at-least-once, not exactly-once. Handlers must be idempotent. This is not a production message broker.

## Features

- Validated HTTP event ingestion with idempotency by stable `event_id`.
- Persisted queue state so pending work survives API/worker restarts.
- Multiple worker tasks that claim different PostgreSQL rows using `FOR UPDATE SKIP LOCKED`.
- Bounded exponential retry for transient handler failures.
- Dead-letter queue with a manual replay endpoint.
- Five-minute claim leases and recovery of abandoned `processing` rows.
- Queue state metrics, event inspection, and OpenAPI documentation.
- Configurable worker count, poll interval, payload size and retry delay.

## Technology

Python 3.12 · FastAPI · Pydantic 2 · SQLAlchemy 2 · PostgreSQL 16 · pytest · HTTPX · Docker Compose · GitHub Actions

## Run with Docker

```bash
docker compose up --build
```

API: `http://localhost:8000`; OpenAPI UI: `http://localhost:8000/docs`; health: `http://localhost:8000/health`.

The compose stack starts PostgreSQL, one API container, and a separate four-worker process. The API performs the schema bootstrap and its database-backed health check must pass before the worker starts. The database is persisted in a named Docker volume.

## Run locally

Requirements: Python 3.12+ and PostgreSQL, or SQLite for a quick local run.

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
python -m pip install -e '.[test]'
uvicorn app.main:app --reload
```

In another terminal, start the worker:

```bash
python -m app.worker
```

Set `DATABASE_URL` in the environment (see `.env.example`). When running the local API without Docker, the default is a local SQLite database.

## Example

```bash
curl -X POST http://localhost:8000/events \
  -H 'Content-Type: application/json' \
  -d '{"event_id":"order-1001","event_type":"demo.echo","payload":{"order_id":1001}}'
```

Inspect `GET /events/order-1001` and `GET /metrics`. The `demo.fail` handler accepts `{"fail_until_attempts":2}` to demonstrate two transient failures followed by success (provided `max_attempts` is at least three). Unknown event types retry and eventually appear in `GET /dead-letters`. Replay with `POST /dead-letters/{event_id}/replay`.

## Tests

```bash
python -m pip install -e '.[test]'
python -m pytest
```

The test suite covers event idempotency, conflicting IDs, validation, successful processing, transient retries, dead-letter transitions, manual replay, unknown handlers, empty queues, and abandoned lease recovery. GitHub Actions runs lint and tests on pushes and pull requests to `main`.

## Delivery semantics and limitations

See [docs/architecture.md](docs/architecture.md) and [docs/api.md](docs/api.md). StreamForge provides at-least-once processing. If a worker completes an external side effect and exits before recording success, the message can be delivered again. Use the stable event ID for downstream deduplication. Worker handlers should finish within the claim lease; long-running handlers need a lease heartbeat extension. This implementation does not include partition ordering, consumer groups, replication, authentication, tenant isolation, schema registry, or broker-level durability guarantees.
