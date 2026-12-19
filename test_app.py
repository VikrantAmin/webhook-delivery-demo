import hashlib
import hmac

import pytest
from fastapi.testclient import TestClient

from app import app


@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setenv("WEBHOOK_SECRET", "test-secret")
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "test.db"))
    with TestClient(app) as test_client:
        yield test_client


def signature(body: bytes) -> str:
    digest = hmac.new(b"test-secret", body, hashlib.sha256).hexdigest()
    return f"sha256={digest}"


def test_accepts_valid_signature(client):
    body = b'{"message_id":"message-1","status":"delivered"}'
    response = client.post(
        "/webhook", content=body, headers={"X-Signature-256": signature(body)}
    )
    assert response.status_code == 200
    assert response.json() == {"accepted": True}
    response = client.get("/status/message-1")
    assert response.status_code == 200
    assert response.json() == {"message_id": "message-1", "status": "delivered"}


def test_rejects_missing_signature(client):
    assert client.post("/webhook", content=b"{}").status_code == 401


def test_rejects_tampered_body(client):
    response = client.post(
        "/webhook",
        content=b"tampered",
        headers={"X-Signature-256": signature(b"original")},
    )
    assert response.status_code == 401


def test_rejects_invalid_payload(client):
    body = b'{"message_id":"message-1"}'
    response = client.post(
        "/webhook", content=body, headers={"X-Signature-256": signature(body)}
    )
    assert response.status_code == 422
    assert client.get("/status/message-1").status_code == 404


def test_updates_existing_status(client):
    for status in ("sent", "delivered"):
        body = f'{{"message_id":"message-1","status":"{status}"}}'.encode()
        response = client.post(
            "/webhook", content=body, headers={"X-Signature-256": signature(body)}
        )
        assert response.status_code == 200
    assert client.get("/status/message-1").json()["status"] == "delivered"


def test_unknown_message_returns_404(client):
    assert client.get("/status/unknown").status_code == 404


def test_requires_webhook_secret_at_startup(monkeypatch):
    monkeypatch.delenv("WEBHOOK_SECRET", raising=False)
    with (
        pytest.raises(RuntimeError, match="WEBHOOK_SECRET must be set"),
        TestClient(app),
    ):
        pass


def test_rejects_wrong_signature(client):
    body = b'{"message_id":"message-2","status":"sent"}'
    response = client.post(
        "/webhook",
        content=body,
        headers={"X-Signature-256": "sha256=" + "0" * 64},
    )
    assert response.status_code == 401
    assert client.get("/status/message-2").status_code == 404
