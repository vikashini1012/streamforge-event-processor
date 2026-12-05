# Architecture and delivery semantics

## Event lifecycle

`POST /events` validates an event and persists it as `pending`. `app.worker` starts independent worker tasks. Each worker runs the synchronous claim/process/finalize operation in an AnyIO worker thread.

1. A worker selects the oldest ready pending event and claims it in a short database transaction (`FOR UPDATE SKIP LOCKED` on databases that support row locks).
2. The attempt counter is incremented and the event is marked `processing` before handler execution.
3. On success, the event becomes `succeeded` and the handler result is persisted.
4. On failure, the event is returned to `pending` with exponential backoff until `max_attempts` is reached; then it becomes `dead_letter`.
5. A claim has a five-minute lease. A later worker pass requeues claims whose lease expired, allowing recovery after an abrupt worker exit. Handlers should finish well within the lease or be extended with a heartbeat before use with long-running work.
6. A dead-letter event can be manually replayed, which resets its attempt counter and makes it ready immediately.

## Delivery guarantee

The intended guarantee is **at-least-once**. A process can stop after a handler has performed an external side effect but before the success state is committed. A retry may then invoke the handler again. Production handlers must therefore be idempotent, typically by using the stable `event_id` with downstream deduplication. This implementation does not claim exactly-once delivery.

## Concurrency

Workers claim rows using database transactions and `SELECT ... FOR UPDATE SKIP LOCKED`, so multiple workers can claim different rows concurrently on PostgreSQL. SQLite is supported for unit tests and local exploration, but its locking behavior differs and is not a production concurrency target.

## Scope limits

The project is a compact single-service queue demonstration. It does not implement partition ordering, consumer groups, multi-tenant authorization, schema registry, broker replication, distributed leases, payload encryption, or a production-grade admin UI.
