from datetime import timedelta
from sqlalchemy import select
from app.models import Event, EventStatus, utcnow


def enqueue(client, event_id, event_type="demo.echo", payload=None, max_attempts=3):
    return client.post("/events", json={"event_id":event_id,"event_type":event_type,"payload":payload or {},"max_attempts":max_attempts})


def test_worker_processes_event_to_success(test_context):
    client, _, processor = test_context
    enqueue(client, "success-1")
    assert processor.process_one() is True
    result = client.get("/events/success-1").json()
    assert result["status"] == EventStatus.SUCCEEDED.value
    assert result["attempts"] == 1
    assert result["result"]["accepted"] is True


def test_transient_failure_retries_then_succeeds(test_context):
    client, _, processor = test_context
    enqueue(client, "retry-1", "demo.fail", {"fail_until_attempts": 2}, max_attempts=4)
    processor.process_one()
    first = client.get("/events/retry-1").json()
    assert first["status"] == EventStatus.PENDING.value
    assert first["attempts"] == 1
    processor.process_one()
    processor.process_one()
    final = client.get("/events/retry-1").json()
    assert final["status"] == EventStatus.SUCCEEDED.value
    assert final["attempts"] == 3


def test_exhausted_event_moves_to_dead_letter_and_can_be_replayed(test_context):
    client, _, processor = test_context
    enqueue(client, "dead-1", "demo.fail", {"fail_until_attempts": 10}, max_attempts=2)
    processor.process_one()
    processor.process_one()
    dead = client.get("/events/dead-1").json()
    assert dead["status"] == EventStatus.DEAD_LETTER.value
    assert dead["attempts"] == 2
    assert len(client.get("/dead-letters").json()) == 1
    assert client.post("/dead-letters/dead-1/replay").status_code == 200
    assert client.get("/events/dead-1").json()["status"] == EventStatus.PENDING.value


def test_unknown_handler_fails_to_dead_letter(test_context):
    client, _, processor = test_context
    enqueue(client, "unknown-1", "unknown.handler", {}, max_attempts=1)
    processor.process_one()
    result = client.get("/events/unknown-1").json()
    assert result["status"] == EventStatus.DEAD_LETTER.value
    assert "No handler registered" in result["last_error"]


def test_process_one_returns_false_when_queue_empty(test_context):
    _, _, processor = test_context
    assert processor.process_one() is False


def test_abandoned_processing_lease_is_recovered(test_context):
    client, session_factory, processor = test_context
    enqueue(client, "abandoned-1")
    with session_factory() as session:
        event = session.execute(select(Event).where(Event.event_id == "abandoned-1")).scalar_one()
        event.status = EventStatus.PROCESSING.value
        event.attempts = 1
        event.locked_at = utcnow() - timedelta(seconds=600)
        session.commit()
    assert processor.process_one() is True
    result = client.get("/events/abandoned-1").json()
    assert result["status"] == EventStatus.SUCCEEDED.value
    assert result["attempts"] == 2
