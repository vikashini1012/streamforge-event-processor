from datetime import timedelta
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from app.config import settings
from app.handlers import handle_event
from app.models import Event, EventStatus, utcnow


class EventProcessor:
    """Claims and processes one event; database state is the source of truth."""

    def __init__(self, session_factory, retry_base_seconds: float | None = None, lease_timeout_seconds: int = 300):
        self.session_factory = session_factory
        self.retry_base_seconds = settings.retry_base_seconds if retry_base_seconds is None else retry_base_seconds
        self.lease_timeout_seconds = lease_timeout_seconds

    def process_one(self) -> bool:
        """Process one ready event. Returns False when no work is currently available."""
        with self.session_factory() as session:
            with session.begin():
                # Recover claims left behind by a worker that exited unexpectedly.
                lease_expiry = utcnow() - timedelta(seconds=self.lease_timeout_seconds)
                stale = session.execute(
                    select(Event).where(
                        Event.status == EventStatus.PROCESSING.value,
                        Event.locked_at.is_not(None),
                        Event.locked_at <= lease_expiry,
                    ).with_for_update(skip_locked=True)
                ).scalars().all()
                for abandoned in stale:
                    abandoned.status = EventStatus.PENDING.value
                    abandoned.locked_at = None
                    abandoned.available_at = utcnow()
                    abandoned.updated_at = utcnow()
                if stale:
                    session.flush()
                query = (
                    select(Event)
                    .where(Event.status == EventStatus.PENDING.value, Event.available_at <= utcnow())
                    .order_by(Event.created_at, Event.id)
                    .limit(1)
                    .with_for_update(skip_locked=True)
                )
                event = session.execute(query).scalar_one_or_none()
                if event is None:
                    return False
                event.status = EventStatus.PROCESSING.value
                event.attempts += 1
                event.locked_at = utcnow()
                event.updated_at = utcnow()
                event_id = event.id
                event_type = event.event_type
                payload = dict(event.payload)
                payload["_attempt"] = event.attempts
                attempt = event.attempts
                maximum = event.max_attempts
        try:
            result = handle_event(event_type, payload)
            error = None
        except Exception as exc:  # handler exceptions are data-plane outcomes, not worker crashes
            result = None
            error = f"{type(exc).__name__}: {exc}"[:2000]

        with self.session_factory() as session:
            with session.begin():
                event = session.get(Event, event_id)
                if event is None:
                    return True
                event.locked_at = None
                event.updated_at = utcnow()
                if error is None:
                    event.status = EventStatus.SUCCEEDED.value
                    event.result = result
                    event.last_error = None
                else:
                    event.last_error = error
                    if attempt >= maximum:
                        event.status = EventStatus.DEAD_LETTER.value
                    else:
                        event.status = EventStatus.PENDING.value
                        delay = self.retry_base_seconds * (2 ** (attempt - 1))
                        event.available_at = utcnow() + timedelta(seconds=delay)
        return True


def queue_metrics(session: Session) -> dict[str, int]:
    values = {status.value: 0 for status in EventStatus}
    rows = session.execute(select(Event.status, func.count()).group_by(Event.status)).all()
    for status, count in rows:
        values[status] = count
    return {
        "pending": values[EventStatus.PENDING.value],
        "processing": values[EventStatus.PROCESSING.value],
        "succeeded": values[EventStatus.SUCCEEDED.value],
        "dead_letter": values[EventStatus.DEAD_LETTER.value],
        "total": sum(values.values()),
    }
