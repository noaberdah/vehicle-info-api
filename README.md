# Vehicle Info API

Part A of the Insait car-insurance onboarding assignment. A small FastAPI
service that wraps the provided vehicle-lookup webhook, adds input validation,
and returns clean, predictable errors that the Insait conversation flow
(Part B) can branch on.

```
Insait flow  →  THIS API  →  Provided webhook (stub)
```

The service is stateless: it does not store vehicles or customer data.

**Deployed URL:**
- Base URL: https://vehicle-info-api-715473260067.me-west1.run.app
- Endpoint: POST /vehicle-info
- Interactive docs (try it in the browser): https://vehicle-info-api-715473260067.me-west1.run.app/docs

## Endpoints

### `GET /`
Health check. Cloud Run pings this.
```
{ "status": "ok" }
```

### `POST /vehicle-info`
Look up a vehicle by license plate.

Request:
```json
{ "license_plate": "12345678" }
```

Success (`200`):
```json
{
  "success": true,
  "data": {
    "license_plate": "12345678",
    "manufacturer": "טויוטה",
    "model": "קורולה",
    "year": 2020,
    "color": "לבן"
  }
}
```

The upstream webhook returns these fields in Hebrew; this API passes them
through unchanged. The Insait flow renders them directly to the user.

Errors — always the same shape so the flow can branch on `success` / `error`:
```json
{ "success": false, "error": "<code>", "message": "<human readable>" }
```

| HTTP | `error`                 | When                                                    |
| ---- | ----------------------- | ------------------------------------------------------- |
| 400  | `invalid_license_plate` | Plate isn't 5–8 digits after stripping spaces/dashes.   |
| 404  | `vehicle_not_found`     | Upstream reachable, but no vehicle for this plate.      |
| 502  | `upstream_error`        | Upstream returned an unexpected status (not 200 / 404). |
| 503  | `service_unavailable`   | Upstream timed out or refused the connection.           |

Plates are cleaned before validation: `12-345-678` and `12 345 678` both become
`12345678`.

## Run locally

```
pip install -r requirements.txt
uvicorn main:app --reload --port 8080
```

Smoke tests:
```
# success
curl -X POST localhost:8080/vehicle-info \
  -H "Content-Type: application/json" \
  -d '{"license_plate":"12345678"}'

# not found
curl -X POST localhost:8080/vehicle-info \
  -H "Content-Type: application/json" \
  -d '{"license_plate":"00000000"}'

# invalid input
curl -X POST localhost:8080/vehicle-info \
  -H "Content-Type: application/json" \
  -d '{"license_plate":"abc"}'

# health
curl localhost:8080/
```

## Deploy — Google Cloud Run

The service must be publicly reachable so Insait's servers can call it.

```
gcloud run deploy vehicle-info-api \
  --source . \
  --region me-west1 \
  --allow-unauthenticated \
  --port 8080
```

Cloud Run uses the `Dockerfile` in this repo (python:3.11-slim, uvicorn on
`0.0.0.0:8080`). After deploy, hit the printed URL with the same curl
commands above to confirm.

Live URL: `https://vehicle-info-api-715473260067.me-west1.run.app`

```
# health
curl https://vehicle-info-api-715473260067.me-west1.run.app/

# success
curl -X POST https://vehicle-info-api-715473260067.me-west1.run.app/vehicle-info \
  -H "Content-Type: application/json" \
  -d '{"license_plate":"12345678"}'
```

## Wiring into the Insait flow (Part B)

1. Tools → Add Custom Tool → HTTP API.
2. Method: `POST`. URL: `<deployed URL>/vehicle-info`.
3. Header: `Content-Type: application/json`. Parameter: `license_plate`.
4. In the flow, add an API Call node that runs this tool, map
   `{{license_plate}}` in, and store `data.manufacturer`, `data.model`,
   `data.year`, `data.color` into conversation variables.
5. Branch on `success`: `true` → confirm the vehicle; `false` + `error == "vehicle_not_found"` → ask for the plate again; `error == "service_unavailable"` → apologize / retry later.

## Files
- `main.py` — FastAPI app: validation, upstream call, error mapping.
- `requirements.txt` — pinned deps.
- `Dockerfile` — Cloud Run container image.
- `PLAN.md` — full spec and design rationale.
- `CLAUDE.md` — guardrails for future edits.
