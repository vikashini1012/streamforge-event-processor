from datetime import datetime
from typing import Any
from pydantic import BaseModel, ConfigDict, Field, field_validator


class EventCreate(BaseModel):
    event_id: str = Field(min_length=1, max_length=128)
    event_type: str = Field(min_length=1, max_length=120, pattern=r"^[a-zA-Z0-9_.-]+$")
    payload: dict[str, Any]
    max_attempts: int = Field(default=5, ge=1, le=20)

    @field_validator("event_id", "event_type")
    @classmethod
    def trim_strings(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("value cannot be blank")
        return value


class EventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    event_id: str
    event_type: str
    payload: dict[str, Any]
    status: str
    attempts: int
    max_attempts: int
    available_at: datetime
    created_at: datetime
    updated_at: datetime
    last_error: str | None
    result: dict[str, Any] | None


class QueueMetrics(BaseModel):
    pending: int
    processing: int
    succeeded: int
    dead_letter: int
    total: int
