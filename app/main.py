import json
from contextlib import asynccontextmanager
from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.responses import JSONResponse
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.config import settings
from app.database import Base, engine, get_session
from app.models import Event, EventStatus, utcnow
from app.processor import queue_metrics
from app.schemas import EventCreate, EventResponse, QueueMetrics


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(title="StreamForge Event Processor", version="1.0.0", description="Persistent event queue with retries and a dead-letter queue", lifespan=lifespan)


@app.get("/health", tags=["operations"])
def health(session: Session = Depends(get_session)):
    session.execute(text("SELECT 1"))
    return {"status": "ok", "service": "streamforge", "database": "ready"}


@app.post("/events", response_model=EventResponse, tags=["events"])
def enqueue(request: EventCreate, session: Session = Depends(get_session)):
    payload_size = len(json.dumps(request.payload, separators=(",", ":")).encode("utf-8"))
    if payload_size > settings.max_event_payload_bytes:
        raise HTTPException(status_code=413, detail=f"Payload exceeds {settings.max_event_payload_bytes} bytes")
    existing = session.execute(select(Event).where(Event.event_id == request.event_id)).scalar_one_or_none()
    if existing:
        if (existing.event_type != request.event_type or existing.payload != request.payload
                or existing.max_attempts != request.max_attempts):
            raise HTTPException(status_code=409, detail="event_id already exists with different content")
        return JSONResponse(status_code=200, content=EventResponse.model_validate(existing).model_dump(mode="json"))
    event = Event(event_id=request.event_id, event_type=request.event_type, payload=request.payload,
                  max_attempts=request.max_attempts, status=EventStatus.PENDING.value, available_at=utcnow())
    session.add(event)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        existing = session.execute(select(Event).where(Event.event_id == request.event_id)).scalar_one_or_none()
        if (existing and existing.event_type == request.event_type and existing.payload == request.payload
                and existing.max_attempts == request.max_attempts):
            return JSONResponse(status_code=200, content=EventResponse.model_validate(existing).model_dump(mode="json"))
        raise HTTPException(status_code=409, detail="event_id already exists")
    session.refresh(event)
    return JSONResponse(status_code=201, content=EventResponse.model_validate(event).model_dump(mode="json"))


@app.get("/events", response_model=list[EventResponse], tags=["events"])
def list_events(limit: int = Query(default=50, ge=1, le=200), session: Session = Depends(get_session)):
    return list(session.scalars(select(Event).order_by(Event.created_at.desc()).limit(limit)))


@app.get("/events/{event_id}", response_model=EventResponse, tags=["events"])
def get_event(event_id: str, session: Session = Depends(get_session)):
    event = session.execute(select(Event).where(Event.event_id == event_id)).scalar_one_or_none()
    if event is None:
        raise HTTPException(status_code=404, detail="Event not found")
    return event


@app.get("/metrics", response_model=QueueMetrics, tags=["operations"])
def metrics(session: Session = Depends(get_session)):
    return queue_metrics(session)


@app.get("/dead-letters", response_model=list[EventResponse], tags=["dead letters"])
def dead_letters(limit: int = Query(default=50, ge=1, le=200), session: Session = Depends(get_session)):
    query = select(Event).where(Event.status == EventStatus.DEAD_LETTER.value).order_by(Event.updated_at.desc()).limit(limit)
    return list(session.scalars(query))


@app.post("/dead-letters/{event_id}/replay", response_model=EventResponse, tags=["dead letters"])
def replay(event_id: str, session: Session = Depends(get_session)):
    event = session.execute(select(Event).where(Event.event_id == event_id)).scalar_one_or_none()
    if event is None:
        raise HTTPException(status_code=404, detail="Event not found")
    if event.status != EventStatus.DEAD_LETTER.value:
        raise HTTPException(status_code=409, detail="Only dead-letter events can be replayed")
    event.status = EventStatus.PENDING.value
    event.attempts = 0
    event.available_at = utcnow()
    event.updated_at = utcnow()
    event.locked_at = None
    event.last_error = None
    session.commit()
    session.refresh(event)
    return event
