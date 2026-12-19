import hashlib
import hmac
import os
import sqlite3
from contextlib import asynccontextmanager

from fastapi import FastAPI, Header, HTTPException, Request
from pydantic import BaseModel, Field, ValidationError


class DeliveryStatus(BaseModel):
    message_id: str = Field(min_length=1)
    status: str = Field(min_length=1)


@asynccontextmanager
async def lifespan(app: FastAPI):
    secret = os.environ.get("WEBHOOK_SECRET")
    if not secret:
        raise RuntimeError("WEBHOOK_SECRET must be set")
    app.state.webhook_secret = secret.encode("utf-8")
    app.state.database_path = os.environ.get("DATABASE_PATH", "webhook.db")
    with sqlite3.connect(app.state.database_path) as connection:
        connection.execute(
            "CREATE TABLE IF NOT EXISTS delivery_statuses "
            "(message_id TEXT PRIMARY KEY, status TEXT NOT NULL)"
        )
    yield


app = FastAPI(lifespan=lifespan)


@app.post("/webhook")
async def receive_webhook(
    request: Request, x_signature_256: str | None = Header(default=None)
):
    body = await request.body()
    digest = hmac.new(app.state.webhook_secret, body, hashlib.sha256).hexdigest()
    expected_signature = f"sha256={digest}".encode("ascii")
    supplied_signature = (x_signature_256 or "").encode("utf-8")
    if not hmac.compare_digest(expected_signature, supplied_signature):
        raise HTTPException(status_code=401, detail="Invalid signature")
    try:
        delivery = DeliveryStatus.model_validate_json(body)
    except ValidationError:
        raise HTTPException(status_code=422, detail="Invalid webhook payload") from None

    with sqlite3.connect(app.state.database_path) as connection:
        connection.execute(
            "INSERT INTO delivery_statuses (message_id, status) VALUES (?, ?) "
            "ON CONFLICT(message_id) DO UPDATE SET status = excluded.status",
            (delivery.message_id, delivery.status),
        )
    return {"accepted": True}


@app.get("/status/{message_id}")
def get_status(message_id: str):
    with sqlite3.connect(app.state.database_path) as connection:
        result = connection.execute(
            "SELECT status FROM delivery_statuses WHERE message_id = ?",
            (message_id,),
        ).fetchone()
    if result is None:
        raise HTTPException(status_code=404, detail="Message not found")
    return {"message_id": message_id, "status": result[0]}
