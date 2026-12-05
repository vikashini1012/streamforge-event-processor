# API reference

Interactive OpenAPI UI: `/docs`.

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/health` | Liveness check |
| `POST` | `/events` | Enqueue an event (idempotent by `event_id`) |
| `GET` | `/events` | List recent events |
| `GET` | `/events/{event_id}` | Get an event |
| `GET` | `/metrics` | Counts by queue state |
| `GET` | `/dead-letters` | List exhausted events |
| `POST` | `/dead-letters/{event_id}/replay` | Replay a dead-letter event |

Example:

```bash
curl -X POST http://localhost:8000/events \
  -H 'Content-Type: application/json' \
  -d '{"event_id":"order-1001","event_type":"demo.echo","payload":{"order_id":1001}}'
```

`demo.echo` returns an acknowledgement. `demo.fail` is a deterministic demonstration handler: include `{"fail_until_attempts":2}` to make the first two attempts fail and the third succeed (subject to `max_attempts`). Unknown handler types are retried and ultimately dead-lettered.
