# CLAUDE.md

Persistent guidance for working on this repository with Claude Code.

## What this project is
Part A of the Insait car-insurance onboarding home assignment: a small FastAPI
service that wraps a provided vehicle-lookup webhook, adding input validation
and clean error handling. It is called by an Insait conversation-flow agent
(Part B). Read `PLAN.md` for the full spec before making changes.

## Golden rules
- Keep it small and readable. This is graded on clarity and correct error
  handling, and must be explainable live in an interview. No over-engineering,
  no frameworks beyond FastAPI. Every design choice must be justifiable in one
  sentence.
- Do NOT change the request/response contract without updating `PLAN.md` and
  `README.md` to match. The Insait Custom Tool depends on the exact shape.
- Do NOT add a database, auth, ORM, or persistence layer. This service is a
  stateless read-through wrapper. Vehicle and customer data are never stored
  here.

## The upstream webhook (fixed — do not reimplement)
- `POST https://insurance-webhook-945894769129.us-central1.run.app/vehicle-info`
- Body: `{"license_plate": "<digits>"}`
- Its responses:
  - 200 → `{"success": true, "data": {license_plate, manufacturer, model, year:int, color}}`
  - 404 → `{"success": false, "error": "<string>"}`  (vehicle not found)
  - 400/422 → error shapes (we prevent these by validating first)
- Treat it as READ-ONLY. Never POST customer data to it. It only does lookup.

## Our contract (must stay stable)
- `GET /` → `{"status": "ok"}` (health check; Cloud Run needs it).
- `POST /vehicle-info`:
  - Request: `{"license_plate": "..."}`
  - Success: `{"success": true, "data": {...}}`
  - Error: `{"success": false, "error": "<code>", "message": "<text>"}`
- Every error MUST use that same shape so the Insait flow can branch on
  `success` and read `error`.

## Validation rules
- Strip spaces and dashes from the plate before checking.
- Plate must be 5–8 digits. Otherwise → `400 invalid_license_plate`.
- Validate locally BEFORE calling the webhook (don't waste upstream calls; keeps
  their 422 path from ever firing on our behalf).

## Error handling (keep these four distinct — the assignment asks for it)
- Timeout / connection error to webhook → `503 service_unavailable`
  ("API not responding").
- Webhook 404 → `404 vehicle_not_found`.
- Invalid input (validation) → `400 invalid_license_plate`.
- Any other upstream status (400/422/5xx) → `502 upstream_error`
  (surface cleanly, never mislabel as not-found).
- Use an explicit httpx timeout (~8s). Catch `httpx.TimeoutException` and
  `httpx.ConnectError`.

## Tech + conventions
- Python 3.11, FastAPI, uvicorn, httpx (async), pydantic.
- Async endpoint + `httpx.AsyncClient` for the outbound call.
- Bind to port 8080 (Cloud Run default). Never hardcode a different port.
- Keep comments explaining WHY (the error cases, the validation reason), since
  this code is presented and defended in an interview.

## Commands
- Run locally: `uvicorn main:app --reload --port 8080`
- Local success test:
  `curl -X POST localhost:8080/vehicle-info -H "Content-Type: application/json" -d '{"license_plate":"12345678"}'`
- Local not-found test: same with `"00000000"`.
- Local invalid test: same with `"abc"`.
- Deploy (Cloud Run):
  `gcloud run deploy vehicle-info-api --source . --region me-west1 --allow-unauthenticated --port 8080`

## Definition of done
- All four curl tests above behave as specified, locally and on the deployed URL.
- Deployed URL is public (`--allow-unauthenticated`) and returns 200 on `GET /`.
- `README.md` documents the endpoint, a curl example, and deploy steps.
- Code is clean enough to walk through line-by-line in an interview.