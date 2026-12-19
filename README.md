# Webhook Delivery Demo

A Python service for receiving and checking message delivery statuses. A signed
webhook updates the latest status in SQLite; an HTTP endpoint retrieves it.

## Architecture

```text
Sender -> POST /webhook -> HMAC check -> payload validation -> SQLite
Caller -> GET /status/{message_id} -------------------------> SQLite

Pull request -> lint + Python tests + dependency review + CodeQL
		   -> container build and smoke test -> required checks -> main
main -> build and push image to GHCR -> build provenance
	-> staging smoke test -> production approval -> production smoke test
```

Staging and production are GitHub environments used for runner-based smoke
tests, not persistent cloud deployments. The production environment permits
self-approval for this solo exercise; real separation of duties needs an
independent reviewer and appropriate bypass restrictions.

## Run locally

Create and activate a Python virtual environment, then install dependencies:

```bash
python3 -m venv .venv
source .venv/bin/activate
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

CI runs tests on Python 3.11 and 3.12 and uploads JUnit reports. The test job
uses a composite action to install dependencies. A callable reusable test
workflow runs alongside the original required tests during the transition;
its check names should be verified before changing repository rules.

## Run with Docker

```bash
docker build -t webhook-demo:local .
docker run --rm --name webhook-demo -p 127.0.0.1:8001:8000 \
	-e WEBHOOK_SECRET=local-demo-secret webhook-demo:local
```

Open `http://127.0.0.1:8001/docs`. The container uses a non-root user and a
writable SQLite path under `/data`. Its database is lost when the container is
removed unless persistent storage is configured. The example secret is only
for local testing; never commit real credentials or customer data.

## Security and delivery

- CodeQL scans supported source and workflow languages for security issues.
- Dependabot alerts and updates address known dependency vulnerabilities;
	scheduled version updates also check for newer versions.
- Dependency review examines dependency changes in pull requests.
- Secret scanning and push protection cover supported secret patterns, not all
	possible credentials.
- On a push to `main`, the container workflow publishes a commit-SHA-tagged
	image to GHCR and generates build provenance for its image digest.

An attestation is verifiable build evidence; it is not the same as separately
signing an image with a customer-managed key. For an enterprise deployment,
consider digest-pinned images and actions, dependency locking, replay
protection, authenticated reads, cloud OIDC, durable storage, monitoring,
independent approvals, and a tested rollback process.
