"""
Car Insurance Onboarding - Vehicle Info API (Part A)

A thin service that sits in front of the provided vehicle-info webhook.
The Insait flow calls THIS api; this api calls the provided webhook,
adds input validation and clean error handling, and returns a
predictable response the flow can branch on.

Run locally:  uvicorn main:app --reload --port 8080
"""

import re
import httpx
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from pydantic import BaseModel

# The vehicle data source provided in the assignment. This is THEIR service.
# We only read from it (plate in -> car out); we never write to it.
WEBHOOK_URL = "https://insurance-webhook-945894769129.us-central1.run.app/vehicle-info"

# How long we wait for their webhook before giving up (seconds).
REQUEST_TIMEOUT = 8.0

app = FastAPI(title="Vehicle Info API", version="1.0.0")


class VehicleRequest(BaseModel):
    license_plate: str


def clean_plate(raw: str) -> str:
    """Strip spaces and dashes so '12-345-678' and '12345678' both work."""
    return re.sub(r"[\s\-]", "", raw or "")


def is_valid_plate(plate: str) -> bool:
    """
    Basic format check before we bother calling the webhook.
    Israeli plates are 5-8 digits; we keep it lenient but reject junk.
    """
    return bool(re.fullmatch(r"\d{5,8}", plate))


@app.get("/")
def health():
    """Health check - App Runner pings this to know the service is up."""
    return {"status": "ok"}


@app.post("/vehicle-info")
async def vehicle_info(req: VehicleRequest):
    plate = clean_plate(req.license_plate)

    # 1. VALIDATION: reject malformed plates up front (don't waste a call).
    if not is_valid_plate(plate):
        return JSONResponse(
            status_code=400,
            content={
                "success": False,
                "error": "invalid_license_plate",
                "message": "License plate must be 5-8 digits.",
            },
        )

    # 2. Call THEIR webhook. Distinguish two failure modes the assignment
    #    asks for: 'API not responding' vs 'vehicle not found'.
    try:
        async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
            resp = await client.post(
                WEBHOOK_URL,
                json={"license_plate": plate},
                headers={"Content-Type": "application/json"},
            )
    except (httpx.TimeoutException, httpx.ConnectError):
        # ERROR CASE A: the upstream service is down or too slow.
        return JSONResponse(
            status_code=503,
            content={
                "success": False,
                "error": "service_unavailable",
                "message": "Vehicle service is not responding. Please try again.",
            },
        )

    # 3. Interpret the webhook's response, matching THEIR real contract:
    #    success  -> {"success": true,  "data": {...}}
    #    not found -> 404 {"success": false, "error": "..."}
    #    bad input -> 400/422 {"success": false, "error": "..."}
    if resp.status_code == 200:
        body = resp.json()
        if body.get("success") and body.get("data"):
            # SUCCESS: pass the clean result back to the flow.
            return {"success": True, "data": body["data"]}

    # ERROR CASE B: reachable, but the vehicle wasn't found (their 404).
    if resp.status_code == 404:
        return JSONResponse(
            status_code=404,
            content={
                "success": False,
                "error": "vehicle_not_found",
                "message": "No vehicle found for this license plate.",
            },
        )

    # ANY OTHER upstream error (400/422/5xx): surface it without mislabeling.
    return JSONResponse(
        status_code=502,
        content={
            "success": False,
            "error": "upstream_error",
            "message": "Vehicle service returned an unexpected response.",
        },
    )