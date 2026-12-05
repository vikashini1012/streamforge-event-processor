from collections.abc import Callable
from typing import Any

EventHandler = Callable[[dict[str, Any]], dict[str, Any]]


def echo_handler(payload: dict[str, Any]) -> dict[str, Any]:
    """Default demonstrator: acknowledge an event and return a compact result."""
    return {"accepted": True, "payload_keys": sorted(payload.keys())}


def demo_failure_handler(payload: dict[str, Any]) -> dict[str, Any]:
    """Deterministic failure handler useful for demonstrating retries and DLQ."""
    fail_until = int(payload.get("fail_until_attempts", 0))
    attempt = int(payload.get("_attempt", 1))
    if attempt <= fail_until:
        raise RuntimeError(f"simulated transient failure on attempt {attempt}")
    return {"accepted": True, "completed_after_attempt": attempt}


HANDLERS: dict[str, EventHandler] = {
    "demo.echo": echo_handler,
    "demo.fail": demo_failure_handler,
}


def handle_event(event_type: str, payload: dict[str, Any]) -> dict[str, Any]:
    handler = HANDLERS.get(event_type)
    if handler is None:
        raise ValueError(f"No handler registered for event type: {event_type}")
    return handler(payload)
