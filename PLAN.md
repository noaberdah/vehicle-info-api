# PLAN.md — Part A: Vehicle Info API
 
## Goal
Build and deploy a small FastAPI service that sits in front of a provided
vehicle-lookup webhook. The Insait conversation flow (Part B) will call THIS
service; this service calls the provided webhook, adds input validation and
clean error handling, and returns a predictable response the flow can branch on.
 
This is Part A of the Insait car-insurance onboarding home assignment.
 
## Architecture (three tiers)
```
Insait flow  →  OUR API (this service)  →  Provided webhook (their stub)
             ←                          ←
```
- The provided webhook is a READ-ONLY data source (plate in → car out). We
  never write to it. We only fetch one vehicle at a time, on demand.
- We do NOT store vehicle data or customer data anywhere. The Insait flow holds
  results in conversation variables for the length of one chat only.
## The provided webhook (do not build this — it already exists)
- Base: `https://insurance-webhook-945894769129.us-central1.run.app`
- Endpoint: `POST /vehicle-info`
- Docs: `/docs` (OpenAPI 3.1, titled "Insurance Company Stub API")
Its real contract (confirmed from its OpenAPI schemas):
- **200 success** → `{"success": true, "data": {license_plate, manufacturer, model, year (int), color}}`
- **404 not found** → `{"success": false, "error": "<string>"}`
- **400 bad request** → `{"success": false, "error": "<string>"}`
- **422 validation error** → `{"detail": [{loc, msg, type}]}` (FastAPI default; fires on malformed body)
Example success (plate `12345678`): Toyota Corolla, 2020, White.
 
## What WE build
 
### Endpoints
1. `GET /` — health check. Returns `{"status": "ok"}`. Required so Cloud Run
   marks the service healthy.
2. `POST /vehicle-info` — the real endpoint. Accepts `{"license_plate": "..."}`,
   returns the vehicle data or a clean error.
### Request / response contract (ours — mirrors the assignment spec)
Request:
```json
{ "license_plate": "12345678" }
```
Success response:
```json
{ "success": true, "data": { "license_plate": "12345678", "manufacturer": "Toyota", "model": "Corolla", "year": 2020, "color": "White" } }
```
Error response (consistent shape on every failure):
```json
{ "success": false, "error": "<code>", "message": "<human readable>" }
```
 
## Validation (requirement: input validation)
Before calling the webhook:
1. Clean the plate — strip spaces and dashes so `12-345-678` and `12345678`
   both work.
2. Check format — must be 5–8 digits. If not → return `400 invalid_license_plate`.
   Rationale: reject junk locally, never waste a call on bad input, and this
   means the provided webhook only ever receives well-formed requests (so their
   422 path never triggers from us).
## Error handling (requirement: handle API not responding AND vehicle not found)
These are TWO DISTINCT failure modes the assignment calls out separately:
- **A — service not responding**: timeout or connection error calling the
  webhook → return `503 service_unavailable`.
- **B — vehicle not found**: webhook reachable but returns 404 →
  return `404 vehicle_not_found`.
- **C — invalid input** (validation above) → `400 invalid_license_plate`.
- **D — any other upstream error** (400/422/5xx) → `502 upstream_error`
  (surface it cleanly, do NOT mislabel as "not found").
Every error uses the same `{success:false, error, message}` shape so the Insait
API Call node can branch on a single predictable field.
 
## Why these choices map to the Insait platform
- **POST, not GET** — the plate travels in the JSON body; matches the webhook.
  (In the Insait Custom Tool dialog, set Method = POST.)
- **Consistent `success` flag** — the Insait flow's condition node ("Vehicle
  found?") branches on this one field. Predictable shape = clean branching.
- **Distinct 404 vs 503** — maps to two separate error paths in the flow
  (retry plate vs. apologize/service down).
- **Validation in the API too** — belt-and-suspenders with the flow's own
  input validation.
## Tech stack
- Python 3.11
- FastAPI (web framework)
- uvicorn (ASGI server)
- httpx (async HTTP client to call the webhook, with timeout)
- pydantic (request model / validation)
## Files
- `main.py` — the FastAPI app (endpoints, validation, error handling).
- `requirements.txt` — dependencies.
- `Dockerfile` — container build (Cloud Run uses this).
- `README.md` — endpoint docs, curl example, deploy steps.
## Build steps (for Claude Code)
1. Create `main.py` with the two endpoints and the validation/error logic above.
2. Create `requirements.txt`.
3. Create `Dockerfile` (python:3.11-slim, install reqs, run uvicorn on port 8080).
4. Run locally: `uvicorn main:app --reload --port 8080`.
5. Test locally with curl (see below) BEFORE deploying.
6. Write `README.md`.
## Local testing (do these before deploy — evidence for submission)
- Valid plate → 200 + vehicle data:
  `curl -X POST localhost:8080/vehicle-info -H "Content-Type: application/json" -d '{"license_plate":"12345678"}'`
- Unknown plate (e.g. `00000000`) → 404 vehicle_not_found.
- Malformed plate (e.g. `abc`) → 400 invalid_license_plate.
- Health check → `curl localhost:8080/` → `{"status":"ok"}`.
## Deployment — Google Cloud Run
Port must be 8080 (Cloud Run default; the Dockerfile binds to it).
```
gcloud run deploy vehicle-info-api \
  --source . \
  --region me-west1 \
  --allow-unauthenticated \
  --port 8080
```
- `--allow-unauthenticated` is required so Insait's servers can reach it publicly.
- After deploy, copy the public HTTPS URL (`https://vehicle-info-api-....run.app`).
- Smoke-test the deployed URL with the same curl commands.
## After deploy (hand-off to Part B)
1. Take the deployed URL → `.../vehicle-info`.
2. In Insait: Tools → Add Custom Tool → HTTP API → Method POST → paste URL →
   add `Content-Type: application/json` header → parameter `license_plate`.
3. Add an API Call node to the flow that runs this tool; map `{{license_plate}}`
   in, store the returned fields into variables.
## Out of scope (mention in interview as "next steps", do NOT build)
- Persisting the finished application (would use Insait Post-Conversation Actions
  → webhook to a DB or policy-creation endpoint).
- Auth on our API (fine to leave open for this stub; note it in the write-up).