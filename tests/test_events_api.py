def create_event(client, event_id="evt-001", event_type="demo.echo", payload=None, max_attempts=4):
    return client.post("/events", json={"event_id": event_id, "event_type": event_type,
        "payload": payload or {"order": 123}, "max_attempts": max_attempts})


def test_enqueue_is_idempotent_for_same_event_content(test_context):
    client, _, _ = test_context
    first = create_event(client)
    second = create_event(client)
    assert first.status_code == 201
    assert second.status_code == 200
    assert first.json()["id"] == second.json()["id"]
    assert client.get("/metrics").json()["pending"] == 1


def test_conflicting_event_id_returns_409(test_context):
    client, _, _ = test_context
    create_event(client)
    response = create_event(client, payload={"order": 999})
    assert response.status_code == 409


def test_event_payload_and_type_validation(test_context):
    client, _, _ = test_context
    assert client.post("/events", json={"event_id":"x", "event_type":"bad type", "payload":{}}).status_code == 422
    assert client.post("/events", json={"event_id":"x", "event_type":"demo.echo", "payload":{}, "max_attempts":99}).status_code == 422


def test_get_missing_event_returns_404(test_context):
    client, _, _ = test_context
    assert client.get("/events/nope").status_code == 404


def test_event_retry_policy_is_part_of_idempotent_request(test_context):
    client, _, _ = test_context
    assert create_event(client, event_id="policy-1", max_attempts=3).status_code == 201
    assert create_event(client, event_id="policy-1", max_attempts=5).status_code == 409
