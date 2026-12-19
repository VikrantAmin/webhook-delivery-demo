# Webhook Delivery Demo

A Python service for receiving and checking message delivery statuses.

## Run locally

Create and activate a Python virtual environment, then install dependencies:

```bash
python -m pip install -r requirements.txt
```

Start the API with a test-only secret:

```bash
WEBHOOK_SECRET=local-demo-secret python -m uvicorn app:app --reload
```

The API listens at `http://127.0.0.1:8000`. The SQLite database defaults to
`webhook.db`; set `DATABASE_PATH` to use a different file.

## API

Send `POST /webhook` a JSON body containing `message_id` and `status`. The
`X-Signature-256` header must be `sha256=` followed by the hexadecimal
HMAC-SHA256 of the exact request body, using `WEBHOOK_SECRET` as the key. This
is a demo signature scheme, not a particular provider's webhook protocol.

Query `GET /status/{message_id}` for the most recently received status. This
demo does not authenticate status lookups or prevent replayed webhook requests.

## Check the project

```bash
python -m pytest -q
ruff check .
```
